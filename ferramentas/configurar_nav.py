"""configurar_nav.py - cria slam_params.yaml e nav2_params.yaml a partir dos arquivos PADRAO
instalados com o ROS (assim nao inventamos parametros), mudando so o necessario:
  - frame da base = base_footprint, LiDAR ate 12 m
  - footprint (contorno) do robo da Uber: 0,84 x 0,62 m (0,79 x 0,57 + 2,5 cm de folga)
  - raio de inflacao (distancia de seguranca das paredes) e velocidade maxima 0,5 m/s
  - pose inicial da AMCL = portaria (0, -6, 90 graus)"""
import sys, yaml
SAIDA = sys.argv[1]
FOOT = "[[0.42, 0.31], [0.42, -0.31], [-0.42, -0.31], [-0.42, 0.31]]"

s = yaml.safe_load(open("/opt/ros/humble/share/slam_toolbox/config/mapper_params_online_async.yaml"))
p = s["slam_toolbox"]["ros__parameters"]
p.update(base_frame="base_footprint", odom_frame="odom", map_frame="map", scan_topic="/scan",
         max_laser_range=12.0, resolution=0.05, use_sim_time=True, mode="mapping", minimum_travel_distance=0.3)
yaml.safe_dump(s, open(f"{SAIDA}/slam_params.yaml", "w"), sort_keys=False)

n = yaml.safe_load(open("/opt/ros/humble/share/nav2_bringup/params/nav2_params.yaml"))
def par(no): return n[no]["ros__parameters"]
a = par("amcl")
a.update(base_frame_id="base_footprint", laser_max_range=12.0, max_beams=90, set_initial_pose=True,
         initial_pose={"x": 0.0, "y": -6.0, "z": 0.0, "yaw": 1.5708}, scan_topic="scan")
c = par("controller_server")
c["general_goal_checker"]["xy_goal_tolerance"] = 0.25
c["general_goal_checker"]["yaw_goal_tolerance"] = 0.6   # nao exige o giro final exato (travava em lugar apertado)
# o freio pode segurar o robo ate 30 s (pessoa a frente): o Nav2 nao pode desistir antes disso
c["progress_checker"]["movement_time_allowance"] = 45.0
f = c["FollowPath"]
f.update(max_vel_x=0.5, max_speed_xy=0.5, min_vel_x=0.0, max_vel_theta=1.0, acc_lim_x=1.0,
         decel_lim_x=-1.0, acc_lim_theta=2.0, decel_lim_theta=-2.0, vx_samples=20, vtheta_samples=20)
for cm, infl in [("local_costmap", 0.50), ("global_costmap", 0.60)]:   # (antes 0,7/0,9: sobrava pouca folga com o corpo real)
    q = n[cm][cm]["ros__parameters"]
    q.pop("robot_radius", None)
    q.update(footprint=FOOT, robot_base_frame="base_footprint")
    q["inflation_layer"].update(inflation_radius=infl, cost_scaling_factor=3.0)
    for camada in ("obstacle_layer", "voxel_layer"):
        if camada in q:
            sc = q[camada]["scan"]
            sc.update(topic="/scan", obstacle_max_range=6.0, raytrace_max_range=8.0)
q = n["local_costmap"]["local_costmap"]["ros__parameters"]; q.update(width=6, height=6)
v = par("velocity_smoother")
v.update(max_velocity=[0.5, 0.0, 1.0], min_velocity=[-0.3, 0.0, -1.0],
         max_accel=[1.0, 0.0, 2.0], max_decel=[-1.0, 0.0, -2.0])
par("behavior_server")["robot_base_frame"] = "base_footprint"
# o miolo da praca ficou "desconhecido" no mapa: nao planejar por la (o robo fica nas ruas/calcadas)
par("planner_server")["GridBased"]["allow_unknown"] = False
par("bt_navigator")["robot_base_frame"] = "base_footprint"
yaml.safe_dump(n, open(f"{SAIDA}/nav2_params.yaml", "w"), sort_keys=False)
print("slam_params.yaml e nav2_params.yaml gerados")
