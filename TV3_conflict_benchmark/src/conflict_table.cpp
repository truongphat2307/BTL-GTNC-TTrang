#include "mapf/conflict_table.hpp"

#include <algorithm>
#include <stdexcept>

namespace mapf {

namespace {

bool by_time(const TrackedConflict& a, const TrackedConflict& b) { return earlier(a.c, b.c); }

}  // namespace

ConflictTable ConflictTable::from_scratch(const std::vector<Path>& paths) {
    ConflictTable out;
    for (const Conflict& c : detect_all(paths)) out.items_.push_back({c, -1});
    std::sort(out.items_.begin(), out.items_.end(), by_time);
    return out;
}

ConflictTable ConflictTable::derive(const ConflictTable& parent, const std::vector<Path>& paths, int agent) {
    std::vector<TrackedConflict> fresh;
    const Path& pa = paths[static_cast<size_t>(agent)];
    for (int j = 0; j < static_cast<int>(paths.size()); ++j) {
        if (j == agent) continue;
        const Path& pj = paths[static_cast<size_t>(j)];
        if (agent < j) append_conflicts_between(pa, pj, agent, j, [&](const Conflict& c) { fresh.push_back({c, -1}); });
        else append_conflicts_between(pj, pa, j, agent, [&](const Conflict& c) { fresh.push_back({c, -1}); });
    }
    std::sort(fresh.begin(), fresh.end(), by_time);

    // Trộn hai dãy đã sắp xếp: phần giữ lại của nút cha và phần vừa dò.
    ConflictTable out;
    out.items_.reserve(parent.items_.size() + fresh.size());
    auto f = fresh.begin();
    for (const TrackedConflict& it : parent.items_) {
        if (it.c.a1 == agent || it.c.a2 == agent) continue;
        while (f != fresh.end() && by_time(*f, it)) out.items_.push_back(*f++);
        out.items_.push_back(it);
    }
    out.items_.insert(out.items_.end(), f, fresh.end());
    return out;
}

std::optional<Conflict> ConflictTable::select(const CardinalityFn& classify, SelectionStats* stats, bool lazy) {
    if (!classify) throw std::invalid_argument("ConflictTable::select: cần hàm classify");
    const TrackedConflict* best = nullptr;
    if (stats) stats->conflicts_seen += static_cast<long long>(items_.size());
    // Dừng sớm chỉ cần biết conflict cardinal đầu tiên theo thứ tự bảng.
    for (TrackedConflict& it : items_) {
        if (it.rank < 0) {
            const Cardinality k = classify(it.c);
            it.rank = k == Cardinality::Cardinal ? 0 : k == Cardinality::SemiCardinal ? 1 : 2;
            if (stats) {
                stats->classified += 1;
                if (it.rank == 0) stats->cardinal++;
                else if (it.rank == 1) stats->semi++;
                else stats->non++;
            }
        }
        if (!best || it.rank < best->rank) best = &it;
        if (best->rank == 0 && lazy) break;
    }
    if (!best) return std::nullopt;
    return best->c;
}

int ConflictTable::pairs_with(int agent) const {
    std::vector<int> other;
    for (const TrackedConflict& it : items_) {
        if (it.c.a1 == agent) other.push_back(it.c.a2);
        else if (it.c.a2 == agent) other.push_back(it.c.a1);
    }
    std::sort(other.begin(), other.end());
    return static_cast<int>(std::unique(other.begin(), other.end()) - other.begin());
}

}  // namespace mapf
