from launch import LaunchDescription
from launch.actions import RegisterEventHandler, DeclareLaunchArgument
from launch.event_handlers import OnProcessExit
from launch.substitutions import Command, FindExecutable, PathJoinSubstitution, LaunchConfiguration, PythonExpression
from launch.conditions import IfCondition
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare

def generate_launch_description():
    ARGUMENTS = [
        DeclareLaunchArgument('name',      default_value='dsr01',  description='Robot name/namespace'),
        DeclareLaunchArgument('model',     default_value='m0609',  description='Robot model (m0609, a0509, etc.)'),
        DeclareLaunchArgument('color',     default_value='white',  description='Robot color'),
        DeclareLaunchArgument('gripper',   default_value='none',   description='Gripper type'),
        DeclareLaunchArgument('mobile',    default_value='none',   description='Mobile base type'),
        DeclareLaunchArgument('remap_tf',  default_value='false',  description='Remap TF for multi-robot setups'),
        DeclareLaunchArgument('rviz',      default_value='true',   description='Launch RViz'),
        DeclareLaunchArgument('gz',        default_value='false',  description='Use Gazebo simulation'),

        # ✅ 추가: 로드셀 브리지 관련
        DeclareLaunchArgument('loadcell',       default_value='true',        description='Run loadcell bridge'),
        DeclareLaunchArgument('loadcell_port',  default_value='/dev/ttyACM0', description='Serial port for loadcell'),
        DeclareLaunchArgument('loadcell_baud',  default_value='9600',         description='Serial baudrate'),
        # ✅ 추가: move_cobot 자동 실행 여부
        DeclareLaunchArgument('run_cobot',       default_value='true',        description='Run ramen cobot node'),
    ]

    robot_description_content = Command([
        PathJoinSubstitution([FindExecutable(name="xacro")]), " ",
        PathJoinSubstitution([FindPackageShare("dsr_description2"), "xacro",
                             PythonExpression(["'", LaunchConfiguration('model'), ".urdf.xacro'"])]), " ",
        "name:=", LaunchConfiguration('name'), " ",
        "model:=", LaunchConfiguration('model'), " ",
        "color:=", LaunchConfiguration('color'), " ",
        "gripper:=", LaunchConfiguration('gripper'), " ",
        "mobile:=", LaunchConfiguration('mobile'), " ",
    ])
    robot_description = {"robot_description": robot_description_content}

    robot_state_pub_node = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        namespace=LaunchConfiguration('name'),
        output="both",
        parameters=[robot_description],
    )

    run_emulator_node = Node(
        package="dsr_launcher2",
        executable="run_emulator",
        namespace=LaunchConfiguration('name'),
        arguments=[LaunchConfiguration('model'), LaunchConfiguration('name')],
        output="screen",
    )

    rviz_config_file = PathJoinSubstitution([FindPackageShare("dsr_description2"), "rviz", "default.rviz"])
    rviz_node = Node(
        package="rviz2",
        executable="rviz2",
        name="rviz2",
        output="screen",
        arguments=["-d", rviz_config_file],
        condition=IfCondition(LaunchConfiguration('rviz')),
    )

    joint_state_broadcaster_spawner = Node(
        package="controller_manager",
        namespace=LaunchConfiguration('name'),
        executable="spawner",
        arguments=["joint_state_broadcaster", "-c", "controller_manager"],
    )

    robot_controller_spawner = Node(
        package="controller_manager",
        namespace=LaunchConfiguration('name'),
        executable="spawner",
        arguments=["dsr_controller2", "-c", "controller_manager"],
    )

    delay_robot_controller = RegisterEventHandler(
        event_handler=OnProcessExit(
            target_action=joint_state_broadcaster_spawner,
            on_exit=[robot_controller_spawner],
        )
    )

    delay_rviz = RegisterEventHandler(
        event_handler=OnProcessExit(
            target_action=robot_controller_spawner,
            on_exit=[rviz_node],
        )
    )

    # ✅ 추가: 로드셀 브리지 노드 (시리얼 → /loadcell_weight)
    loadcell_bridge_node = Node(
        package="ramen_chef",
        executable="loadcell_bridge",     # setup.py의 console_scripts 이름
        namespace=LaunchConfiguration('name'),
        output="screen",
        parameters=[{
            "port": LaunchConfiguration('loadcell_port'),
            "baud": LaunchConfiguration('loadcell_baud'),
        }],
        condition=IfCondition(LaunchConfiguration('loadcell')),
    )

    # ✅ 추가: move_cobot 노드 (라면 조리 메인)
    move_cobot_node = Node(
        package="ramen_chef",
        executable="move_cobot",          # setup.py의 console_scripts 이름
        namespace=LaunchConfiguration('name'),
        output="screen",
        condition=IfCondition(LaunchConfiguration('run_cobot')),
    )

    # ✅ 컨트롤러 준비된 뒤에 move_cobot 띄우기 (안전)
    delay_move_cobot = RegisterEventHandler(
        event_handler=OnProcessExit(
            target_action=robot_controller_spawner,
            on_exit=[move_cobot_node],
        )
    )

    nodes = [
        robot_state_pub_node,
        run_emulator_node,
        joint_state_broadcaster_spawner,
        delay_robot_controller,
        delay_rviz,

        # ✅ 추가된 노드
        loadcell_bridge_node,
        delay_move_cobot,
    ]

    return LaunchDescription(ARGUMENTS + nodes)
