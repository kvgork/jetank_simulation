"""
Headless (server-only) Gazebo bringup — compatibility wrapper.

This entry point is kept for external callers (e.g. jetank_moveit_config's
moveit_sim.launch.py and existing docs/scripts); the actual bringup lives in
gazebo.launch.py, which handles both GUI and headless modes behind its
``gui`` launch argument. This file simply includes it with ``gui:=false``.

Equivalent direct invocation:

    ros2 launch jetank_simulation gazebo.launch.py gui:=false

The shared arguments (``use_sim_time``, ``world``, ``start_arm_active``) are
re-declared here with the same defaults as gazebo.launch.py and passed through
the include explicitly, so ``--show-args`` lists them on this entry point too.
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import (
    LaunchConfiguration,
    PathJoinSubstitution,
    ThisLaunchFileDir,
)


def generate_launch_description():
    # Same default world as gazebo.launch.py.
    world_file = os.path.join(
        get_package_share_directory('jetank_simulation'),
        'worlds', 'empty_fortress.sdf',
    )

    # Re-declare the pass-through arguments (defaults mirror gazebo.launch.py)
    # so `ros2 launch ... gazebo_headless.launch.py --show-args` works.
    declare_use_sim_time_cmd = DeclareLaunchArgument(
        'use_sim_time',
        default_value='true',
        description='Use simulation (Gazebo) clock if true'
    )
    declare_world_cmd = DeclareLaunchArgument(
        'world',
        default_value=world_file,
        description='Full path to world file to load'
    )
    declare_start_arm_active_cmd = DeclareLaunchArgument(
        'start_arm_active',
        default_value='false',
        description='Start arm_controller active instead of inactive'
    )

    return LaunchDescription([
        declare_use_sim_time_cmd,
        declare_world_cmd,
        declare_start_arm_active_cmd,
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                PathJoinSubstitution([ThisLaunchFileDir(), 'gazebo.launch.py'])
            ),
            launch_arguments={
                # Headless wrapper: always server-only.
                'gui': 'false',
                'use_sim_time': LaunchConfiguration('use_sim_time'),
                'world': LaunchConfiguration('world'),
                'start_arm_active': LaunchConfiguration('start_arm_active'),
            }.items(),
        ),
    ])
