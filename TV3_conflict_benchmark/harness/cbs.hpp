// cbs.hpp - CBS harness của TV3 (KHÔNG phải CBS chính thức của nhóm).
//
// Mục đích: có một CBS tối ưu, đã kiểm chứng bằng oracle, để TV3 chạy ablation chọn
// conflict (First / Earliest / Cardinal-first) trước khi CBS của TV1 xong. Khi TV1 tích
// hợp select_conflict() vào CBS chính thức, chạy lại cùng manifest/script bằng executable đó.
//
// Mô hình: lưới 4 hướng + wait, vertex + edge(swap) conflict, stay-at-target, SOC
// (cost agent = thời điểm sớm nhất mà từ đó agent đứng yên ở goal).
#pragma once
#include <memory>
#include <string>
#include <vector>

#include "mapf/conflict.hpp"
#include "mapf/types.hpp"

namespace mapf {

struct CbsOptions {
    ConflictPolicy policy = ConflictPolicy::Earliest;
    double timeout_s = 60.0;
    long long max_generated = 20'000'000;  // chặn trên số CT node (bảo vệ RAM)
    double max_memory_mb = 6000;           // ước lượng bộ nhớ của CT, vượt thì dừng "memout"
    bool cardinal_early_stop = false;      // Cardinal-first: dừng ở conflict cardinal đầu tiên (thử nghiệm)
    // Phần mở rộng (chỉ áp dụng cho Cardinal-first, không làm đổi cây CT; chưa dùng chung được với Bypass):
    bool incremental = false;  // kế thừa bảng conflict từ nút cha, chỉ dò lại agent vừa đổi path
    bool lazy_shared_mdd = false;  // phân loại lười; mỗi (agent, tập ràng buộc) dựng MDD tối đa một lần
    bool reuse_dist = false;   // dùng lại bảng khoảng cách của tầng thấp khi dựng MDD
};

struct CbsResult {
    std::string status = "error";  // success | timeout | memout | infeasible | error
    std::vector<Path> paths;
    long long cost = -1;
    long long independent_lb = -1;   // tổng đường ngắn nhất riêng lẻ (= cost nút gốc)
    long long frontier_lb = -1;      // cost của CT node cuối cùng được pop (best-first => cận dưới hợp lệ)
    long long expanded = 0, generated = 0;
    long long ll_calls = 0, ll_expanded = 0;
    long long mdds_built = 0;
    SelectionStats sel;
    double runtime_s = 0, lowlevel_s = 0, select_s = 0;
};

CbsResult solve_cbs(const Instance& inst, const CbsOptions& opt);

double current_memory_mb();  // working set / RSS hiện tại của tiến trình
double peak_memory_mb();     // đỉnh bộ nhớ của tiến trình

// Kiểm tra lời giải độc lập với CBS: path bắt đầu ở start, kết thúc ở goal, mỗi bước là
// move 4 hướng hoặc wait trên ô trống, không có vertex/edge conflict. Trả về "" nếu hợp lệ.
std::string check_solution(const Instance& inst, const std::vector<Path>& paths);

}  // namespace mapf
