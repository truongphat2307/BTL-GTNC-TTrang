// Kiểm chứng CBS harness: so SOC của CBS (cả 3 chính sách chọn conflict) với một oracle tìm kiếm
// tối ưu trên KHÔNG GIAN TRẠNG THÁI CHUNG (joint state) cho instance rất nhỏ (2-3 agent, lưới <= 5x5).
// Đây là oracle kiểm thử nội bộ của TV3; KHÔNG thay thế oracle/validator độc lập của TV4.
//
// Oracle: Dijkstra trên trạng thái (vị trí k agent, mặt nạ "đã chốt ở goal"). Agent chưa chốt
// tốn 1 mỗi bước (kể cả wait). Agent đang ở goal có thể "chốt": từ đó đứng yên mãi, không tốn
// thêm. Như vậy cost của agent = thời điểm nó chốt = thời điểm sớm nhất mà từ đó nó đứng yên
// ở goal, đúng định nghĩa SOC đã chốt. Cấm vertex conflict và swap.
#include <cstdio>
#include <functional>
#include <queue>
#include <random>
#include <unordered_map>
#include <vector>

#include "../harness/cbs.hpp"
#include "mapf/conflict.hpp"

using namespace mapf;

static long long joint_optimal_soc(const Instance& inst) {
    const int k = static_cast<int>(inst.agents.size());
    const long long B = inst.grid.width * inst.grid.height;
    auto encode = [&](const std::vector<int>& pos, int mask) {
        long long key = mask;
        for (int p : pos) key = key * B + p;
        return key;
    };
    auto decode = [&](long long key, std::vector<int>& pos, int& mask) {
        pos.assign(static_cast<size_t>(k), 0);
        for (int i = k - 1; i >= 0; --i) { pos[static_cast<size_t>(i)] = static_cast<int>(key % B); key /= B; }
        mask = static_cast<int>(key);
    };
    const int full = (1 << k) - 1;
    std::vector<int> start;
    for (auto& a : inst.agents) start.push_back(a.start);
    using Item = std::pair<long long, long long>;
    std::priority_queue<Item, std::vector<Item>, std::greater<Item>> pq;
    std::unordered_map<long long, long long> dist;
    const long long s = encode(start, 0);
    dist[s] = 0;
    pq.push({0, s});
    std::vector<int> pos, npos(static_cast<size_t>(k));
    int mask;
    while (!pq.empty()) {
        auto [d, key] = pq.top();
        pq.pop();
        if (dist[key] != d) continue;
        decode(key, pos, mask);
        if (mask == full) return d;
        // action: 0..3 = láng giềng, 4 = wait, 5 = chốt ở goal
        std::function<void(int, int, int)> rec = [&](int i, int nmask, int step_cost) {
            if (i == k) {
                for (int a = 0; a < k; ++a)
                    for (int b = a + 1; b < k; ++b) {
                        if (npos[static_cast<size_t>(a)] == npos[static_cast<size_t>(b)]) return;
                        if (npos[static_cast<size_t>(a)] == pos[static_cast<size_t>(b)] && npos[static_cast<size_t>(b)] == pos[static_cast<size_t>(a)] &&
                            pos[static_cast<size_t>(a)] != npos[static_cast<size_t>(a)])
                            return;
                    }
                const long long nk = encode(npos, nmask);
                const long long nd = d + step_cost;
                auto it = dist.find(nk);
                if (it == dist.end() || nd < it->second) { dist[nk] = nd; pq.push({nd, nk}); }
                return;
            }
            const int p = pos[static_cast<size_t>(i)];
            if (mask >> i & 1) { npos[static_cast<size_t>(i)] = p; rec(i + 1, nmask, step_cost); return; }
            Vertex nb[4];
            const int n = inst.grid.neighbors(p, nb);
            for (int j = 0; j < n; ++j) { npos[static_cast<size_t>(i)] = nb[j]; rec(i + 1, nmask, step_cost + 1); }
            npos[static_cast<size_t>(i)] = p;
            rec(i + 1, nmask, step_cost + 1);  // wait
            if (p == inst.agents[static_cast<size_t>(i)].goal) rec(i + 1, nmask | (1 << i), step_cost);  // chốt
        };
        rec(0, mask, 0);
    }
    return -1;  // vô nghiệm
}

int main() {
    std::mt19937 rng(20261119);
    int checked = 0, infeasible = 0, failures = 0, nontrivial = 0, hard = 0, ext_checked = 0;
    const ConflictPolicy policies[3] = {ConflictPolicy::First, ConflictPolicy::Earliest, ConflictPolicy::CardinalFirst};
    for (int trial = 0; trial < 400; ++trial) {
        Instance inst;
        Grid& g = inst.grid;
        g.width = 3 + static_cast<int>(rng() % 3);
        g.height = 3 + static_cast<int>(rng() % 3);
        g.passable.assign(static_cast<size_t>(g.width * g.height), 1);
        for (auto& c : g.passable) c = (rng() % 100) < 20 ? 0 : 1;
        std::vector<Vertex> freev;
        for (int v = 0; v < g.width * g.height; ++v) if (g.passable[static_cast<size_t>(v)]) freev.push_back(v);
        const int k = 2 + static_cast<int>(rng() % 2);
        if (static_cast<int>(freev.size()) < k + 1) continue;
        std::shuffle(freev.begin(), freev.end(), rng);
        std::vector<Vertex> goals(freev.begin(), freev.end());
        std::shuffle(goals.begin(), goals.end(), rng);
        for (int i = 0; i < k; ++i) inst.agents.push_back({freev[static_cast<size_t>(i)], goals[static_cast<size_t>(i)]});

        const long long opt = joint_optimal_soc(inst);
        if (opt < 0) {
            ++infeasible;
            CbsOptions o;
            o.timeout_s = 0.5;
            const CbsResult r = solve_cbs(inst, o);
            if (r.status == "success") { ++failures; std::printf("FAIL trial %d: oracle vô nghiệm nhưng CBS success\n", trial); }
            continue;
        }
        for (ConflictPolicy p : policies) {
            CbsOptions o;
            o.policy = p;
            o.timeout_s = 5;
            const CbsResult r = solve_cbs(inst, o);
            if (r.status == "timeout") {
                // CBS có thể bùng nổ cây CT khi cost tối ưu cao hơn nhiều so với nút gốc. Không phải lỗi,
                // nhưng cận dưới trả về phải hợp lệ: frontier_lb <= optimum.
                ++hard;
                if (r.frontier_lb > opt) { ++failures; std::printf("FAIL trial %d: timeout với frontier_lb=%lld > optimum=%lld\n", trial, r.frontier_lb, opt); }
                std::printf("  (ca khó) trial %d %s: timeout, optimum=%lld, nút gốc=%lld, frontier_lb=%lld, %lld CT node\n", trial,
                            to_string(p).c_str(), opt, r.independent_lb, r.frontier_lb, r.expanded);
                continue;
            }
            const std::string msg = r.status == "success" ? check_solution(inst, r.paths) : "status=" + r.status;
            if (r.status != "success" || r.cost != opt || !msg.empty()) {
                ++failures;
                for (int y = 0; y < g.height; ++y) {
                    for (int x = 0; x < g.width; ++x) std::printf("%c", g.free(x, y) ? '.' : '@');
                    std::printf("\n");
                }
                for (auto& a : inst.agents) std::printf("  agent (%d,%d)->(%d,%d)\n", g.x_of(a.start), g.y_of(a.start), g.x_of(a.goal), g.y_of(a.goal));
                std::printf("  frontier_lb=%lld independent_lb=%lld expanded=%lld\n", r.frontier_lb, r.independent_lb, r.expanded);
                std::printf("FAIL trial %d policy %s: CBS %s cost=%lld, oracle=%lld %s\n", trial, to_string(p).c_str(),
                            r.status.c_str(), r.cost, opt, msg.c_str());
            }
            // Phần mở rộng phải duyệt đúng cùng cây CT: cùng SOC, số nút mở rộng và số nút sinh ra.
            if (p == ConflictPolicy::CardinalFirst && r.status == "success")
                for (int level = 1; level <= 3; ++level) {
                    CbsOptions e = o;
                    e.incremental = true;
                    e.lazy_shared_mdd = level >= 2;
                    e.reuse_dist = level >= 3;
                    const CbsResult x = solve_cbs(inst, e);
                    ++ext_checked;
                    if (x.status != r.status || x.cost != r.cost || x.expanded != r.expanded || x.generated != r.generated || x.paths != r.paths ||
                        x.mdds_built > r.mdds_built) {
                        ++failures;
                        std::printf("FAIL trial %d: mở rộng mức %d khác bản gốc (%s, cost %lld/%lld, nút %lld/%lld)\n", trial, level,
                                    x.status.c_str(), x.cost, r.cost, x.expanded, r.expanded);
                    }
                }
            if (r.cost > r.independent_lb) ++nontrivial;
            if (r.status == "success" && r.frontier_lb > r.cost) { ++failures; std::printf("FAIL trial %d: frontier_lb > cost\n", trial); }
        }
        ++checked;
    }
    std::printf("%d instance có nghiệm (x3 chính sách), %d vô nghiệm, %d lượt CBS phải tăng cost so với nút gốc, %d lượt timeout (ca khó), %d lỗi\n",
                checked, infeasible, nontrivial, hard, failures);
    std::printf("%d lượt so phần mở rộng với bản gốc\n", ext_checked);
    return failures == 0 && ext_checked > 600 && checked > 200 && nontrivial > 30 && hard <= 3 * 3 ? 0 : 1;
}
