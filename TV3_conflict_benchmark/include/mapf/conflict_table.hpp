// conflict_table.hpp - Phần mở rộng của TV3: chọn conflict tăng dần cho Cardinal-first.
//
// Nút con của CT chỉ khác nút cha ở path và ràng buộc của MỘT agent a. Vì vậy:
//  * mọi conflict không chứa a được giữ nguyên, kể cả loại cardinal đã biết;
//  * chỉ cần dò lại k-1 cặp có a, thay vì k(k-1)/2 cặp.
// Bảng luôn được giữ theo thứ tự earlier(), nên conflict cardinal đầu tiên trong bảng là
// conflict mà select_conflict(CardinalFirst) sẽ chọn. Cây CT vì thế không đổi.
#pragma once
#include <vector>

#include "mapf/conflict.hpp"

namespace mapf {

struct TrackedConflict {
    Conflict c;
    signed char rank = -1;  // 0 cardinal, 1 semi, 2 non; -1 = chưa phân loại
};

class ConflictTable {
public:
    // Dò mọi cặp. O(k^2 * T).
    static ConflictTable from_scratch(const std::vector<Path>& paths);
    // Bảng của nút con khi chỉ path (hoặc ràng buộc) của `agent` thay đổi so với `parent`.
    // O(k * T + m log m), m = số conflict.
    static ConflictTable derive(const ConflictTable& parent, const std::vector<Path>& paths, int agent);

    // Trả về đúng conflict mà select_conflict(CardinalFirst) trả về. Loại đã có trong bảng thì
    // dùng lại; loại mới tính được ghi vào bảng để nút con kế thừa.
    // lazy = true: dừng ở conflict cardinal đầu tiên, phần còn lại để ngỏ.
    std::optional<Conflict> select(const CardinalityFn& classify, SelectionStats* stats = nullptr, bool lazy = true);

    int pairs_with(int agent) const;  // số cặp có conflict chứa agent
    const std::vector<TrackedConflict>& items() const { return items_; }

private:
    std::vector<TrackedConflict> items_;  // tăng dần theo earlier()
};

}  // namespace mapf
