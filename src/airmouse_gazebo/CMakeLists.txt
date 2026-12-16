cmake_minimum_required(VERSION 3.16)
project(airmouse_gazebo)

set(CMAKE_CXX_STANDARD 17)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

find_package(ament_cmake REQUIRED)
find_package(ignition-gazebo6 REQUIRED)
find_package(ignition-transport11 REQUIRED)
find_package(ignition-plugin1 REQUIRED COMPONENTS register)
find_package(mavlink REQUIRED)

foreach(plugin Px4LockstepBridge SceneDirector)
  add_library(${plugin} SHARED src/${plugin}.cc)
  target_include_directories(${plugin} SYSTEM PRIVATE
    ${mavlink_INCLUDE_DIRS} ${mavlink_INCLUDE_DIRS}/..)
  target_link_libraries(${plugin} PRIVATE
    ignition-gazebo6::ignition-gazebo6
    ignition-transport11::ignition-transport11
    ignition-plugin1::register)
  target_compile_options(${plugin} PRIVATE -Wall -Wextra)
  install(TARGETS ${plugin} LIBRARY DESTINATION lib/${PROJECT_NAME})
endforeach()

install(DIRECTORY models px4 config
  DESTINATION share/${PROJECT_NAME})
install(PROGRAMS scripts/generate_arena.py scripts/build_airframe.py scripts/start_px4.sh
  DESTINATION lib/${PROJECT_NAME})

ament_package()
