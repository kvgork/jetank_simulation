import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    RegisterEventHandler,
    SetEnvironmentVariable,
)
from launch.conditions import IfCondition, UnlessCondition
from launch.event_handlers import OnProcessExit
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
import xacro


def generate_launch_description():
    # Get package directories
    pkg_jetank_simulation = get_package_share_directory('jetank_simulation')
    pkg_jetank_description = get_package_share_directory('jetank_description')
    pkg_ros_gz_sim = get_package_share_directory('ros_gz_sim')

    # Paths
    world_file = os.path.join(pkg_jetank_simulation, 'worlds', 'empty_fortress.sdf')
    xacro_file = os.path.join(pkg_jetank_description, 'urdf', 'jetank_ros2_control.urdf.xacro')

    # Process xacro to URDF with simulation flag
    robot_description_config = xacro.process_file(
        xacro_file,
        mappings={'use_sim': 'true', 'use_ros2_control': 'true'}
    )
    robot_description = {'robot_description': robot_description_config.toxml()}

    # Launch configuration variables
    use_sim_time = LaunchConfiguration('use_sim_time')
    world = LaunchConfiguration('world')
    start_arm_active = LaunchConfiguration('start_arm_active')
    gui = LaunchConfiguration('gui')

    # Declare launch arguments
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

    declare_gui_cmd = DeclareLaunchArgument(
        'gui',
        default_value='true',
        description='Run the Gazebo GUI client. false => server-only (-s), '
                    'lighter load; use for headless/web-driven runs.'
    )

    # Set Gazebo plugin path to include ROS2 libraries
    # ros2_control's Ignition system plugin (libign_ros2_control-system.so) ships
    # in the conda/RoboStack env, not /opt/ros. Point the plugin search path at
    # $CONDA_PREFIX/lib and preserve anything already set.
    _gz_plugin_dir = os.path.join(os.environ.get('CONDA_PREFIX', '/opt/ros/humble'), 'lib')
    _gz_plugin_existing = os.environ.get('IGN_GAZEBO_SYSTEM_PLUGIN_PATH', '')
    set_gazebo_plugin_path = SetEnvironmentVariable(
        name='IGN_GAZEBO_SYSTEM_PLUGIN_PATH',
        value=os.pathsep.join([p for p in [_gz_plugin_dir, _gz_plugin_existing] if p])
    )

    # Gazebo Fortress (gz sim). Two mutually-exclusive includes select GUI vs
    # server-only by gz_args: '-s' = server only (no rendering client), much
    # lighter and avoids GUI-window clutter for headless/web-driven runs.
    # NOTE: --headless-rendering is NOT used because the conda-forge Ogre2
    # build does not include EGL support and segfaults when that path is taken.
    # A real X display (Xvfb/VNC in CI) is required for the Sensors system
    # plugin to initialise the rendering engine via GLX even with gui:=false;
    # camera/lidar sensors still work — only the Ogre window is hidden.
    gz_sim_gui = IncludeLaunchDescription(
        PathJoinSubstitution([pkg_ros_gz_sim, 'launch', 'gz_sim.launch.py']),
        launch_arguments={
            'gz_args': [world, ' -r -v 4'],  # -r: run, -v: verbose level 4
            'on_exit_shutdown': 'true'
        }.items(),
        condition=IfCondition(gui)
    )
    gz_sim_headless = IncludeLaunchDescription(
        PathJoinSubstitution([pkg_ros_gz_sim, 'launch', 'gz_sim.launch.py']),
        launch_arguments={
            'gz_args': [world, ' -s -r -v 4'],  # -s: server only (no GUI client)
            'on_exit_shutdown': 'true'
        }.items(),
        condition=UnlessCondition(gui)
    )

    # Robot state publisher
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

    # Spawn robot in Gazebo (using ros_gz spawn)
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

    # ros_gz bridge for camera topics
    bridge_camera = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            '/stereo_camera/left/image_raw@sensor_msgs/msg/Image[ignition.msgs.Image',
            '/stereo_camera/left/camera_info@sensor_msgs/msg/CameraInfo[ignition.msgs.CameraInfo',
            '/stereo_camera/right/image_raw@sensor_msgs/msg/Image[ignition.msgs.Image',
            '/stereo_camera/right/camera_info@sensor_msgs/msg/CameraInfo[ignition.msgs.CameraInfo',
            '/clock@rosgraph_msgs/msg/Clock[ignition.msgs.Clock'
        ],
        output='screen'
    )

    # ros_gz bridge for lidar + IMU
    bridge_sensors = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            '/scan@sensor_msgs/msg/LaserScan[ignition.msgs.LaserScan',
            '/imu@sensor_msgs/msg/Imu[ignition.msgs.IMU'
        ],
        output='screen'
    )

    # Controller spawners. --controller-manager-timeout 60: gz_ros2_control's
    # controller_manager can take well over the 10s default to initialise under
    # full-stack load (move_group + perception + nav2 piling on); a short timeout
    # makes the spawners give up and the controllers never load (no odom -> AMCL
    # can't localise -> nav rejects every goal).
    _cm_timeout = ['--controller-manager-timeout', '60']

    # Joint state broadcaster
    joint_state_broadcaster_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['joint_state_broadcaster', '--controller-manager', '/controller_manager',
                   *_cm_timeout],
        output='screen'
    )

    # Diff drive controller
    diff_drive_controller_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['diff_drive_controller', '--controller-manager', '/controller_manager',
                   *_cm_timeout],
        output='screen'
    )

    # Arm controller. Defaults to inactive (activate later, or pass
    # start_arm_active:=true). Two mutually-exclusive nodes select the mode.
    arm_controller_spawner_inactive = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['arm_controller', '--controller-manager', '/controller_manager', '--inactive',
                   *_cm_timeout],
        output='screen',
        condition=UnlessCondition(start_arm_active)
    )
    arm_controller_spawner_active = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['arm_controller', '--controller-manager', '/controller_manager',
                   *_cm_timeout],
        output='screen',
        condition=IfCondition(start_arm_active)
    )

    # Gripper controller (parallel-gripper position controller)
    gripper_controller_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['gripper_controller', '--controller-manager', '/controller_manager',
                   *_cm_timeout],
        output='screen'
    )

    # Gripper right mimic controller (ForwardCommandController) + relay node.
    # Gazebo Fortress does not enforce the URDF <mimic> in physics, so the right
    # finger is driven explicitly: the relay mirrors gripper_left_joint state to
    # this controller's command topic.
    gripper_right_mimic_controller_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['gripper_right_mimic_controller', '--controller-manager',
                   '/controller_manager', *_cm_timeout],
        output='screen'
    )
    gripper_mimic_relay = Node(
        package='jetank_simulation',
        executable='gripper_mimic_relay',
        name='gripper_mimic_relay',
        output='screen',
        parameters=[{'use_sim_time': use_sim_time}],
    )

    # Create launch description
    ld = LaunchDescription()

    # Declare arguments
    ld.add_action(declare_use_sim_time_cmd)
    ld.add_action(declare_world_cmd)
    ld.add_action(declare_start_arm_active_cmd)
    ld.add_action(declare_gui_cmd)

    # Set environment
    ld.add_action(set_gazebo_plugin_path)

    # Add nodes
    ld.add_action(gz_sim_gui)
    ld.add_action(gz_sim_headless)
    ld.add_action(robot_state_publisher)
    ld.add_action(spawn_robot)
    ld.add_action(bridge_camera)
    ld.add_action(bridge_sensors)
    # Sequence the controller spawners AFTER the robot is created in Gazebo —
    # that is when gz_ros2_control brings up /controller_manager. Each spawner
    # also waits up to 60s for the manager (--controller-manager-timeout).
    # joint_state_broadcaster goes first; the rest start once it is active.
    # This removes the startup race where spawners fired before the controller
    # manager existed (-> "Failed to configure controller").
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
                arm_controller_spawner_inactive,
                arm_controller_spawner_active,
                gripper_controller_spawner,
                gripper_right_mimic_controller_spawner,
                gripper_mimic_relay,
            ],
        )
    ))

    return ld
