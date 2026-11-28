// types.hpp - Kiểu dữ liệu MAPF dùng chung.
// ĐỀ XUẤT cho W1: TV1 là owner của "MAPF specification & SOC"; nếu TV1 chốt
// kiểu khác, chỉ cần sửa file này và instance_io.cpp, phần conflict giữ nguyên.
#pragma once
#include <cstdint>
#include <string>
#include <vector>

namespace mapf {

using Vertex = int;  // chỉ số ô lưới: y * width + x

struct Grid {
    int width = 0;
    int height = 0;
    std::vector<std::uint8_t> passable;  // row-major, 1 = đi được

    Vertex id(int x, int y) const { return y * width + x; }
    int x_of(Vertex v) const { return v % width; }
    int y_of(Vertex v) const { return v / width; }
    bool in_bounds(int x, int y) const { return x >= 0 && y >= 0 && x < width && y < height; }
    bool free(int x, int y) const { return in_bounds(x, y) && passable[static_cast<size_t>(id(x, y))] != 0; }
    bool free(Vertex v) const { return v >= 0 && v < width * height && passable[static_cast<size_t>(v)] != 0; }

    // Láng giềng 4 hướng (không gồm wait). Trả về số láng giềng ghi vào out.
    int neighbors(Vertex v, Vertex out[4]) const {
        static const int dx[4] = {1, -1, 0, 0};
        static const int dy[4] = {0, 0, 1, -1};
        int n = 0;
        const int x = x_of(v), y = y_of(v);
        for (int d = 0; d < 4; ++d)
            if (free(x + dx[d], y + dy[d])) out[n++] = id(x + dx[d], y + dy[d]);
        return n;
    }
};

struct Agent {
    Vertex start = -1;
    Vertex goal = -1;
};

struct Instance {
    Grid grid;
    std::vector<Agent> agents;
    std::string map_path;
};

// path[t] = vị trí tại timestep t. Quy ước stay-at-target: sau khi hết path,
// agent đứng yên ở path.back() mãi mãi.
using Path = std::vector<Vertex>;

inline Vertex location_at(const Path& p, int t) {
    if (p.empty()) return -1;
    return t < static_cast<int>(p.size()) ? p[static_cast<size_t>(t)] : p.back();
}

// SOC theo quy ước của kế hoạch: wait sau khi đã tới goal và đứng yên không tính.
// Cost của 1 agent = thời điểm sớm nhất t mà từ t trở đi agent đứng yên ở đỉnh cuối.
inline int path_cost(const Path& p) {
    if (p.empty()) return 0;
    int last = static_cast<int>(p.size()) - 1;
    while (last > 0 && p[static_cast<size_t>(last - 1)] == p.back()) --last;
    return last;
}

}  // namespace mapf
