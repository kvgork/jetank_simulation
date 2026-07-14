"""
Shared robot_description generation for jetank_simulation launch files.

The canonical JeTank model (jetank_description's
``jetank_ros2_control.urdf.xacro``) is processed identically by every sim
launch file; this helper is the single place that encodes the xacro path and
mappings. It lives in ``launch/`` (installed alongside the launch files) and
is imported by them via a ``sys.path`` insertion of the launch directory —
launch files are loaded by path, so ordinary package imports are unavailable.
"""

import os

from ament_index_python.packages import get_package_share_directory
import xacro


def load_robot_description(use_sim='true', use_ros2_control='true'):
    """
    Process the canonical JeTank xacro into a parameter dict.

    Returns ``{'robot_description': <urdf xml string>}`` suitable for
    robot_state_publisher's ``parameters`` list.
    """
    xacro_file = os.path.join(
        get_package_share_directory('jetank_description'),
        'urdf', 'jetank_ros2_control.urdf.xacro',
    )
    robot_description_config = xacro.process_file(
        xacro_file,
        mappings={'use_sim': use_sim, 'use_ros2_control': use_ros2_control},
    )
    return {'robot_description': robot_description_config.toxml()}
