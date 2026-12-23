#include "mapf/conflict.hpp"

#include <algorithm>
#include <sstream>
#include <stdexcept>
#include <tuple>

namespace mapf {

namespace {

int horizon(const Path& p1, const Path& p2) {
    return static_cast<int>(std::max(p1.size(), p2.size()));
}

// Kiểm tra đúng timestep t cho cặp (a1, a2); vertex được kiểm trước edge.
std::optional<Conflict> conflict_at(const Path& p1, const Path& p2, int a1, int a2, int t) {
    const Vertex x1 = location_at(p1, t), x2 = location_at(p2, t);
    if (x1 == x2) return Conflict{a1, a2, ConflictType::Vertex, x1, -1, t};
    if (t >= 1) {
        const Vertex y1 = location_at(p1, t - 1), y2 = location_at(p2, t - 1);
        if (y1 == x2 && y2 == x1 && y1 != x1) return Conflict{a1, a2, ConflictType::Edge, y1, x1, t};
    }
    return std::nullopt;
}

const Path& at(const std::vector<Path>& paths, int i) { return paths[static_cast<size_t>(i)]; }

}  // namespace

bool operator==(const Conflict& a, const Conflict& b) {
    return a.a1 == b.a1 && a.a2 == b.a2 && a.type == b.type && a.v1 == b.v1 && a.v2 == b.v2 && a.t == b.t;
}

bool earlier(const Conflict& a, const Conflict& b) {
    return std::make_tuple(a.t, a.a1, a.a2, static_cast<int>(a.type), a.v1, a.v2) <
           std::make_tuple(b.t, b.a1, b.a2, static_cast<int>(b.type), b.v1, b.v2);
}

std::string to_string(const Conflict& c) {
    std::ostringstream os;
    if (c.type == ConflictType::Vertex)
        os << "vertex<a" << c.a1 << ",a" << c.a2 << ",v" << c.v1 << ",t" << c.t << ">";
    else
        os << "edge<a" << c.a1 << ",a" << c.a2 << ",v" << c.v1 << "->v" << c.v2 << ",t" << c.t << ">";
    return os.str();
}

std::optional<Conflict> first_conflict_between(const Path& p1, const Path& p2, int a1, int a2) {
    if (p1.empty() || p2.empty()) return std::nullopt;
    const int T = horizon(p1, p2);  // từ T-1 trở đi cả hai đứng yên -> không có conflict mới
    for (int t = 0; t < T; ++t)
        if (auto c = conflict_at(p1, p2, a1, a2, t)) return c;
    return std::nullopt;
}

void append_conflicts_between(const Path& p1, const Path& p2, int a1, int a2,
                              const std::function<void(const Conflict&)>& emit) {
    if (p1.empty() || p2.empty()) return;
    const int T = horizon(p1, p2);
    for (int t = 0; t < T; ++t)
        if (auto c = conflict_at(p1, p2, a1, a2, t)) emit(*c);
}

std::vector<Conflict> detect_all(const std::vector<Path>& paths) {
    std::vector<Conflict> out;
    const int k = static_cast<int>(paths.size());
    for (int i = 0; i < k; ++i)
        for (int j = i + 1; j < k; ++j) {
            const Path &p1 = at(paths, i), &p2 = at(paths, j);
            if (p1.empty() || p2.empty()) continue;
            const int T = horizon(p1, p2);
            for (int t = 0; t < T; ++t)
                if (auto c = conflict_at(p1, p2, i, j, t)) out.push_back(*c);
        }
    return out;
}

int count_conflicting_pairs(const std::vector<Path>& paths) {
    int n = 0;
    const int k = static_cast<int>(paths.size());
    for (int i = 0; i < k; ++i)
        for (int j = i + 1; j < k; ++j)
            if (first_conflict_between(at(paths, i), at(paths, j), i, j)) ++n;
    return n;
}

std::optional<ConflictPolicy> parse_policy(const std::string& name) {
    if (name == "first") return ConflictPolicy::First;
    if (name == "earliest") return ConflictPolicy::Earliest;
    if (name == "cardinal") return ConflictPolicy::CardinalFirst;
    return std::nullopt;
}

std::string to_string(ConflictPolicy p) {
    switch (p) {
        case ConflictPolicy::First: return "first";
        case ConflictPolicy::Earliest: return "earliest";
        case ConflictPolicy::CardinalFirst: return "cardinal";
    }
    return "?";
}

std::string to_string(Cardinality c) {
    switch (c) {
        case Cardinality::Cardinal: return "cardinal";
        case Cardinality::SemiCardinal: return "semi-cardinal";
        case Cardinality::NonCardinal: return "non-cardinal";
    }
    return "?";
}

std::optional<Conflict> select_conflict(const std::vector<Path>& paths, ConflictPolicy policy,
                                        const CardinalityFn& classify, SelectionStats* stats,
                                        bool early_stop) {
    const int k = static_cast<int>(paths.size());

    if (policy == ConflictPolicy::First) {
        for (int i = 0; i < k; ++i)
            for (int j = i + 1; j < k; ++j)
                if (auto c = first_conflict_between(at(paths, i), at(paths, j), i, j)) {
                    if (stats) stats->conflicts_seen += 1;
                    return c;
                }
        return std::nullopt;
    }

    if (policy == ConflictPolicy::Earliest) {
        // Duyệt theo thời gian trước: conflict đầu tiên gặp là conflict sớm nhất,
        // và thứ tự duyệt (t, i, j, vertex trước edge) trùng với earlier().
        int T = 0;
        for (const auto& p : paths) T = std::max(T, static_cast<int>(p.size()));
        for (int t = 0; t < T; ++t)
            for (int i = 0; i < k; ++i)
                for (int j = i + 1; j < k; ++j) {
                    const Path &p1 = at(paths, i), &p2 = at(paths, j);
                    if (p1.empty() || p2.empty()) continue;
                    if (auto c = conflict_at(p1, p2, i, j, t)) {
                        if (stats) stats->conflicts_seen += 1;
                        return c;
                    }
                }
        return std::nullopt;
    }

    // CardinalFirst
    if (!classify) throw std::invalid_argument("select_conflict: CardinalFirst cần hàm classify");
    std::optional<Conflict> best;
    int best_rank = 3;
    // Duyệt đúng theo thứ tự earlier() (t, i, j; mỗi (i, j, t) có tối đa một conflict).
    // Conflict tốt nhất theo (rank, earlier) vì vậy là conflict đầu tiên đạt rank nhỏ nhất.
    // Mặc định phân loại hết để có đủ thống kê và để MDD dựng ở nút cha được nút con dùng chung.
    // early_stop = true dừng ngay ở conflict cardinal đầu tiên; conflict chọn ra không đổi.
    int T = 0;
    for (const auto& p : paths) T = std::max(T, static_cast<int>(p.size()));
    for (int t = 0; t < T; ++t)
        for (int i = 0; i < k; ++i)
            for (int j = i + 1; j < k; ++j) {
                const Path &p1 = at(paths, i), &p2 = at(paths, j);
                if (p1.empty() || p2.empty() || t >= horizon(p1, p2)) continue;
                auto c = conflict_at(p1, p2, i, j, t);
                if (!c) continue;
                const Cardinality card = classify(*c);
                const int rank = card == Cardinality::Cardinal ? 0 : card == Cardinality::SemiCardinal ? 1 : 2;
                if (stats) {
                    stats->conflicts_seen += 1;
                    stats->classified += 1;
                    if (rank == 0) stats->cardinal++;
                    else if (rank == 1) stats->semi++;
                    else stats->non++;
                }
                if (rank < best_rank) {
                    best = c;
                    best_rank = rank;
                    if (rank == 0 && early_stop) return best;
                }
            }
    return best;
}

}  // namespace mapf
