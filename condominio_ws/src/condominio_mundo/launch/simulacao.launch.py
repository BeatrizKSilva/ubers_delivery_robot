"""Sobe o condominio + robo da Uber na portaria.
   ros2 launch condominio_mundo simulacao.launch.py            (sem janela)
   ros2 launch condominio_mundo simulacao.launch.py gui:=true  (com Gazebo)
   Argumentos x, y, yaw: posicao inicial do robo (padrao = portaria)."""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration

def generate_launch_description():
    mundo = os.path.join(get_package_share_directory('condominio_mundo'), 'worlds', 'condominio.world')
    robo = os.path.join(get_package_share_directory('uber_robot_description'), 'launch', 'robo_vazio.launch.py')
    args = [DeclareLaunchArgument('gui', default_value='false'),
            DeclareLaunchArgument('x', default_value='0.0'),
            DeclareLaunchArgument('y', default_value='-6.0'),
            DeclareLaunchArgument('yaw', default_value='1.5708')]
    return LaunchDescription(args + [IncludeLaunchDescription(
        PythonLaunchDescriptionSource(robo),
        launch_arguments={'world': mundo, 'gui': LaunchConfiguration('gui'),
                          'x': LaunchConfiguration('x'), 'y': LaunchConfiguration('y'),
                          'yaw': LaunchConfiguration('yaw')}.items())])
