cmake_minimum_required(VERSION 3.16)
project(px4_ignition_bridge CXX)

set(CMAKE_CXX_STANDARD 17)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

find_package(ament_cmake REQUIRED)
find_package(mavlink REQUIRED)
find_package(ignition-transport11 REQUIRED)
find_package(ignition-msgs8 REQUIRED)

add_executable(px4_ignition_bridge src/px4_ignition_bridge.cpp)
# MAVLink's generated headers are C and trip packed-member warnings in C++.
target_include_directories(px4_ignition_bridge SYSTEM PRIVATE ${mavlink_INCLUDE_DIRS})
target_compile_options(px4_ignition_bridge PRIVATE -Wall -Wextra -Wno-address-of-packed-member)
target_link_libraries(px4_ignition_bridge
  ignition-transport11::core ignition-msgs8::core)

install(TARGETS px4_ignition_bridge DESTINATION lib/${PROJECT_NAME})
ament_package()
