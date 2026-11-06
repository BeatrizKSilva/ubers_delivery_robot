#!/usr/bin/env bash
# rodar_cenario.sh <cenarioN.yaml> [camera:=true|false]
# Sobe mundo + Nav2 sem janelas, roda o cenario de entregas e desliga tudo no final.
source /mnt/c/Users/beatr/Downloads/ubers_delivery_robot/scripts/ambiente.sh
CEN=${1:-pedidos.yaml}; CAM=${2:-camera:=false}; LOC=${LOC:-perfeita}   # LOC=amcl para usar o AMCL
mkdir -p $PROJ/resultados/logs
subir_sim $PROJ/resultados/logs/sim.log ros2 launch condominio_mundo simulacao.launch.py $CAM || exit 1
for t in 1 2 3; do
  setsid ros2 launch condominio_mundo navegacao.launch.py localizacao:=$LOC > $PROJ/resultados/logs/nav2.log 2>&1 &
  NV=$!
  if esperar_nav2 $PROJ/resultados/logs/nav2.log; then echo "Nav2 ativo (tentativa $t)"; break; fi
  echo "Nav2 nao ativou em 90 s (tentativa $t), reiniciando o Nav2"; kill -INT -$NV; sleep 3
  pkill -9 -f "nav2_|amcl|map_server|lifecycle_manager|controller_server|planner_server|bt_navigator|behavior_server|smoother_server|velocity_smoother|waypoint_follower"
  [ $t = 3 ] && { parar_sim; exit 1; }
done
timeout 3000 ros2 run entregador entregas --pedidos $CEN --localizacao $LOC 2>&1 | grep -vE "^\[INFO\]|^\[WARN\].*(bt_navigator|amcl)"
RC=${PIPESTATUS[0]}
kill -INT -$NV 2>/dev/null; sleep 3
pkill -9 -f "nav2_|bringup_launch|navegacao.launch|static_transform_publisher|amcl|map_server|lifecycle_manager|controller_server|planner_server|bt_navigator|behavior_server|smoother_server|velocity_smoother|waypoint_follower"
parar_sim
exit $RC
