#!/usr/bin/env bash
# rodar_cenario.sh <cenarioN.yaml> [camera:=true|false]
# camera:=true (padrao) liga tambem o detector YOLO; o alerta por LiDAR roda sempre.
# Sobe mundo + Nav2, roda o cenario de entregas e desliga tudo no final.
# GUI=1 (usado pelo apresentacao.sh): abre a janela do Gazebo e o RViz e, no fim, espera Enter.
# Ctrl+C a qualquer momento fecha tudo.
source /mnt/c/Users/beatr/Downloads/ubers_delivery_robot/scripts/ambiente.sh
CEN=${1:-pedidos.yaml}; CAM=${2:-camera:=true}; LOC=${LOC:-perfeita}   # LOC=amcl para usar o AMCL
GUI=${GUI:-0}
TUDO="entregador.detector|alerta_lidar|lib/entregador/|nav2_|bringup_launch|navegacao.launch|static_transform_publisher|amcl|map_server|lifecycle_manager|controller_server|planner_server|bt_navigator|behavior_server|smoother_server|velocity_smoother|waypoint_follower|rviz2"
fechar_tudo(){ kill $SUP $MON 2>/dev/null; kill -INT -$NV 2>/dev/null; sleep 2; pkill -9 -f "$TUDO" 2>/dev/null; parar_sim; }
trap 'echo; echo "Ctrl+C: fechando tudo..."; fechar_tudo; exit 130' INT TERM
mkdir -p $PROJ/resultados/logs
# limpa restos de uma execucao anterior (ex.: job cancelado)
pkill -9 -f "$TUDO" 2>/dev/null
SIMGUI=""; [ "$GUI" = 1 ] && SIMGUI="gui:=true"
subir_sim $PROJ/resultados/logs/sim.log ros2 launch condominio_mundo simulacao.launch.py $CAM $SIMGUI || exit 1
for t in 1 2 3; do
  setsid ros2 launch condominio_mundo navegacao.launch.py localizacao:=$LOC > $PROJ/resultados/logs/nav2.log 2>&1 &
  NV=$!
  if esperar_nav2 $PROJ/resultados/logs/nav2.log; then echo "Nav2 ativo (tentativa $t)"; break; fi
  echo "Nav2 nao ativou em 90 s (tentativa $t), reiniciando o Nav2"; kill -INT -$NV; sleep 3
  pkill -9 -f "entregador.detector|alerta_lidar|lib/entregador/gravador|lib/entregador/vigia|lib/entregador/guarda_nav2|nav2_|amcl|map_server|lifecycle_manager|controller_server|planner_server|bt_navigator|behavior_server|smoother_server|velocity_smoother|waypoint_follower"
  [ $t = 3 ] && { parar_sim; exit 1; }
done
# RViz (so com GUI=1). A config e copiada para um nome sem "nav2_": senao o reinicio do Nav2
# (pkill "nav2_|...") fecharia o RViz junto
if [ "$GUI" = 1 ]; then
  cp /opt/ros/humble/share/nav2_bringup/rviz/nav2_default_view.rviz /tmp/vista_robo.rviz
  setsid ros2 run rviz2 rviz2 -d /tmp/vista_robo.rviz --ros-args -p use_sim_time:=true > $PROJ/resultados/logs/rviz.log 2>&1 &
fi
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
# (o filtro grep la embaixo usa "bt_navigato[r]|amc[l]" para o pkill abaixo nao mata-lo)
# guarda do Nav2 (Rodada 4): o guarda_nav2 DETECTA o mapa local congelado e cria o arquivo-sinal;
# este laco mata os processos do Nav2 e sobe tudo de novo (processo novo = sem travamento)
rm -f $PROJ/resultados/logs/nav2_congelou; echo 0 > $PROJ/resultados/logs/nav2_voltou; : > $PROJ/resultados/logs/nav2_reinicios.log; : > $PROJ/resultados/logs/nav2_threads.log
setsid ros2 run entregador guarda_nav2 > $PROJ/resultados/logs/guarda.log 2>&1 &
NAVPAT="nav2_|navegacao.launch|map_para_odom|amcl|map_server|lifecycle_manager|controller_server|planner_server|bt_navigator|behavior_server|smoother_server|velocity_smoother|waypoint_follower"
( N=0
  while true; do
    if [ -f $PROJ/resultados/logs/nav2_congelou ]; then
      rm -f $PROJ/resultados/logs/nav2_congelou; N=$((N+1))
      echo "$(date +%T) mapa local congelado: matando e subindo o Nav2 de novo (reinicio $N)" >> $PROJ/resultados/logs/nav2_reinicios.log
      # diagnostico (sem sudo): em que chamada do kernel cada thread do controller_server esta parada
      CP=$(pgrep -f "nav2_controller/controller_server" | head -1)
      if [ -n "$CP" ]; then
        { echo "== $(date +%T) reinicio $N - threads do controller_server (pid $CP): nome / wchan / estado"
          for th in /proc/$CP/task/*; do echo "$(cat $th/comm 2>/dev/null) | $(cat $th/wchan 2>/dev/null) | $(awk '{print $3}' $th/stat 2>/dev/null)"; done
        } >> $PROJ/resultados/logs/nav2_threads.log
      fi
      pkill -9 -f "$NAVPAT"; sleep 3
      for t in 1 2 3; do
        setsid ros2 launch condominio_mundo navegacao.launch.py localizacao:=$LOC > $PROJ/resultados/logs/nav2_reinicio$N.log 2>&1 &
        if esperar_nav2 $PROJ/resultados/logs/nav2_reinicio$N.log; then
          echo "$(date +%T) Nav2 de volta (tentativa $t)" >> $PROJ/resultados/logs/nav2_reinicios.log
          echo $N > $PROJ/resultados/logs/nav2_voltou; break; fi   # o entregas.py espera este arquivo
        echo "$(date +%T) Nav2 nao voltou (tentativa $t)" >> $PROJ/resultados/logs/nav2_reinicios.log
        pkill -9 -f "$NAVPAT"; sleep 3
      done
    fi
    sleep 1
  done ) &
SUP=$!
# GRAVAR=<pasta>: grava imagens da camera e a trajetoria para o video (usado pelo run_teste.sh)
[ -n "$GRAVAR" ] && setsid ros2 run entregador gravador --ros-args -p pasta:=$GRAVAR > $PROJ/resultados/logs/gravador.log 2>&1 &
sleep 8
timeout 3000 ros2 run entregador entregas --pedidos $CEN --localizacao $LOC 2>&1 | grep -vE "^\[INFO\]|^\[WARN\].*(bt_navigato[r]|amc[l])"
RC=${PIPESTATUS[0]}
if [ "$GUI" = 1 ]; then
  echo; echo "Cenario terminado (reinicios do Nav2 nesta execucao: $(cat $PROJ/resultados/logs/nav2_voltou))."
  read -r -p "Aperte Enter para fechar o Gazebo e o RViz... " _
fi
fechar_tudo
exit $RC
