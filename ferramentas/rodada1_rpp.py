#!/usr/bin/env python3
"""Rodada 1 do plano de melhoria: troca o controlador local do Nav2 (DWB) pelo Regulated Pure Pursuit.
Uso: python3 rodada1_rpp.py <nav2_params.yaml>
Por que: o DWB testa centenas de trajetorias e "pesa" criticos; com pouca margem perto de caixas e
cercas ele oscila e trava. O RPP so segue o caminho do planejador olhando um ponto a frente,
reduz a velocidade perto de obstaculos e curvas, e para se for bater (use_collision_detection)."""
import sys, yaml
p = sys.argv[1]
d = yaml.safe_load(open(p))
cs = d['controller_server']['ros__parameters']
cs['FollowPath'] = {
    'plugin': 'nav2_regulated_pure_pursuit_controller::RegulatedPurePursuitController',
    'desired_linear_vel': 0.5,              # mesma velocidade maxima de antes
    'lookahead_dist': 0.6,                  # olha 0,6 m a frente no caminho
    'min_lookahead_dist': 0.3,
    'max_lookahead_dist': 0.9,
    'lookahead_time': 1.5,
    'use_velocity_scaled_lookahead_dist': False,
    'rotate_to_heading_angular_vel': 1.0,
    'transform_tolerance': 0.2,
    'min_approach_linear_velocity': 0.05,
    'approach_velocity_scaling_dist': 0.6,  # freia nos ultimos 0,6 m
    'use_collision_detection': True,        # para se o caminho a frente bate em algo
    'max_allowed_time_to_collision_up_to_carrot': 1.0,
    'use_regulated_linear_velocity_scaling': True,       # mais devagar em curva fechada
    'use_cost_regulated_linear_velocity_scaling': True,  # mais devagar perto de obstaculo
    'regulated_linear_scaling_min_radius': 0.9,
    'regulated_linear_scaling_min_speed': 0.25,
    'cost_scaling_dist': 0.6,
    'cost_scaling_gain': 1.0,
    'inflation_cost_scaling_factor': 3.0,   # igual ao inflation_layer
    'use_rotate_to_heading': True,          # gira no lugar antes de sair (robo diferencial)
    'rotate_to_heading_min_angle': 0.785,
    'max_angular_accel': 2.0,
    'allow_reversing': False,
    'max_robot_pose_search_dist': 10.0,
}
yaml.safe_dump(d, open(p, 'w'), sort_keys=False, default_flow_style=False)
print("FollowPath agora:", cs['FollowPath']['plugin'])
