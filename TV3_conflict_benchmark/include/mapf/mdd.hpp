// mdd.hpp - Multi-value Decision Diagram (MDD) và phân loại cardinal (owner: TV3).
//
// MDD_i với cost c: levels[t] = tập đỉnh mà agent i có thể đứng tại t trên MỘT
// đường đi tối ưu (cost đúng bằng c) thỏa mọi ràng buộc của CT node hiện tại.
// (Sharon et al. 2013 - ICTS; Boyarski et al. 2015 - ICBS.)
//
// Phân loại conflict (Boyarski et al. 2015):
//  * Cardinal      : split ra 2 con, CẢ HAI con đều tăng cost.
//  * Semi-cardinal : chỉ MỘT con tăng cost.
//  * Non-cardinal  : không con nào tăng cost.
// Agent i "bị ép" bởi conflict tại t nếu levels[t] chỉ có 1 đỉnh và đỉnh đó là
// đỉnh va chạm (với edge: levels[t-1] = {u} và levels[t] = {v}).
//
// Ràng buộc của CT node do TV1 quản lý; TV1 truyền vào qua MddConstraints
// (callback), nên file này không phụ thuộc cấu trúc constraint table của TV1.
#pragma once
#include <functional>
#include <unordered_map>
#include <vector>

#include "mapf/conflict.hpp"
#include "mapf/types.hpp"

namespace mapf {

struct MddConstraints {
    // true nếu agent bị cấm ở đỉnh v tại thời điểm t
    std::function<bool(Vertex v, int t)> vertex_blocked;
    // true nếu agent bị cấm đi u -> v đến tại thời điểm t
    std::function<bool(Vertex u, Vertex v, int t)> edge_blocked;
    // Thời điểm lớn nhất mà goal bị cấm (vertex constraint trên goal), -1 nếu không có.
    // Path cost c chỉ hợp lệ nếu c > goal_last_blocked (vì sau c agent đứng yên ở goal).
    int goal_last_blocked = -1;
};

struct Mdd {
    int depth = -1;                             // = cost c; -1 nếu không tồn tại path cost c
    std::vector<std::vector<Vertex>> levels;    // levels[0..depth], mỗi level đã sắp xếp
    bool empty() const { return depth < 0; }
    int width(int t) const { return static_cast<int>(levels[static_cast<size_t>(t)].size()); }
};

// Dựng MDD cho một agent với cost cho trước. O(c * |V|) thời gian và bộ nhớ.
// dist_to_goal: bảng khoảng cách BFS tới goal nếu bên gọi đã có (CBS luôn có sẵn để làm heuristic);
// nullptr thì hàm tự chạy BFS.
Mdd build_mdd(const Grid& grid, Vertex start, Vertex goal, int cost, const MddConstraints& cons = {},
              const std::vector<int>* dist_to_goal = nullptr);

// Agent `agent` (là a1 hoặc a2 của c) có bắt buộc đi qua chỗ va chạm không?
bool mdd_forces(const Mdd& mdd, const Conflict& c, int agent);

Cardinality classify_with_mdds(const Conflict& c, const Mdd& m1, const Mdd& m2);

// Bộ phân loại dùng trong một CT node: dựng MDD lười theo agent và cache lại.
// builder(agent) phải dựng MDD theo cost path hiện tại + ràng buộc của node đó.
class MddCardinality {
public:
    using Builder = std::function<Mdd(int agent)>;
    explicit MddCardinality(Builder builder) : builder_(std::move(builder)) {}
    Cardinality operator()(const Conflict& c);
    int mdds_built() const { return built_; }

private:
    const Mdd& get(int agent);
    Builder builder_;
    std::unordered_map<int, Mdd> cache_;
    int built_ = 0;
};

}  // namespace mapf
