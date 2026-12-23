// conflict.hpp - Phát hiện và chọn conflict cho CBS (owner: TV3).
//
// Quy ước thời gian (cần TV1 + TV2 review ở W1):
//  * Vertex conflict <a1, a2, v, t>: cả hai agent ở đỉnh v tại timestep t.
//  * Edge conflict <a1, a2, u, v, t>: trong khoảng [t-1, t], a1 đi u -> v
//    còn a2 đi v -> u (đổi chỗ trên cùng một cạnh). t là thời điểm ĐẾN.
//  * Stay-at-target: agent đã hết path thì đứng yên ở đỉnh cuối.
//
// Ràng buộc CBS sinh từ conflict (TV1 dùng khi split):
//  * Vertex: a1 không ở v tại t;  a2 không ở v tại t.
//  * Edge  : a1 không đi u->v đến tại t;  a2 không đi v->u đến tại t.
#pragma once
#include <functional>
#include <optional>
#include <string>
#include <vector>

#include "mapf/types.hpp"

namespace mapf {

enum class ConflictType { Vertex, Edge };

struct Conflict {
    int a1 = -1;
    int a2 = -1;           // luôn a1 < a2
    ConflictType type = ConflictType::Vertex;
    Vertex v1 = -1;        // Vertex: đỉnh va chạm.  Edge: đỉnh xuất phát của a1
    Vertex v2 = -1;        // Vertex: -1.            Edge: đỉnh đến của a1
    int t = -1;            // Vertex: timestep.      Edge: thời điểm đến
};

bool operator==(const Conflict& a, const Conflict& b);
std::string to_string(const Conflict& c);

// Thứ tự toàn phần dùng để tie-break cố định (tái lập được giữa các lần chạy):
// (t, a1, a2, Vertex trước Edge, v1, v2).
bool earlier(const Conflict& a, const Conflict& b);

// Conflict sớm nhất (theo earlier) giữa hai path, hoặc nullopt.
std::optional<Conflict> first_conflict_between(const Path& p1, const Path& p2, int a1, int a2);

// Gọi emit cho mọi conflict giữa hai path (a1 < a2), theo thời điểm tăng dần.
void append_conflicts_between(const Path& p1, const Path& p2, int a1, int a2,
                              const std::function<void(const Conflict&)>& emit);

// Tất cả conflict của mọi cặp agent, mọi timestep. O(k^2 * T).
std::vector<Conflict> detect_all(const std::vector<Path>& paths);

// Số cặp agent có ít nhất 1 conflict (TV2 có thể dùng làm heuristic d cho FOCAL của ECBS).
int count_conflicting_pairs(const std::vector<Path>& paths);

// ---------------------------------------------------------------------------
// Chọn conflict để split
enum class ConflictPolicy {
    First,          // P0: duyệt cặp (i<j) theo chỉ số, lấy conflict sớm nhất của cặp đầu tiên có conflict
    Earliest,       // P0: conflict có t nhỏ nhất trên toàn bộ các cặp
    CardinalFirst   // P0 mục tiêu: cardinal > semi-cardinal > non-cardinal, hòa thì theo earlier()
};

std::optional<ConflictPolicy> parse_policy(const std::string& name);  // "first" | "earliest" | "cardinal"
std::string to_string(ConflictPolicy p);

enum class Cardinality { Cardinal, SemiCardinal, NonCardinal };
std::string to_string(Cardinality c);

using CardinalityFn = std::function<Cardinality(const Conflict&)>;

struct SelectionStats {
    long long conflicts_seen = 0;   // số conflict đã phát hiện khi chọn
    long long classified = 0;       // số lần gọi phân loại cardinal
    long long cardinal = 0, semi = 0, non = 0;
};

// Hàm hook mà CBS của TV1 gọi ở mỗi CT node.
// CardinalFirst bắt buộc truyền classify (xem mdd.hpp: MddCardinality).
// Với CardinalFirst, mặc định phân loại mọi conflict (cách chạy của thí nghiệm). Nếu
// early_stop = true thì dừng ở conflict cardinal đầu tiên theo earlier(): conflict được
// chọn giống hệt, nhưng MDD của các agent phía sau chưa được dựng ở nút cha nên hai nút
// con phải dựng riêng; lợi ích đo được không ổn định (xem README).
std::optional<Conflict> select_conflict(const std::vector<Path>& paths, ConflictPolicy policy,
                                        const CardinalityFn& classify = {},
                                        SelectionStats* stats = nullptr,
                                        bool early_stop = false);

}  // namespace mapf
