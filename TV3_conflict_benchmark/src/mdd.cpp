#include "mapf/mdd.hpp"

#include <algorithm>
#include <deque>
#include <limits>

namespace mapf {

namespace {

// Khoảng cách BFS (không tính agent khác) từ mọi đỉnh tới goal: dùng để cắt tỉa.
std::vector<int> distances_to(const Grid& g, Vertex goal) {
    const int INF = std::numeric_limits<int>::max();
    std::vector<int> d(static_cast<size_t>(g.width * g.height), INF);
    if (!g.free(goal)) return d;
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

bool move_ok(const MddConstraints& cons, Vertex u, Vertex v, int t) {
    if (cons.vertex_blocked && cons.vertex_blocked(v, t)) return false;
    if (u != v && cons.edge_blocked && cons.edge_blocked(u, v, t)) return false;
    return true;
}

}  // namespace

Mdd build_mdd(const Grid& grid, Vertex start, Vertex goal, int cost, const MddConstraints& cons,
              const std::vector<int>* dist_to_goal) {
    Mdd out;
    if (cost < 0 || !grid.free(start) || !grid.free(goal)) return out;
    if (cost <= cons.goal_last_blocked) return out;  // đứng ở goal sau c sẽ vi phạm ràng buộc
    if (cons.vertex_blocked && cons.vertex_blocked(start, 0)) return out;

    std::vector<int> own;
    if (!dist_to_goal) own = distances_to(grid, goal);
    const std::vector<int>& h = dist_to_goal ? *dist_to_goal : own;
    const size_t N = static_cast<size_t>(grid.width * grid.height);
    auto reachable_in = [&](Vertex v, int steps) { return h[static_cast<size_t>(v)] <= steps; };
    if (!reachable_in(start, cost)) return out;

    // Pha tiến: F[t] = các đỉnh tới được tại t mà còn kịp về goal lúc cost.
    std::vector<std::vector<Vertex>> F(static_cast<size_t>(cost) + 1);
    F[0] = {start};
    std::vector<char> mark(N, 0);
    Vertex nb[4];
    for (int t = 0; t < cost; ++t) {
        std::vector<Vertex>& next = F[static_cast<size_t>(t) + 1];
        for (Vertex u : F[static_cast<size_t>(t)]) {
            Vertex cand[5];
            int n = grid.neighbors(u, nb);
            std::copy(nb, nb + n, cand);
            cand[n++] = u;  // wait
            for (int i = 0; i < n; ++i) {
                const Vertex v = cand[i];
                if (mark[static_cast<size_t>(v)] || !reachable_in(v, cost - (t + 1))) continue;
                if (!move_ok(cons, u, v, t + 1)) continue;
                mark[static_cast<size_t>(v)] = 1;
                next.push_back(v);
            }
        }
        for (Vertex v : next) mark[static_cast<size_t>(v)] = 0;
        if (next.empty()) return out;
    }
    if (std::find(F.back().begin(), F.back().end(), goal) == F.back().end()) return out;

    // Pha lùi: giữ lại các đỉnh nằm trên ít nhất một path kết thúc ở goal lúc cost.
    std::vector<std::vector<Vertex>> B(static_cast<size_t>(cost) + 1);
    B[static_cast<size_t>(cost)] = {goal};
    std::vector<char> in_next(N, 0);
    for (int t = cost - 1; t >= 0; --t) {
        for (Vertex v : B[static_cast<size_t>(t) + 1]) in_next[static_cast<size_t>(v)] = 1;
        for (Vertex u : F[static_cast<size_t>(t)]) {
            bool keep = in_next[static_cast<size_t>(u)] && move_ok(cons, u, u, t + 1);
            if (!keep) {
                const int n = grid.neighbors(u, nb);
                for (int i = 0; i < n && !keep; ++i)
                    keep = in_next[static_cast<size_t>(nb[i])] && move_ok(cons, u, nb[i], t + 1);
            }
            if (keep) B[static_cast<size_t>(t)].push_back(u);
        }
        for (Vertex v : B[static_cast<size_t>(t) + 1]) in_next[static_cast<size_t>(v)] = 0;
    }
    for (auto& level : B) std::sort(level.begin(), level.end());
    out.depth = cost;
    out.levels = std::move(B);
    return out;
}

bool mdd_forces(const Mdd& mdd, const Conflict& c, int agent) {
    if (mdd.empty()) return false;
    const bool is_first = (agent == c.a1);
    auto singleton_at = [&](int t, Vertex v) {
        if (t > mdd.depth) t = mdd.depth;  // sau depth agent đứng yên ở goal
        const auto& L = mdd.levels[static_cast<size_t>(t)];
        return L.size() == 1 && L[0] == v;
    };
    if (c.type == ConflictType::Vertex) return singleton_at(c.t, c.v1);
    // Edge: a1 đi v1->v2, a2 đi v2->v1, cùng đến lúc t.
    const Vertex from = is_first ? c.v1 : c.v2;
    const Vertex to = is_first ? c.v2 : c.v1;
    if (c.t > mdd.depth) return false;  // sau depth agent không còn di chuyển
    return singleton_at(c.t - 1, from) && singleton_at(c.t, to);
}

Cardinality classify_with_mdds(const Conflict& c, const Mdd& m1, const Mdd& m2) {
    const bool f1 = mdd_forces(m1, c, c.a1);
    const bool f2 = mdd_forces(m2, c, c.a2);
    if (f1 && f2) return Cardinality::Cardinal;
    if (f1 || f2) return Cardinality::SemiCardinal;
    return Cardinality::NonCardinal;
}

const Mdd& MddCardinality::get(int agent) {
    auto it = cache_.find(agent);
    if (it == cache_.end()) {
        it = cache_.emplace(agent, builder_(agent)).first;
        ++built_;
    }
    return it->second;
}

Cardinality MddCardinality::operator()(const Conflict& c) {
    const Mdd& m1 = get(c.a1);
    const Mdd& m2 = get(c.a2);
    return classify_with_mdds(c, m1, m2);
}

}  // namespace mapf
