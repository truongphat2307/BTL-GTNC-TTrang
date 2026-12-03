#include "mapf/instance_io.hpp"

#include <fstream>
#include <sstream>
#include <stdexcept>
#include <unordered_set>

namespace mapf {

namespace {

[[noreturn]] void fail(const std::string& path, const std::string& msg) {
    throw std::runtime_error(path + ": " + msg);
}

std::string parent_dir(const std::string& path) {
    const auto pos = path.find_last_of("/\\");
    return pos == std::string::npos ? std::string() : path.substr(0, pos + 1);
}

bool is_absolute(const std::string& p) {
    return (!p.empty() && (p[0] == '/' || p[0] == '\\')) || (p.size() > 1 && p[1] == ':');
}

}  // namespace

Grid read_movingai_map(const std::string& path) {
    std::ifstream in(path);
    if (!in) fail(path, "không mở được file map");
    Grid g;
    std::string key;
    while (in >> key && key != "map") {
        if (key == "height") in >> g.height;
        else if (key == "width") in >> g.width;
        else if (key == "type") in >> key;  // bỏ qua giá trị (octile)
        else fail(path, "khóa không hợp lệ: " + key);
    }
    if (key != "map" || g.width <= 0 || g.height <= 0) fail(path, "thiếu header height/width/map");
    g.passable.assign(static_cast<size_t>(g.width) * static_cast<size_t>(g.height), 0);
    std::string row;
    for (int y = 0; y < g.height; ++y) {
        if (!(in >> row) || static_cast<int>(row.size()) < g.width) fail(path, "thiếu hàng " + std::to_string(y));
        for (int x = 0; x < g.width; ++x) {
            const char ch = row[static_cast<size_t>(x)];
            g.passable[static_cast<size_t>(g.id(x, y))] = (ch == '.' || ch == 'G' || ch == 'S') ? 1 : 0;
        }
    }
    return g;
}

Instance read_instance(const std::string& path) {
    std::ifstream in(path);
    if (!in) fail(path, "không mở được file instance");
    std::string magic;
    int version = 0;
    in >> magic >> version;
    if (magic != "mapf-instance" || version != 1) fail(path, "header phải là 'mapf-instance 1'");

    std::string key, map_rel;
    int k = -1;
    in >> key >> map_rel;
    if (key != "map") fail(path, "thiếu dòng map");
    in >> key >> k;
    if (key != "agents" || k < 0) fail(path, "thiếu dòng agents");

    Instance inst;
    inst.map_path = is_absolute(map_rel) ? map_rel : parent_dir(path) + map_rel;
    inst.grid = read_movingai_map(inst.map_path);

    std::unordered_set<Vertex> starts, goals;
    for (int i = 0; i < k; ++i) {
        int sx, sy, gx, gy;
        if (!(in >> sx >> sy >> gx >> gy)) fail(path, "thiếu agent " + std::to_string(i));
        if (!inst.grid.free(sx, sy) || !inst.grid.free(gx, gy))
            fail(path, "agent " + std::to_string(i) + " có start/goal bị chặn hoặc ngoài bản đồ");
        Agent a{inst.grid.id(sx, sy), inst.grid.id(gx, gy)};
        if (!starts.insert(a.start).second) fail(path, "trùng start ở agent " + std::to_string(i));
        if (!goals.insert(a.goal).second) fail(path, "trùng goal ở agent " + std::to_string(i));
        inst.agents.push_back(a);
    }
    return inst;
}

Instance read_movingai_scen(const std::string& map_path, const std::string& scen_path, int k) {
    std::ifstream in(scen_path);
    if (!in) fail(scen_path, "không mở được file");
    if (k < 0) fail(scen_path, "số agent phải >= 0");
    std::string line;
    if (!std::getline(in, line) || line.rfind("version", 0) != 0) fail(scen_path, "thiếu dòng version");

    Instance inst;
    inst.map_path = map_path;
    inst.grid = read_movingai_map(map_path);
    std::unordered_set<Vertex> starts, goals;
    while (static_cast<int>(inst.agents.size()) < k && std::getline(in, line)) {
        if (line.find_first_not_of(" 	") == std::string::npos) continue;
        std::istringstream ls(line);
        std::string bucket, map_name;
        int w, h, sx, sy, gx, gy;
        if (!(ls >> bucket >> map_name >> w >> h >> sx >> sy >> gx >> gy))
            fail(scen_path, "dòng agent sai định dạng: " + line);
        if (w != inst.grid.width || h != inst.grid.height)
            fail(scen_path, "kích thước trong scenario khác bản đồ");
        const int i = static_cast<int>(inst.agents.size());
        if (!inst.grid.free(sx, sy) || !inst.grid.free(gx, gy))
            fail(scen_path, "agent " + std::to_string(i) + " có start/goal bị chặn hoặc ngoài bản đồ");
        Agent a{inst.grid.id(sx, sy), inst.grid.id(gx, gy)};
        if (!starts.insert(a.start).second) fail(scen_path, "trùng start ở agent " + std::to_string(i));
        if (!goals.insert(a.goal).second) fail(scen_path, "trùng goal ở agent " + std::to_string(i));
        inst.agents.push_back(a);
    }
    if (static_cast<int>(inst.agents.size()) < k)
        fail(scen_path, "scenario chỉ có " + std::to_string(inst.agents.size()) + " agent, cần " + std::to_string(k));
    return inst;
}

}  // namespace mapf
