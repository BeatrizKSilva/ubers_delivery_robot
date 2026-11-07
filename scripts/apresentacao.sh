#!/usr/bin/env bash
# =====================================================================================
# apresentacao.sh - MODO APRESENTACAO: abre o Gazebo (janela) e o RViz e roda um cenario.
#   bash /mnt/c/Users/beatr/Downloads/ubers_delivery_robot/scripts/apresentacao.sh [cenarioN.yaml]
#   (padrao: cenario3.yaml, as 8 casas). Ctrl+C fecha tudo.
# Dica: na janela do Gazebo, use o botao direito no robo > "Follow" para a camera seguir o robo.
# No RViz aparecem: mapa, plano do Nav2, LiDAR e a imagem da camera com o YOLO (/deteccao/imagem).
# =====================================================================================
source /mnt/c/Users/beatr/Downloads/ubers_delivery_robot/scripts/ambiente.sh
CEN=${1:-cenario3.yaml}
LOGS=$PROJ/resultados/logs; mkdir -p $LOGS
encerrar(){ echo; echo "fechando tudo..."; kill $(jobs -p) 2>/dev/null; sleep 2
  pkill -9 -f "entregador.detector|lib/entregador|nav2_|map_server|lifecycle_manager|controller_server|planner_server|bt_navigator|behavior_server|smoother_server|velocity_smoother|waypoint_follower|static_transform|rviz2"; parar_sim; exit 0; }
trap encerrar INT TERM
pkill -9 -f "entregador.detector|lib/entregador|nav2_|rviz2" 2>/dev/null; parar_sim
echo "1/5 Gazebo com janela (pode levar ~30 s)"
subir_sim $LOGS/sim.log ros2 launch condominio_mundo simulacao.launch.py gui:=true || exit 1
echo "2/5 Nav2"
setsid ros2 launch condominio_mundo navegacao.launch.py > $LOGS/nav2.log 2>&1 &
esperar_nav2 $LOGS/nav2.log || { echo "Nav2 nao ativou: veja $LOGS/nav2.log"; encerrar; }
echo "3/5 RViz"
ros2 run rviz2 rviz2 -d /opt/ros/humble/share/nav2_bringup/rviz/nav2_default_view.rviz --ros-args -p use_sim_time:=true > $LOGS/rviz.log 2>&1 &
echo "4/5 detector YOLO + alerta por LiDAR"
~/condominio_ws/.venv_yolo/bin/python -m entregador.detector > $LOGS/detector.log 2>&1 &
ros2 run entregador alerta_lidar > $LOGS/alerta_lidar.log 2>&1 &
sleep 8
echo "5/5 entregas: $CEN"
ros2 run entregador entregas --pedidos $CEN 2>&1 | grep -vE "^\[INFO\]|^\[WARN\]"
echo "cenario terminado. Ctrl+C para fechar tudo."
wait
