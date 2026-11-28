// root_stats: công cụ kiểm tra của TV3 trên instance thật (CHƯA phải solver).
// Dựng nút gốc của CBS như CBS sẽ làm: mỗi agent đi một đường ngắn nhất riêng (lấy từ MDD),
// rồi đếm conflict ở nút gốc và phân loại cardinal. Đồng thời in independent lower bound
// (tổng đường ngắn nhất, mục 7 kế hoạch V4).
// Nhận đúng giao diện dòng lệnh của executable chung để thử runner end-to-end:
//   root_stats --instance X.inst --solver root --w 1 --seed 0 --timeout 60 --output out.json [--conflict earliest]
#include <chrono>
#include <cstdio>
#include <deque>
#include <fstream>
#include <limits>
#include <functional>
#include <map>
#include <stdexcept>
#include <string>
#include <vector>

#include "mapf/conflict.hpp"
#include "mapf/instance_io.hpp"
#include "mapf/mdd.hpp"

using namespace mapf;

static int bfs_dist(const Grid& g, Vertex s, Vertex goal) {
    std::vector<int> d(static_cast<size_t>(g.width * g.height), -1);
    std::deque<Vertex> q{s};
    d[static_cast<size_t>(s)] = 0;
    Vertex nb[4];
    while (!q.empty()) {
        Vertex v = q.front();
        q.pop_front();
        if (v == goal) return d[static_cast<size_t>(v)];
        int n = g.neighbors(v, nb);
        for (int i = 0; i < n; ++i)
            if (d[static_cast<size_t>(nb[i])] < 0) {
                d[static_cast<size_t>(nb[i])] = d[static_cast<size_t>(v)] + 1;
                q.push_back(nb[i]);
            }
    }
    return -1;
}

static bool adjacent_or_same(const Grid& g, Vertex a, Vertex b) {
    if (a == b) return true;
    Vertex nb[4];
    int n = g.neighbors(a, nb);
    for (int i = 0; i < n; ++i)
        if (nb[i] == b) return true;
    return false;
}

// Lấy một đường đi tối ưu từ MDD (chọn đỉnh có chỉ số nhỏ nhất ở mỗi level: tất định).
static Path path_from_mdd(const Grid& g, const Mdd& m) {
    Path p{m.levels[0][0]};
    for (int t = 1; t <= m.depth; ++t)
        for (Vertex v : m.levels[static_cast<size_t>(t)])
            if (adjacent_or_same(g, p.back(), v)) { p.push_back(v); break; }
    return p;
}

int main(int argc, char** argv) {
    std::map<std::string, std::string> arg;
    for (int i = 1; i + 1 < argc; i += 2) arg[argv[i]] = argv[i + 1];
    if (!arg.count("--instance")) {
        std::fprintf(stderr, "usage: root_stats --instance X.inst [--output out.json] [--conflict first|earliest|cardinal]\n");
        return 2;
    }
    const auto t0 = std::chrono::steady_clock::now();
    std::string status = "root_only", error;
    long long lb = 0;
    int k = 0, vertex_c = 0, edge_c = 0, pairs = 0;
    SelectionStats st;
    std::string selected = "";
    try {
        Instance inst = read_instance(arg["--instance"]);
        k = static_cast<int>(inst.agents.size());
        std::vector<Mdd> mdds;
        std::vector<Path> paths;
        for (const Agent& a : inst.agents) {
            int d = bfs_dist(inst.grid, a.start, a.goal);
            if (d < 0) throw std::runtime_error("agent không tới được goal");
            lb += d;
            mdds.push_back(build_mdd(inst.grid, a.start, a.goal, d));
            if (mdds.back().empty()) throw std::runtime_error("MDD rỗng tại cost = BFS (lỗi logic)");
            paths.push_back(path_from_mdd(inst.grid, mdds.back()));
            if (path_cost(paths.back()) != d || paths.back().back() != a.goal)
                throw std::runtime_error("path lấy từ MDD sai độ dài hoặc không tới goal");
        }
        for (const Conflict& c : detect_all(paths)) (c.type == ConflictType::Vertex ? vertex_c : edge_c)++;
        pairs = count_conflicting_pairs(paths);
        auto policy = parse_policy(arg.count("--conflict") ? arg["--conflict"] : "cardinal");
        if (!policy) throw std::runtime_error("--conflict không hợp lệ");
        MddCardinality cls([&](int a) { return mdds[static_cast<size_t>(a)]; });
        auto c = select_conflict(paths, *policy, std::ref(cls), &st);
        if (c) selected = to_string(*c) + " " + to_string(cls(*c));
    } catch (const std::exception& e) {
        status = "error";
        error = e.what();
    }
    const double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    char buf[1024];
    std::snprintf(buf, sizeof buf,
                  "{\"status\":\"%s\",\"error\":\"%s\",\"agents\":%d,\"independent_lb\":%lld,"
                  "\"root_vertex_conflicts\":%d,\"root_edge_conflicts\":%d,\"root_conflicting_pairs\":%d,"
                  "\"cardinal\":%lld,\"semi\":%lld,\"non\":%lld,\"selected\":\"%s\",\"runtime\":%.6f}",
                  status.c_str(), error.c_str(), k, lb, vertex_c, edge_c, pairs, st.cardinal, st.semi, st.non,
                  selected.c_str(), secs);
    if (arg.count("--output")) {
        std::ofstream(arg["--output"]) << buf << "\n";
    } else {
        std::printf("%s\n", buf);
    }
    return status == "error" ? 1 : 0;
}
