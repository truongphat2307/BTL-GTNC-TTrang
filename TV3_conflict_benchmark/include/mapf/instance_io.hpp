// instance_io.hpp - Đọc bản đồ MovingAI và file instance do tools/make_manifest.py sinh ra.
//
// File instance (.inst), một agent mỗi dòng, tọa độ theo quy ước MovingAI (x = cột, y = hàng):
//     mapf-instance 1
//     map ../maps/random-32-32-20.map      (đường dẫn tương đối so với file .inst)
//     agents 3
//     sx sy gx gy
//     ...
#pragma once
#include <string>

#include "mapf/types.hpp"

namespace mapf {

// Đọc file .map MovingAI (type octile / height / width / map). Ký tự đi được: . G S
Grid read_movingai_map(const std::string& path);

// Đọc file .inst. Ném std::runtime_error nếu sai định dạng, start/goal bị chặn,
// hoặc hai agent trùng start / trùng goal.
Instance read_instance(const std::string& path);

// Đọc trực tiếp bản đồ và k agent đầu của file .scen MovingAI, đúng giao diện chung của nhóm
// (mapf-cbs-core: --map --scen --agents). Cùng các kiểm tra như read_instance.
Instance read_movingai_scen(const std::string& map_path, const std::string& scen_path, int k);

}  // namespace mapf
