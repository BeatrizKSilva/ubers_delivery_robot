#!/usr/bin/env bash
# rodar_cenario.sh <cenarioN.yaml> [camera:=true|false]
# camera:=true (padrao) liga tambem o detector YOLO; o alerta por LiDAR roda sempre.
# Sobe mundo + Nav2 sem janelas, roda o cenario de entregas e desliga tudo no final.
source /mnt/c/Users/beatr/Downloads/ubers_delivery_robot/scripts/ambiente.sh
CEN=${1:-pedidos.yaml}; CAM=${2:-camera:=true}; LOC=${LOC:-perfeita}   # LOC=amcl para usar o AMCL
mkdir -p $PROJ/resultados/logs
# limpa restos de uma execucao anterior (ex.: job cancelado)
pkill -9 -f "entregador.detector|alerta_lidar|lib/entregador/gravador|lib/entregador/vigia|lib/entregador/entregas|nav2_|map_server|lifecycle_manager|controller_server|planner_server|bt_navigator|behavior_server|smoother_server|velocity_smoother|waypoint_follower|static_transform" 2>/dev/null
subir_sim $PROJ/resultados/logs/sim.log ros2 launch condominio_mundo simulacao.launch.py $CAM || exit 1
for t in 1 2 3; do
  setsid ros2 launch condominio_mundo navegacao.launch.py localizacao:=$LOC > $PROJ/resultados/logs/nav2.log 2>&1 &
  NV=$!
  if esperar_nav2 $PROJ/resultados/logs/nav2.log; then echo "Nav2 ativo (tentativa $t)"; break; fi
  echo "Nav2 nao ativou em 90 s (tentativa $t), reiniciando o Nav2"; kill -INT -$NV; sleep 3
  pkill -9 -f "entregador.detector|alerta_lidar|lib/entregador/gravador|lib/entregador/vigia|nav2_|amcl|map_server|lifecycle_manager|controller_server|planner_server|bt_navigator|behavior_server|smoother_server|velocity_smoother|waypoint_follower"
  [ $t = 3 ] && { parar_sim; exit 1; }
done
# monitor de recursos (a cada 10 s): fator de tempo real do Gazebo, carga da CPU, RAM e GPU
( while true; do echo "$(date +%T) RTF=$(gz stats -p -d 1 2>/dev/null | tail -1 | cut -d, -f1) carga=$(cut -d' ' -f1 /proc/loadavg) RAM=$(free -m | awk '/Mem/{print $3}')MB GPU=$(nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader 2>/dev/null)"; sleep 10; done ) > $PROJ/resultados/logs/recursos.log 2>&1 &
MON=$!
# detectores: YOLO (camera, na venv do YOLO) e "plano B" pelo LiDAR
if [ "$CAM" = "camera:=true" ]; then
  setsid ~/condominio_ws/.venv_yolo/bin/python -m entregador.detector > $PROJ/resultados/logs/detector.log 2>&1 &
fi
setsid ros2 run entregador alerta_lidar > $PROJ/resultados/logs/alerta_lidar.log 2>&1 &
# vigia: registra travamentos e grava resultados/diag/vigia_<data>.csv (diagnostico)
setsid ros2 run entregador vigia > $PROJ/resultados/logs/vigia.log 2>&1 &
# GRAVAR=<pasta>: grava imagens da camera e a trajetoria para o video (usado pelo run_teste.sh)
[ -n "$GRAVAR" ] && setsid ros2 run entregador gravador --ros-args -p pasta:=$GRAVAR > $PROJ/resultados/logs/gravador.log 2>&1 &
sleep 8
timeout 3000 ros2 run entregador entregas --pedidos $CEN --localizacao $LOC 2>&1 | grep -vE "^\[INFO\]|^\[WARN\].*(bt_navigator|amcl)"
RC=${PIPESTATUS[0]}
kill -INT -$NV 2>/dev/null; kill $MON 2>/dev/null; sleep 3
pkill -9 -f "entregador.detector|alerta_lidar|lib/entregador/gravador|lib/entregador/vigia|nav2_|bringup_launch|navegacao.launch|static_transform_publisher|amcl|map_server|lifecycle_manager|controller_server|planner_server|bt_navigator|behavior_server|smoother_server|velocity_smoother|waypoint_follower"
parar_sim
exit $RC
