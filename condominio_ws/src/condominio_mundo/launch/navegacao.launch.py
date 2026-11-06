"""Sobe o Nav2 (AMCL + planejador + controlador) com o mapa do condominio.
   Rode DEPOIS da simulacao:  ros2 launch condominio_mundo navegacao.launch.py"""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource

def generate_launch_description():
    pkg = get_package_share_directory('condominio_mundo')
    nav = get_package_share_directory('nav2_bringup')
    return LaunchDescription([IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(nav, 'launch', 'bringup_launch.py')),
        launch_arguments={'map': os.path.join(pkg, 'maps', 'condominio.yaml'),
                          'params_file': os.path.join(pkg, 'config', 'nav2_params.yaml'),
                          'use_sim_time': 'true', 'autostart': 'true',
                          # processos separados: no modo 'composition' o carregamento as vezes travava (testado)
                          'use_composition': 'False'}.items())])
