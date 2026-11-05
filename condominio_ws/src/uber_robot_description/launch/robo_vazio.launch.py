"""Sobe o Gazebo (mundo vazio) e coloca o robo da Uber nele.
   ros2 launch uber_robot_description robo_vazio.launch.py gui:=false"""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, Command
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue

def generate_launch_description():
    pkg = get_package_share_directory('uber_robot_description')
    gz = get_package_share_directory('gazebo_ros')
    xacro_file = os.path.join(pkg, 'urdf', 'uber_robot.urdf.xacro')
    gui = LaunchConfiguration('gui')
    world = LaunchConfiguration('world')
    robot_desc = ParameterValue(Command(['xacro ', xacro_file]), value_type=str)
    return LaunchDescription([
        DeclareLaunchArgument('gui', default_value='false'),
        DeclareLaunchArgument('world', default_value=os.path.join(gz, 'worlds', 'empty.world')),
        DeclareLaunchArgument('x', default_value='0.0'),
        DeclareLaunchArgument('y', default_value='0.0'),
        DeclareLaunchArgument('yaw', default_value='0.0'),
        IncludeLaunchDescription(PythonLaunchDescriptionSource(os.path.join(gz, 'launch', 'gzserver.launch.py')),
                                 launch_arguments={'world': world, 'verbose': 'true'}.items()),
        IncludeLaunchDescription(PythonLaunchDescriptionSource(os.path.join(gz, 'launch', 'gzclient.launch.py')),
                                 condition=__import__('launch.conditions', fromlist=['IfCondition']).IfCondition(gui)),
        Node(package='robot_state_publisher', executable='robot_state_publisher',
             parameters=[{'robot_description': robot_desc, 'use_sim_time': True}]),
        # filtro: /scan_raw (bruto) -> /scan (sem o proprio robo)
        Node(package='uber_robot_description', executable='filtro_scan.py',
             parameters=[{'use_sim_time': True}]),
        Node(package='gazebo_ros', executable='spawn_entity.py', output='screen',
             arguments=['-topic', 'robot_description', '-entity', 'uber_robot',
                        '-x', LaunchConfiguration('x'), '-y', LaunchConfiguration('y'),
                        '-z', '0.02', '-Y', LaunchConfiguration('yaw')]),
    ])
