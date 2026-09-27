"""
Jetson-side robot nodes launch file for remote simulation.

This launch file runs robot nodes on Jetson while Gazebo runs on laptop.

Usage on JETSON:
    export ROS_DOMAIN_ID=42  # Match with laptop
    export RMW_IMPLEMENTATION=rmw_fastrtps_cpp  # Recommended for network
    ros2 launch jetank_simulation robot_remote.launch.py

On LAPTOP (run first):
    export ROS_DOMAIN_ID=42  # Match with Jetson
    ros2 launch jetank_simulation gazebo_remote.launch.py
"""

import os
import sys

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, RegisterEventHandler
from launch.event_handlers import OnProcessExit
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

# Shared helper next to this file (launch files are loaded by path).
_LAUNCH_DIR = os.path.dirname(os.path.abspath(__file__))
if _LAUNCH_DIR not in sys.path:
    sys.path.insert(0, _LAUNCH_DIR)
from jetank_sim_description import load_robot_description  # noqa: E402


def generate_launch_description():
    # Process xacro to URDF with simulation flag (shared helper)
    robot_description = load_robot_description(use_sim='true', use_ros2_control='true')

    # Launch configuration variables
    use_sim_time = LaunchConfiguration('use_sim_time')

    # Declare launch arguments
    declare_use_sim_time_cmd = DeclareLaunchArgument(
        'use_sim_time',
        default_value='true',
        description='Use simulation clock from Gazebo (on laptop)'
    )

    # Robot state publisher
    # Publishes robot's TF tree based on joint states
    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        output='screen',
        parameters=[
            robot_description,
            {'use_sim_time': use_sim_time}
        ]
    )

    # Spawn robot in Gazebo (remote)
    # This sends the robot description to Gazebo running on laptop
    spawn_robot = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=[
            '-name', 'jetank',
            '-topic', 'robot_description',
            '-x', '0.0',
            '-y', '0.0',
            '-z', '0.1'
        ],
        output='screen'
    )

    # Controller spawners. --controller-manager-timeout 60: same rationale as
    # gazebo.launch.py - gz_ros2_control's controller_manager can take well
    # over the 10s default to initialise, and the spawners are chained on
    # spawn_robot's exit (below) to fix the "spawners fire before
    # /controller_manager exists" startup race on the Jetson side.
    _cm_timeout = ['--controller-manager-timeout', '60']

    # Joint state broadcaster
    joint_state_broadcaster_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['joint_state_broadcaster', '--controller-manager', '/controller_manager',
                   *_cm_timeout],
        output='screen',
        parameters=[{'use_sim_time': use_sim_time}]
    )

    # Diff drive controller
    diff_drive_controller_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['diff_drive_controller', '--controller-manager', '/controller_manager',
                   *_cm_timeout],
        output='screen',
        parameters=[{'use_sim_time': use_sim_time}]
    )

    # Arm controller (optional - starts inactive)
    arm_controller_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['arm_controller', '--controller-manager', '/controller_manager', '--inactive',
                   *_cm_timeout],
        output='screen',
        parameters=[{'use_sim_time': use_sim_time}]
    )

    # Create launch description
    ld = LaunchDescription()

    # Declare arguments
    ld.add_action(declare_use_sim_time_cmd)

    # Add nodes (NO Gazebo - it runs on laptop!)
    ld.add_action(robot_state_publisher)
    ld.add_action(spawn_robot)

    # Sequence the controller spawners AFTER the robot is created in Gazebo
    # (on the laptop) - same race fix as gazebo.launch.py: firing the
    # spawners immediately at launch time means they retry against a
    # not-yet-existing /controller_manager and give up, leaving the robot
    # without controllers.
    ld.add_action(RegisterEventHandler(
        OnProcessExit(
            target_action=spawn_robot,
            on_exit=[joint_state_broadcaster_spawner],
        )
    ))
    ld.add_action(RegisterEventHandler(
        OnProcessExit(
            target_action=joint_state_broadcaster_spawner,
            on_exit=[
                diff_drive_controller_spawner,
                arm_controller_spawner,
            ],
        )
    ))

    return ld
