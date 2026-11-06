"""Sobe o condominio + robo da Uber na portaria.
   ros2 launch condominio_mundo simulacao.launch.py            (sem janela)
   ros2 launch condominio_mundo simulacao.launch.py gui:=true  (com Gazebo)
   mundo:=condominio_mapeamento.world  -> versao sem pedestres/cachorro (para o SLAM)
   Argumentos x, y, yaw: posicao inicial do robo (padrao = portaria)."""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution

def generate_launch_description():
    robo = os.path.join(get_package_share_directory('uber_robot_description'), 'launch', 'robo_vazio.launch.py')
    mundo = PathJoinSubstitution([get_package_share_directory('condominio_mundo'), 'worlds', LaunchConfiguration('mundo')])
    args = [DeclareLaunchArgument('gui', default_value='false'),
            DeclareLaunchArgument('mundo', default_value='condominio.world'),
            DeclareLaunchArgument('camera', default_value='true'),
            DeclareLaunchArgument('mesh', default_value='uber_robot_leve.dae'),
            DeclareLaunchArgument('x', default_value='0.0'),
            DeclareLaunchArgument('y', default_value='-6.0'),
            DeclareLaunchArgument('yaw', default_value='1.5708')]
    return LaunchDescription(args + [IncludeLaunchDescription(
        PythonLaunchDescriptionSource(robo),
        launch_arguments={'world': mundo, 'gui': LaunchConfiguration('gui'),
                          'x': LaunchConfiguration('x'), 'y': LaunchConfiguration('y'),
                          'yaw': LaunchConfiguration('yaw'), 'camera': LaunchConfiguration('camera'), 'mesh': LaunchConfiguration('mesh')}.items())])
