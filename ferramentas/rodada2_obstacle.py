#!/usr/bin/env python3
"""Rodada 2: no mapa de custo LOCAL, troca a camada 3D (VoxelLayer) pela 2D (ObstacleLayer).
Diagnostico (vigia, 26/11): nos 2 cenarios 4 o mapa local CONGELOU (parou de acompanhar o robo,
ficou 3,4 m para tras) sem nenhuma mensagem de erro; com o robo na borda do mapa o controlador
dizia "Resulting plan has 0 poses" e as manobras "Pose Goes Off Grid". A camada voxel e a parte
mais pesada/complexa do mapa local e nao serve para nada aqui (o LiDAR e 2D).
Uso: python3 rodada2_obstacle.py <nav2_params.yaml>"""
import sys, yaml
p = sys.argv[1]
d = yaml.safe_load(open(p))
lc = d['local_costmap']['local_costmap']['ros__parameters']
scan = lc['voxel_layer']['scan']
lc.pop('voxel_layer')
lc['plugins'] = ['obstacle_layer', 'inflation_layer']
lc['obstacle_layer'] = {'plugin': 'nav2_costmap_2d::ObstacleLayer', 'enabled': True,
                        'observation_sources': 'scan', 'scan': scan}
yaml.safe_dump(d, open(p, 'w'), sort_keys=False, default_flow_style=False)
print('mapa local:', lc['plugins'])
