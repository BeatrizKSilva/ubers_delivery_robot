# ambiente.sh - carregue com: source scripts/ambiente.sh   (de qualquer pasta: source <projeto>/scripts/ambiente.sh)
export PROJ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # pasta do projeto (onde este script esta)
export WS=~/condominio_ws
source /opt/ros/humble/setup.bash
[ -f $WS/install/setup.bash ] && source $WS/install/setup.bash
source /usr/share/gazebo/setup.sh
# OpenGL pela placa NVIDIA (sem isso o WSL usa a Intel ou CPU)
export GALLIUM_DRIVER=d3d12
export MESA_D3D12_DEFAULT_ADAPTER_NAME=NVIDIA
export ROS_DOMAIN_ID=42          # isola de outros ROS na rede
compilar(){ (cd $WS && colcon build --base-paths $PROJ/condominio_ws/src "$@") && source $WS/install/setup.bash; }
parar_sim(){ pkill -INT -f "ros2 launch" 2>/dev/null; sleep 2; pkill -9 -x gzserver; pkill -9 -x gzclient; pkill -f robot_state_publisher; pkill -9 -f "entregador/freio|lib/entregador/freio|filtro_scan|teste_movimento|teste_mundo|robo_vazio.launch|simulacao.launch|spawn_entity|robot_state_publisher|explorar_mapa"; ros2 daemon stop >/dev/null 2>&1; local k; for k in 1 2 3 4 5 6 7 8 9 10; do pgrep -x gzserver >/dev/null || break; sleep 1; done; }
# subir_sim <log> <comando launch...>: sobe a simulacao e confirma que o robo foi colocado e o
# gzserver continua vivo 8 s depois. Se cair (segfault intermitente do Gazebo 11), tenta ate 3x.
subir_sim(){ local log=$1; shift; local t k
  for t in 1 2 3; do
    parar_sim
    setsid "$@" > "$log" 2>&1 & SIM_PID=$!
    for k in $(seq 1 60); do grep -q "joint_states\]: Going to publish" "$log" && break; grep -q "exit code -11" "$log" && break; sleep 1; done
    sleep 8
    if ! grep -q "exit code -11" "$log" && pgrep -x gzserver >/dev/null && grep -q "Going to publish" "$log"; then echo "simulacao no ar (tentativa $t)"; return 0; fi
    echo "gzserver caiu na partida (tentativa $t), repetindo..."
  done
  return 1; }
# nao procurar modelos na internet (deixa a abertura do mundo lenta quando falta algum)
export GAZEBO_MODEL_DATABASE_URI=""
# ---- Comunicacao do ROS 2: CycloneDDS so local (ver scripts/cyclonedds_local.xml) ----
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export CYCLONEDDS_URI=file://$PROJ/scripts/cyclonedds_local.xml
unset FASTRTPS_DEFAULT_PROFILES_FILE ROS_DISCOVERY_SERVER ROS_LOCALHOST_ONLY
# esperar_nav2 <log>: espera os dois gerenciadores do Nav2 dizerem "Managed nodes are active" (ate 90 s)
esperar_nav2(){ local k; for k in $(seq 1 90); do [ $(grep -c "Managed nodes are active" "$1") -ge 2 ] && return 0; sleep 1; done; return 1; }
# Comunicacao interna do Gazebo tambem so local. Sem isso ele escolhia o IP 10.255.255.254
# (rede espelhada do WSL) e o LiDAR parava de publicar /scan (o plugin le o laser por ela).
export GAZEBO_IP=127.0.0.1
export GAZEBO_MASTER_URI=http://127.0.0.1:11345
