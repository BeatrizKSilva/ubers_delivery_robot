#!/usr/bin/env bash
# filmar.sh <pasta> - grava o cenario 4 para o VIDEO de apresentacao (nao e usado nos testes do relatorio).
# Liga a camera de filmagem (1280x720, atras do robo) e roda ferramentas/figurantes.py, que faz uma pessoa
# e um cachorro aparecerem ~2,3 m a frente do robo (e sumirem depois), para o freio aparecer no video.
# Os pedestres e o cachorro animados do mundo continuam andando normalmente.
R=${1:-$HOME/filmagem/f1}; rm -rf $R; mkdir -p $R/cam $R/yolo
export FILMAGEM=true FILMAGEM_HZ=${FILMAGEM_HZ:-6} FILMAGEM_DIR=$R/cam GRAVAR=$R/yolo
source /mnt/c/Users/beatr/Downloads/ubers_delivery_robot/scripts/ambiente.sh
( # figurantes: pessoa e cachorro aparecem na frente do robo (so para o video)
  for i in $(seq 1 120); do ros2 service list 2>/dev/null | grep -q /spawn_entity && break; sleep 2; done
  exec python3 $PROJ/ferramentas/figurantes.py
) > $R/figurantes.log 2>&1 &
FIG=$!
bash /mnt/c/Users/beatr/Downloads/ubers_delivery_robot/scripts/rodar_cenario.sh cenario4.yaml
cp $(ls -t $PROJ/resultados/logs/entregas_cenario4_*.log | head -1) $R/entregas.log
pkill -f figurantes.py; echo "quadros: $(ls $R/cam | wc -l)"; cat $R/figurantes.log
