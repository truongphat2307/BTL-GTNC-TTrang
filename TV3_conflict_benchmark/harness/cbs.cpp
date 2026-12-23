#include "cbs.hpp"

#include <algorithm>
#include <chrono>
#include <deque>
#include <functional>
#include <limits>
#include <optional>
#include <queue>
#include <tuple>
#include <unordered_set>

#include "mapf/conflict_table.hpp"
#include "mapf/mdd.hpp"

#if defined(_WIN32)
#define NOMINMAX
#include <windows.h>
#include <psapi.h>
#elif defined(__linux__)
#include <cstdio>
#include <sys/resource.h>
#include <unistd.h>
#else
#include <sys/resource.h>
#endif

namespace mapf {

double current_memory_mb() {
#if defined(_WIN32)
    PROCESS_MEMORY_COUNTERS pmc;
    if (GetProcessMemoryInfo(GetCurrentProcess(), &pmc, sizeof(pmc))) return pmc.WorkingSetSize / 1048576.0;
    return 0;
#elif defined(__linux__)
    long pages = 0, resident = 0;
    FILE* f = std::fopen("/proc/self/statm", "r");
    if (!f) return 0;
    if (std::fscanf(f, "%ld %ld", &pages, &resident) != 2) resident = 0;
    std::fclose(f);
    return resident * (sysconf(_SC_PAGESIZE) / 1048576.0);
#else
    struct rusage ru;
    getrusage(RUSAGE_SELF, &ru);
    return ru.ru_maxrss / 1048576.0;  // macOS: bytes
#endif
}

double peak_memory_mb() {
#if defined(_WIN32)
    PROCESS_MEMORY_COUNTERS pmc;
    if (GetProcessMemoryInfo(GetCurrentProcess(), &pmc, sizeof(pmc))) return pmc.PeakWorkingSetSize / 1048576.0;
    return 0;
#else
    struct rusage ru;
    getrusage(RUSAGE_SELF, &ru);
#if defined(__APPLE__)
    return ru.ru_maxrss / 1048576.0;
#else
    return ru.ru_maxrss / 1024.0;  // Linux: KB
#endif
#endif
}

namespace {

using Clock = std::chrono::steady_clock;
constexpr int INF = std::numeric_limits<int>::max();

// ------------------------------------------------------------------ constraints
struct Constraint {
    int agent = -1;
    bool edge = false;
    Vertex u = -1;  // chỉ dùng cho edge: đi u -> v
    Vertex v = -1;
    int t = -1;
};

struct AgentConstraints {
    std::unordered_set<long long> vtx, edg;
    int max_t = -1;      // thời điểm lớn nhất của mọi constraint
    int goal_last = -1;  // thời điểm lớn nhất của vertex constraint trên goal
    static long long vkey(Vertex v, int t) { return (static_cast<long long>(t) << 32) | static_cast<unsigned>(v); }
    static long long ekey(Vertex u, Vertex v, int t) {
        return (static_cast<long long>(t) << 42) | (static_cast<long long>(u) << 21) | static_cast<long long>(v);
    }
    bool vertex_blocked(Vertex v, int t) const { return vtx.count(vkey(v, t)) != 0; }
    bool edge_blocked(Vertex u, Vertex v, int t) const { return edg.count(ekey(u, v, t)) != 0; }
};

std::vector<int> bfs_to(const Grid& g, Vertex goal) {
    std::vector<int> d(static_cast<size_t>(g.width * g.height), INF);
    std::deque<Vertex> q{goal};
    d[static_cast<size_t>(goal)] = 0;
    Vertex nb[4];
    while (!q.empty()) {
        const Vertex v = q.front();
        q.pop_front();
        const int n = g.neighbors(v, nb);
        for (int i = 0; i < n; ++i)
            if (d[static_cast<size_t>(nb[i])] == INF) {
                d[static_cast<size_t>(nb[i])] = d[static_cast<size_t>(v)] + 1;
                q.push_back(nb[i]);
            }
    }
    return d;
}

// ------------------------------------------------------------------ low-level: Space-Time A*
struct LowLevelOut {
    std::optional<Path> path;
    bool timed_out = false;
};

LowLevelOut space_time_astar(const Grid& g, Vertex start, Vertex goal, const std::vector<int>& h,
                             const AgentConstraints& c, long long& expanded, Clock::time_point deadline) {
    LowLevelOut out;
    if (c.vertex_blocked(start, 0)) return out;
    struct N {
        Vertex v;
        int t, g, parent;
    };
    std::vector<N> pool;
    // (f, -g, v, t, idx): f nhỏ trước; hòa thì g lớn trước (đi sâu); còn lại tất định.
    using Item = std::tuple<int, int, Vertex, int, int>;
    std::priority_queue<Item, std::vector<Item>, std::greater<Item>> open;
    std::unordered_set<long long> closed;
    // Sau thời điểm max_t không còn constraint: trạng thái (v,t) và (v,t') tương đương -> gộp.
    auto key = [&](Vertex v, int t) { return AgentConstraints::vkey(v, std::min(t, c.max_t + 1)); };
    auto hf = [&](Vertex v, int t) { return std::max(h[static_cast<size_t>(v)], c.goal_last + 1 - t); };

    pool.push_back({start, 0, 0, -1});
    open.emplace(hf(start, 0), 0, start, 0, 0);
    Vertex nb[5];
    while (!open.empty()) {
        const int idx = std::get<4>(open.top());
        open.pop();
        const N cur = pool[static_cast<size_t>(idx)];
        if (!closed.insert(key(cur.v, cur.t)).second) continue;
        if ((++expanded & 1023) == 0 && Clock::now() > deadline) {
            out.timed_out = true;
            return out;
        }
        if (cur.v == goal && cur.t > c.goal_last) {
            Path p(static_cast<size_t>(cur.t) + 1);
            for (int i = idx; i >= 0; i = pool[static_cast<size_t>(i)].parent)
                p[static_cast<size_t>(pool[static_cast<size_t>(i)].t)] = pool[static_cast<size_t>(i)].v;
            out.path = std::move(p);
            return out;
        }
        int n = g.neighbors(cur.v, nb);
        nb[n++] = cur.v;  // wait
        const int nt = cur.t + 1;
        for (int i = 0; i < n; ++i) {
            const Vertex nv = nb[i];
            if (h[static_cast<size_t>(nv)] == INF) continue;
            if (c.vertex_blocked(nv, nt)) continue;
            if (nv != cur.v && c.edge_blocked(cur.v, nv, nt)) continue;
            if (closed.count(key(nv, nt))) continue;
            pool.push_back({nv, nt, cur.g + 1, idx});
            open.emplace(cur.g + 1 + hf(nv, nt), -(cur.g + 1), nv, nt, static_cast<int>(pool.size()) - 1);
        }
    }
    return out;  // vô nghiệm dưới các constraint này
}

// ------------------------------------------------------------------ high-level
// Ô chứa MDD của một (agent, tập ràng buộc). Ô rỗng được điền khi cần lần đầu.
struct MddCell {
    std::shared_ptr<const Mdd> mdd;
};

struct CTNode {
    std::shared_ptr<CTNode> parent;
    Constraint con;
    std::vector<std::shared_ptr<const Path>> paths;
    std::vector<std::shared_ptr<MddCell>> mdds;  // cache MDD (chỉ dùng với Cardinal-first)
    std::shared_ptr<ConflictTable> table;        // chỉ có khi bật incremental và nút đã mở rộng
    int table_users = 0;                         // số nút con còn cần table
    long long cost = 0;
    int conflicts = 0;  // số cặp agent đang conflict (tie-break)
    long long id = 0;
};

struct NodeCmp {  // min-heap theo (cost, conflicts, id)
    bool operator()(const std::shared_ptr<CTNode>& a, const std::shared_ptr<CTNode>& b) const {
        return std::tie(a->cost, a->conflicts, a->id) > std::tie(b->cost, b->conflicts, b->id);
    }
};

AgentConstraints collect(const CTNode* node, int agent, Vertex goal) {
    AgentConstraints ac;
    for (const CTNode* n = node; n && n->con.agent >= 0; n = n->parent.get()) {
        const Constraint& c = n->con;
        if (c.agent != agent) continue;
        ac.max_t = std::max(ac.max_t, c.t);
        if (c.edge) {
            ac.edg.insert(AgentConstraints::ekey(c.u, c.v, c.t));
        } else {
            ac.vtx.insert(AgentConstraints::vkey(c.v, c.t));
            if (c.v == goal) ac.goal_last = std::max(ac.goal_last, c.t);
        }
    }
    return ac;
}

int pairs_with(const std::vector<std::shared_ptr<const Path>>& paths, int agent) {
    int n = 0;
    for (int j = 0; j < static_cast<int>(paths.size()); ++j)
        if (j != agent && first_conflict_between(*paths[static_cast<size_t>(agent)], *paths[static_cast<size_t>(j)], agent, j))
            ++n;
    return n;
}

}  // namespace

std::string check_solution(const Instance& inst, const std::vector<Path>& paths) {
    if (paths.size() != inst.agents.size()) return "số path khác số agent";
    for (size_t i = 0; i < paths.size(); ++i) {
        const Path& p = paths[i];
        if (p.empty() || p.front() != inst.agents[i].start || p.back() != inst.agents[i].goal)
            return "agent " + std::to_string(i) + ": sai start/goal";
        for (size_t t = 0; t < p.size(); ++t) {
            if (!inst.grid.free(p[t])) return "agent " + std::to_string(i) + ": đi vào ô bị chặn";
            if (t == 0 || p[t] == p[t - 1]) continue;
            const int dx = std::abs(inst.grid.x_of(p[t]) - inst.grid.x_of(p[t - 1]));
            const int dy = std::abs(inst.grid.y_of(p[t]) - inst.grid.y_of(p[t - 1]));
            if (dx + dy != 1) return "agent " + std::to_string(i) + ": bước nhảy không hợp lệ ở t=" + std::to_string(t);
        }
    }
    const auto conflicts = detect_all(paths);
    if (!conflicts.empty()) return "còn conflict: " + to_string(conflicts.front());
    return "";
}

CbsResult solve_cbs(const Instance& inst, const CbsOptions& opt) {
    CbsResult r;
    const auto t0 = Clock::now();
    const auto deadline = t0 + std::chrono::duration_cast<Clock::duration>(std::chrono::duration<double>(opt.timeout_s));
    const int k = static_cast<int>(inst.agents.size());
    const Grid& g = inst.grid;
    const bool cardinal = opt.policy == ConflictPolicy::CardinalFirst;
    auto finish = [&](const std::string& status) {
        r.status = status;
        r.runtime_s = std::chrono::duration<double>(Clock::now() - t0).count();
        return r;
    };
    auto timed = [](double& acc, auto&& fn) {
        const auto a = Clock::now();
        auto res = fn();
        acc += std::chrono::duration<double>(Clock::now() - a).count();
        return res;
    };

    std::vector<std::vector<int>> h;
    h.reserve(static_cast<size_t>(k));
    for (const Agent& a : inst.agents) {
        h.push_back(bfs_to(g, a.goal));
        if (h.back()[static_cast<size_t>(a.start)] == INF) return finish("infeasible");
    }

    auto root = std::make_shared<CTNode>();
    root->paths.resize(static_cast<size_t>(k));
    const bool incremental = cardinal && opt.incremental;
    if (cardinal) root->mdds.resize(static_cast<size_t>(k));
    for (int i = 0; i < k; ++i) {
        AgentConstraints none;
        const auto& a = inst.agents[static_cast<size_t>(i)];
        LowLevelOut ll = timed(r.lowlevel_s, [&] { return space_time_astar(g, a.start, a.goal, h[static_cast<size_t>(i)], none, r.ll_expanded, deadline); });
        ++r.ll_calls;
        if (ll.timed_out) return finish("timeout");
        if (!ll.path) return finish("infeasible");
        root->cost += path_cost(*ll.path);
        root->paths[static_cast<size_t>(i)] = std::make_shared<const Path>(std::move(*ll.path));
    }
    {
        std::vector<Path> tmp;
        for (auto& p : root->paths) tmp.push_back(*p);
        root->conflicts = count_conflicting_pairs(tmp);
    }
    r.independent_lb = root->cost;
    r.frontier_lb = root->cost;

    std::priority_queue<std::shared_ptr<CTNode>, std::vector<std::shared_ptr<CTNode>>, NodeCmp> open;
    open.push(root);
    r.generated = 1;
    long long next_id = 1;
    std::vector<Path> cur_paths;

    while (!open.empty()) {
        if (Clock::now() > deadline) return finish("timeout");
        if (r.generated >= opt.max_generated) return finish("memout");
        if ((r.expanded & 255) == 0 && current_memory_mb() > opt.max_memory_mb) return finish("memout");

        std::shared_ptr<CTNode> node = open.top();
        open.pop();
        r.frontier_lb = std::max(r.frontier_lb, node->cost);
        ++r.expanded;

        cur_paths.clear();
        for (auto& p : node->paths) cur_paths.push_back(*p);

        std::optional<Conflict> c = timed(r.select_s, [&]() -> std::optional<Conflict> {
            if (!cardinal) return select_conflict(cur_paths, opt.policy, {}, &r.sel);
            for (auto& cell : node->mdds)
                if (!cell) cell = std::make_shared<MddCell>();
            auto get_mdd = [&](int a) -> const Mdd& {
                auto& slot = node->mdds[static_cast<size_t>(a)]->mdd;
                if (!slot) {
                    const AgentConstraints ac = collect(node.get(), a, inst.agents[static_cast<size_t>(a)].goal);
                    MddConstraints mc;
                    mc.vertex_blocked = [&ac](Vertex v, int t) { return ac.vertex_blocked(v, t); };
                    mc.edge_blocked = [&ac](Vertex u, Vertex v, int t) { return ac.edge_blocked(u, v, t); };
                    mc.goal_last_blocked = ac.goal_last;
                    const auto& a_ = inst.agents[static_cast<size_t>(a)];
                    slot = std::make_shared<const Mdd>(build_mdd(g, a_.start, a_.goal, path_cost(cur_paths[static_cast<size_t>(a)]), mc,
                                                                 opt.reuse_dist ? &h[static_cast<size_t>(a)] : nullptr));
                    ++r.mdds_built;
                }
                return *slot;
            };
            auto classify = [&](const Conflict& cf) { return classify_with_mdds(cf, get_mdd(cf.a1), get_mdd(cf.a2)); };
            if (!incremental)
                return select_conflict(cur_paths, opt.policy, classify, &r.sel, opt.cardinal_early_stop || opt.lazy_shared_mdd);
            CTNode* par = node->parent.get();
            if (!par) {
                node->table = std::make_shared<ConflictTable>(ConflictTable::from_scratch(cur_paths));
            } else {
                node->table = std::make_shared<ConflictTable>(ConflictTable::derive(*par->table, cur_paths, node->con.agent));
                if (--par->table_users == 0) par->table.reset();
            }
            return node->table->select(classify, &r.sel, opt.lazy_shared_mdd);
        });

        if (!c) {  // node đầu tiên không còn conflict khi pop theo cost tăng dần => tối ưu
            r.paths = cur_paths;
            r.cost = node->cost;
            return finish("success");
        }

        for (int side = 0; side < 2; ++side) {
            const int agent = side == 0 ? c->a1 : c->a2;
            Constraint con;
            con.agent = agent;
            con.t = c->t;
            if (c->type == ConflictType::Vertex) {
                con.v = c->v1;
            } else {
                con.edge = true;
                con.u = side == 0 ? c->v1 : c->v2;
                con.v = side == 0 ? c->v2 : c->v1;
            }
            auto child = std::make_shared<CTNode>();
            child->parent = node;
            child->con = con;
            child->paths = node->paths;
            if (cardinal) {
                child->mdds = node->mdds;
                // Không dùng chung: ô chưa điền được tách riêng cho từng nút con (cách làm gốc).
                if (!opt.lazy_shared_mdd)
                    for (auto& cell : child->mdds)
                        if (!cell->mdd) cell = std::make_shared<MddCell>();
                child->mdds[static_cast<size_t>(agent)] = std::make_shared<MddCell>();
            }
            const auto& a = inst.agents[static_cast<size_t>(agent)];
            const AgentConstraints ac = collect(child.get(), agent, a.goal);
            LowLevelOut ll = timed(r.lowlevel_s, [&] { return space_time_astar(g, a.start, a.goal, h[static_cast<size_t>(agent)], ac, r.ll_expanded, deadline); });
            ++r.ll_calls;
            if (ll.timed_out) return finish("timeout");
            if (!ll.path) continue;  // nhánh vô nghiệm: bỏ
            const int old_pairs = incremental ? node->table->pairs_with(agent) : pairs_with(node->paths, agent);
            child->cost = node->cost - path_cost(*node->paths[static_cast<size_t>(agent)]) + path_cost(*ll.path);
            child->paths[static_cast<size_t>(agent)] = std::make_shared<const Path>(std::move(*ll.path));
            child->conflicts = node->conflicts - old_pairs + pairs_with(child->paths, agent);
            child->id = next_id++;
            ++node->table_users;
            open.push(std::move(child));
            ++r.generated;
        }
    }
    return finish("infeasible");
}

}  // namespace mapf
