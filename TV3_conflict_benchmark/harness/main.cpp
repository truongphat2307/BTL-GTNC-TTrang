// cbs_tv3: executable của CBS harness, cùng giao diện dòng lệnh với executable chung (mục 3 kế hoạch V4):
//   cbs_tv3 --instance X.inst --solver cbs --w 1 --seed 0 --timeout 60 --output out.json --conflict first|earliest|cardinal
//           [--paths-out paths.txt]
// --w và --seed được nhận để khớp giao diện; CBS tối ưu và tất định nên không dùng.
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

int main(int argc, char** argv) {
    std::map<std::string, std::string> arg;
    for (int i = 1; i + 1 < argc; i += 2) arg[argv[i]] = argv[i + 1];
    if (!arg.count("--instance")) {
        std::fprintf(stderr, "usage: cbs_tv3 --instance X.inst --timeout 60 --output out.json --conflict first|earliest|cardinal\n");
        return 2;
    }
    CbsOptions opt;
    opt.timeout_s = arg.count("--timeout") ? std::stod(arg["--timeout"]) : 60.0;
    std::string policy_name = arg.count("--conflict") ? arg["--conflict"] : "earliest";
    std::string error, valid_msg;
    CbsResult r;
    Instance inst;
    bool valid = false;
    try {
        auto p = parse_policy(policy_name);
        if (!p) throw std::runtime_error("--conflict không hợp lệ: " + policy_name);
        if (arg.count("--solver") && arg["--solver"] != "cbs") throw std::runtime_error("harness chỉ hỗ trợ --solver cbs");
        opt.policy = *p;
        inst = read_instance(arg["--instance"]);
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
    const long long certified = r.status == "success" ? r.cost : std::max(r.independent_lb, r.frontier_lb);
    std::ostringstream js;
    js.setf(std::ios::fixed);
    js.precision(6);
    js << "{\"solver_impl\":\"cbs-tv3-harness\",\"status\":\"" << r.status << "\",\"error\":\"" << esc(error) << "\""
       << ",\"conflict_policy\":\"" << esc(policy_name) << "\",\"agents\":" << inst.agents.size()
       << ",\"valid\":" << (valid ? "true" : "false") << ",\"valid_msg\":\"" << esc(valid_msg) << "\""
       << ",\"cost\":" << r.cost << ",\"certified_lb\":" << certified
       << ",\"independent_lb\":" << r.independent_lb << ",\"frontier_lb\":" << r.frontier_lb
       << ",\"lb_source\":\"" << (r.status == "success" ? "optimal" : (r.frontier_lb > r.independent_lb ? "frontier" : "independent")) << "\""
       << ",\"expanded\":" << r.expanded << ",\"generated\":" << r.generated
       << ",\"ll_calls\":" << r.ll_calls << ",\"ll_expanded\":" << r.ll_expanded
       << ",\"conflicts_seen\":" << r.sel.conflicts_seen << ",\"classified\":" << r.sel.classified
       << ",\"cardinal\":" << r.sel.cardinal << ",\"semi\":" << r.sel.semi << ",\"non\":" << r.sel.non
       << ",\"mdds_built\":" << r.mdds_built
       << ",\"runtime\":" << r.runtime_s << ",\"lowlevel_s\":" << r.lowlevel_s << ",\"select_s\":" << r.select_s
       << ",\"peak_memory_kb\":" << static_cast<long long>(peak_memory_mb() * 1024) << "}";
    if (arg.count("--output")) std::ofstream(arg["--output"]) << js.str() << "\n";
    else std::printf("%s\n", js.str().c_str());
    if (arg.count("--paths-out") && r.status == "success") {
        std::ofstream po(arg["--paths-out"]);
        for (size_t i = 0; i < r.paths.size(); ++i) {
            po << "agent " << i << ":";
            for (Vertex v : r.paths[i]) po << " (" << inst.grid.x_of(v) << "," << inst.grid.y_of(v) << ")";
            po << "\n";
        }
    }
    return r.status == "error" ? 1 : 0;
}
