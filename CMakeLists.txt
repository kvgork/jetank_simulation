cmake_minimum_required(VERSION 3.8)
project(jetank_simulation)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# find dependencies
find_package(ament_cmake REQUIRED)
# uncomment the following section in order to fill in
# further dependencies manually.
# find_package(<dependency> REQUIRED)

# Install resource directories. Each is installed only if present so the
# package builds cleanly when optional dirs (config/models) are absent.
foreach(_dir worlds launch config models)
  if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/${_dir}")
    install(DIRECTORY ${_dir}/
      DESTINATION share/${PROJECT_NAME}/${_dir}
    )
  endif()
endforeach()

# Sim-only helper nodes (plain executable scripts, no ament_python package).
install(PROGRAMS
  scripts/gripper_mimic_relay
  DESTINATION lib/${PROJECT_NAME}
)

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  # the following line skips the linter which checks for copyrights
  # comment the line when a copyright and license is added to all source files
  set(ament_cmake_copyright_FOUND TRUE)
  # the following line skips cpplint (only works in a git repo)
  # comment the line when this package is in a git repo and when
  # a copyright and license is added to all source files
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()

  find_package(ament_cmake_pytest REQUIRED)
  ament_add_pytest_test(test_launch_import test/test_launch_import.py)
  ament_add_pytest_test(test_gripper_mimic_relay test/test_gripper_mimic_relay.py)
endif()

ament_package()
