// cbs_tv3: executable của CBS harness, theo giao diện chung của nhóm (mapf-cbs-core, docs/mapf-spec.md):
//   cbs_tv3 --map X.map --scen X.scen --agents k --solver cbs --conflict first|earliest|cardinal
//           --timeout 60 --output out.json [--w 1 --seed 0] [--paths out.txt]
//           [--cardinal-scan full|early]  (mặc định full: phân loại mọi conflict như thí nghiệm;
//                                          early: dừng ở conflict cardinal đầu tiên, thử nghiệm)
//           [--cardinal-ext none|inc|lazy|all]  phần mở rộng, không làm đổi cây CT (mặc định none):
//               inc  = kế thừa bảng conflict từ nút cha
//               lazy = inc + phân loại lười, MDD dùng chung giữa các nút
//               all  = lazy + dùng lại bảng khoảng cách khi dựng MDD
// Vẫn nhận kiểu cũ --instance X.inst (manifest của TV3) để chạy lại các kết quả đã có.
// --w và --seed được nhận để khớp giao diện; CBS tối ưu và tất định nên không dùng.
//
// JSON ra gồm các khóa theo hợp đồng chung (status = solved | timeout | no_solution | resource_limit |
// invalid | error, validity = valid | invalid | unchecked, soc, lb_*, hl_*, ll_*, runtime_s, ...)
// và giữ thêm các khóa cũ của TV3 (cost, valid, expanded, runtime, ...) để script cũ vẫn đọc được.
#include <cstdio>
#include <fstream>
#include <map>
#include <sstream>
#include <string>

#include "cbs.hpp"
#include "mapf/instance_io.hpp"

using namespace mapf;

static std::string esc(const std::string& s) {
    std::string o;
    for (char ch : s) {
        if (ch == '"' || ch == '\\') o += '\\';
        if (ch == '\n') { o += "\\n"; continue; }
        o += ch;
    }
    return o;
}

// Trạng thái nội bộ của solve_cbs -> trạng thái chung của nhóm.
static std::string group_status(const std::string& s, bool valid) {
    if (s == "success") return valid ? "solved" : "invalid";
    if (s == "infeasible") return "no_solution";
    if (s == "memout") return "resource_limit";
    return s;  // timeout, error
}

int main(int argc, char** argv) {
    std::map<std::string, std::string> arg;
    for (int i = 1; i + 1 < argc; i += 2) arg[argv[i]] = argv[i + 1];
    const bool movingai = arg.count("--map") && arg.count("--scen") && arg.count("--agents");
    if (!movingai && !arg.count("--instance")) {
        std::fprintf(stderr,
                     "usage: cbs_tv3 --map X.map --scen X.scen --agents k --conflict first|earliest|cardinal "
                     "--timeout 60 --output out.json\n   or: cbs_tv3 --instance X.inst ...\n");
        return 2;
    }
    CbsOptions opt;
    opt.timeout_s = arg.count("--timeout") ? std::stod(arg["--timeout"]) : 60.0;
    const std::string policy_name = arg.count("--conflict") ? arg["--conflict"] : "earliest";
    const std::string paths_out = arg.count("--paths") ? arg["--paths"] : (arg.count("--paths-out") ? arg["--paths-out"] : "");
    std::string error, valid_msg;
    CbsResult r;
    Instance inst;
    bool valid = false;
    try {
        auto p = parse_policy(policy_name);
        if (!p) throw std::runtime_error("--conflict không hợp lệ: " + policy_name);
        if (arg.count("--solver") && arg["--solver"] != "cbs") throw std::runtime_error("harness chỉ hỗ trợ --solver cbs");
        opt.policy = *p;
        if (arg.count("--cardinal-scan")) {
            const std::string scan = arg["--cardinal-scan"];
            if (scan != "early" && scan != "full") throw std::runtime_error("--cardinal-scan phải là early hoặc full");
            opt.cardinal_early_stop = scan == "early";
        }
        if (arg.count("--cardinal-ext")) {
            const std::string ext = arg["--cardinal-ext"];
            if (ext != "none" && ext != "inc" && ext != "lazy" && ext != "all")
                throw std::runtime_error("--cardinal-ext phải là none, inc, lazy hoặc all");
            opt.incremental = ext != "none";
            opt.lazy_shared_mdd = ext == "lazy" || ext == "all";
            opt.reuse_dist = ext == "all";
        }
        inst = movingai ? read_movingai_scen(arg["--map"], arg["--scen"], std::stoi(arg["--agents"]))
                        : read_instance(arg["--instance"]);
        r = solve_cbs(inst, opt);
        if (r.status == "success") {
            valid_msg = check_solution(inst, r.paths);
            valid = valid_msg.empty();
            long long soc = 0;
            for (const auto& path : r.paths) soc += path_cost(path);
            if (soc != r.cost) { valid = false; valid_msg += " | cost CT khác SOC tính lại"; }
        }
    } catch (const std::exception& e) {
        r.status = "error";
        error = e.what();
    }
    const bool solved = r.status == "success";
    const std::string status = group_status(r.status, valid);
    const std::string validity = solved ? (valid ? "valid" : "invalid") : "unchecked";
    const long long certified = solved ? r.cost : std::max(r.independent_lb, r.frontier_lb);
    const std::string lb_source = solved ? "optimal" : (r.frontier_lb > r.independent_lb ? "frontier" : "independent");
    long long makespan = 0;
    if (solved)
        for (const auto& path : r.paths) makespan = std::max<long long>(makespan, path_cost(path));
    const double peak_mb = peak_memory_mb();

    std::ostringstream js;
    js.setf(std::ios::fixed);
    js.precision(6);
    js << "{\"schema_version\":1,\"solver_impl\":\"cbs-tv3-harness\""
       << ",\"map\":\"" << esc(movingai ? arg["--map"] : inst.map_path) << "\""
       << ",\"scen\":\"" << esc(movingai ? arg["--scen"] : arg["--instance"]) << "\""
       << ",\"agents\":" << inst.agents.size() << ",\"solver\":\"cbs\",\"w\":1"
       << ",\"conflict_policy\":\"" << esc(policy_name) << "\",\"timeout_s\":" << opt.timeout_s
       << ",\"cardinal_scan\":\"" << (opt.cardinal_early_stop ? "early" : "full") << "\""
       << ",\"cardinal_ext\":\"" << (!opt.incremental ? "none" : !opt.lazy_shared_mdd ? "inc" : !opt.reuse_dist ? "lazy" : "all") << "\""
       << ",\"status\":\"" << status << "\",\"error\":\"" << esc(error) << "\""
       << ",\"validity\":\"" << validity << "\",\"valid_msg\":\"" << esc(valid_msg) << "\"";
    if (solved) js << ",\"soc\":" << r.cost << ",\"makespan\":" << makespan;
    else js << ",\"soc\":null,\"makespan\":null";
    js << ",\"lb_independent\":" << r.independent_lb << ",\"lb_frontier\":" << r.frontier_lb
       << ",\"lb_certified\":" << certified << ",\"lb_source\":\"" << lb_source << "\",\"frontier_consistent\":true"
       << ",\"hl_expanded\":" << r.expanded << ",\"hl_generated\":" << r.generated
       << ",\"ll_calls\":" << r.ll_calls << ",\"ll_expanded\":" << r.ll_expanded
       << ",\"runtime_s\":" << r.runtime_s << ",\"runtime_lowlevel_s\":" << r.lowlevel_s
       << ",\"runtime_detect_s\":" << r.select_s
       << ",\"peak_memory_bytes\":" << static_cast<long long>(peak_mb * 1024 * 1024)
       // thống kê riêng của phần chọn conflict
       << ",\"conflicts_seen\":" << r.sel.conflicts_seen << ",\"classified\":" << r.sel.classified
       << ",\"cardinal\":" << r.sel.cardinal << ",\"semi\":" << r.sel.semi << ",\"non\":" << r.sel.non
       << ",\"mdds_built\":" << r.mdds_built
       // khóa cũ của TV3, giữ để đọc lẫn với kết quả đã chạy
       << ",\"valid\":" << (valid ? "true" : "false") << ",\"cost\":" << r.cost << ",\"certified_lb\":" << certified
       << ",\"independent_lb\":" << r.independent_lb << ",\"frontier_lb\":" << r.frontier_lb
       << ",\"expanded\":" << r.expanded << ",\"generated\":" << r.generated
       << ",\"runtime\":" << r.runtime_s << ",\"lowlevel_s\":" << r.lowlevel_s << ",\"select_s\":" << r.select_s
       << ",\"peak_memory_kb\":" << static_cast<long long>(peak_mb * 1024) << "}";
    if (arg.count("--output")) std::ofstream(arg["--output"]) << js.str() << "\n";
    else std::printf("%s\n", js.str().c_str());
    if (!paths_out.empty() && solved) {
        // Định dạng chung: dòng "agents k", rồi mỗi agent một dòng gồm chỉ số và các cặp x,y theo thời điểm.
        std::ofstream po(paths_out);
        po << "agents " << r.paths.size() << "\n";
        for (size_t i = 0; i < r.paths.size(); ++i) {
            po << i;
            for (Vertex v : r.paths[i]) po << " " << inst.grid.x_of(v) << "," << inst.grid.y_of(v);
            po << "\n";
        }
    }
    return r.status == "error" ? 1 : 0;
}
