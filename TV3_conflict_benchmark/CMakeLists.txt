cmake_minimum_required(VERSION 3.16)
project(mapf_tv3 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
  set(CMAKE_BUILD_TYPE Release)
endif()

if(MSVC)
  add_compile_options(/W4 /permissive- /utf-8)
else()
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# Thu vien cua TV3: conflict detector + chon conflict + MDD + doc instance.
# TV1 link thu vien nay vao executable chung (CBS) bang:
#   target_link_libraries(<cbs_exe> PRIVATE mapf_conflict)
add_library(mapf_conflict
  src/conflict.cpp
  src/conflict_table.cpp
  src/mdd.cpp
  src/instance_io.cpp)
target_include_directories(mapf_conflict PUBLIC include)

enable_testing()
add_executable(test_conflict tests/test_conflict.cpp)
target_link_libraries(test_conflict PRIVATE mapf_conflict)
add_test(NAME test_conflict COMMAND test_conflict ${CMAKE_CURRENT_SOURCE_DIR}/tests/data)

# Công cụ kiểm tra trên instance thật (không phải solver): thống kê nút gốc CBS.
add_executable(root_stats tests/root_stats.cpp)
target_link_libraries(root_stats PRIVATE mapf_conflict)

# CBS harness của TV3 (dùng cho ablation trước khi có CBS chính thức của TV1).
add_library(mapf_cbs_harness harness/cbs.cpp)
target_include_directories(mapf_cbs_harness PUBLIC harness)
target_link_libraries(mapf_cbs_harness PUBLIC mapf_conflict)
if(WIN32)
  target_link_libraries(mapf_cbs_harness PUBLIC psapi)
endif()
add_executable(cbs_tv3 harness/main.cpp)
target_link_libraries(cbs_tv3 PRIVATE mapf_cbs_harness)
add_executable(test_cbs_oracle tests/test_cbs_oracle.cpp)
target_link_libraries(test_cbs_oracle PRIVATE mapf_cbs_harness)
add_test(NAME test_cbs_oracle COMMAND test_cbs_oracle)
