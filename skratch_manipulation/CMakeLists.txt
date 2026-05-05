cmake_minimum_required(VERSION 3.8)
project(skratch_manipulation)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)

# Install resource directories
install(
  DIRECTORY
    urdf
    launch
    config
    worlds
  DESTINATION share/${PROJECT_NAME}/
)

# Install Python executables so they are reachable via `ros2 run`
install(
  PROGRAMS
    scripts/joint_position_commander.py
    scripts/send_joint_target.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()
