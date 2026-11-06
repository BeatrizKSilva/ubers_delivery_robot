"""Sobe o Nav2 com o mapa do condominio. Rode DEPOIS da simulacao:
   ros2 launch condominio_mundo navegacao.launch.py                     (localizacao perfeita, padrao)
   ros2 launch condominio_mundo navegacao.launch.py localizacao:=amcl   (AMCL, como num robo real)

Localizacao "perfeita": no Gazebo a odometria ja e a posicao exata do robo no mundo, e o mapa
foi feito no frame do mundo. Entao map->odom e a identidade (um transform fixo). Escolhemos isso
como padrao porque, nos testes, o AMCL as vezes parava de atualizar ("Transform data too old")
e o robo se perdia (cenario 3: 1 de 8 entregas). Num robo real usaria-se o AMCL."""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, GroupAction
from launch.conditions import LaunchConfigurationEquals
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node

def generate_launch_description():
    pkg = get_package_share_directory('condominio_mundo')
    nav = get_package_share_directory('nav2_bringup')
    mapa = os.path.join(pkg, 'maps', 'condominio.yaml')
    params = os.path.join(pkg, 'config', 'nav2_params.yaml')
    comum = {'use_sim_time': 'true', 'autostart': 'true', 'params_file': params,
             # processos separados: no modo 'composition' o carregamento as vezes travava (testado)
             'use_composition': 'False'}
    amcl = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(nav, 'launch', 'bringup_launch.py')),
        launch_arguments={**comum, 'map': mapa}.items(),
        condition=LaunchConfigurationEquals('localizacao', 'amcl'))
    perfeita = GroupAction(condition=LaunchConfigurationEquals('localizacao', 'perfeita'), actions=[
        Node(package='nav2_map_server', executable='map_server', name='map_server', output='screen',
             parameters=[params, {'yaml_filename': mapa, 'use_sim_time': True}]),
        Node(package='nav2_lifecycle_manager', executable='lifecycle_manager', name='lifecycle_manager_localization',
             output='screen', parameters=[{'use_sim_time': True, 'autostart': True, 'node_names': ['map_server']}]),
        Node(package='tf2_ros', executable='static_transform_publisher', name='map_para_odom',
             arguments=['--frame-id', 'map', '--child-frame-id', 'odom']),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(nav, 'launch', 'navigation_launch.py')),
            launch_arguments=comum.items())])
    return LaunchDescription([DeclareLaunchArgument('localizacao', default_value='perfeita'), amcl, perfeita])
