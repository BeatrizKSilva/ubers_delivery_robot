#!/usr/bin/env bash
# =============================================================
# diagnostico.sh  -  ETAPA 0 (somente LEITURA, nao apaga nada)
# Verifica o que esta instalado no Ubuntu (WSL) e quanto espaco
# cada coisa ocupa. Nao usa sudo. Saida vai para diagnostico.txt
# na pasta do projeto, para o Claude ler direto.
# =============================================================
sec(){ echo; echo "===== $1 ====="; }   # imprime um titulo de secao

sec "SISTEMA";      lsb_release -ds; uname -r; nproc; free -h
sec "DISCO";        df -h / ~ /mnt/c 2>/dev/null
sec "ROS2";         ls /opt/ros 2>&1
source /opt/ros/humble/setup.bash 2>/dev/null
echo "ROS_DISTRO=$ROS_DISTRO"
ros2 pkg list 2>/dev/null | grep -E '^(nav2_bringup|nav2_simple_commander|slam_toolbox|gazebo_ros|gazebo_plugins|turtlebot3_gazebo|turtlebot3_navigation2|robot_state_publisher|xacro|cv_bridge|vision_msgs)$' || echo "ros2 nao encontrado"
sec "GAZEBO";       gazebo --version 2>&1 | head -2
sec "FERRAMENTAS 3D"; for p in blender assimp xvfb-run ffmpeg git colcon rosdep; do printf "%-10s " $p; command -v $p || echo "FALTA"; done
sec "GPU";          nvidia-smi --query-gpu=name,driver_version,memory.total,memory.used --format=csv 2>&1
echo "DISPLAY=$DISPLAY  WAYLAND_DISPLAY=$WAYLAND_DISPLAY"
glxinfo -B 2>/dev/null | grep -E 'renderer|version' || echo "glxinfo indisponivel (mesa-utils)"
sec "PYTHON";       python3 --version
python3 - <<'PY'
try:
    import torch; print("torch", torch.__version__, "| CUDA:", torch.cuda.is_available())
except Exception as e: print("torch NAO instalado:", e)
try:
    import ultralytics; print("ultralytics", ultralytics.__version__)
except Exception as e: print("ultralytics NAO instalado")
PY
sec "CACHES (tamanho)"; du -sh ~/.cache ~/.cache/* 2>/dev/null | sort -h | tail -15
du -sh /var/cache/apt/archives 2>/dev/null
sec "WORKSPACES ROS ANTIGOS em ~"; for d in ~/*/; do [ -d "$d/src" ] && du -sh "$d"; done 2>/dev/null
sec "PASTAS GRANDES em ~ (top 15)"; du -sh ~/* ~/.[!.]* 2>/dev/null | sort -h | tail -15
sec "APT AUTOREMOVE (SIMULACAO -s, nada e removido)"; apt-get -s autoremove 2>/dev/null | grep -E '^Remv|newly|upgraded' | head -60
sec "GIT";          git config --global user.name; git config --global user.email
sec "FIM"; date
