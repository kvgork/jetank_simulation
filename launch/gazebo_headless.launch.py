"""Headless (server-only) Gazebo bringup — compatibility wrapper.

This entry point is kept for external callers (e.g. jetank_moveit_config's
moveit_sim.launch.py and existing docs/scripts); the actual bringup lives in
gazebo.launch.py, which handles both GUI and headless modes behind its
``gui`` launch argument. This file simply includes it with ``gui:=false``.

Equivalent direct invocation:

    ros2 launch jetank_simulation gazebo.launch.py gui:=false

All other arguments (``use_sim_time``, ``world``, ``start_arm_active``) pass
through unchanged — launch configurations set by the caller propagate into
the include.
"""

from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import PathJoinSubstitution, ThisLaunchFileDir


def generate_launch_description():
    return LaunchDescription([
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                PathJoinSubstitution([ThisLaunchFileDir(), 'gazebo.launch.py'])
            ),
            launch_arguments={'gui': 'false'}.items(),
        ),
    ])
