#!/usr/bin/env bash
# =====================================================================================
# apresentacao.sh - MODO APRESENTACAO: abre o Gazebo (janela) e o RViz e roda um cenario.
#   bash /mnt/c/Users/beatr/Downloads/ubers_delivery_robot/scripts/apresentacao.sh [cenarioN.yaml]
#   (padrao: cenario2.yaml = casas 1, 5 e 7, uns 6 minutos). Ctrl+C fecha tudo.
# Usa o MESMO script dos testes (rodar_cenario.sh), com GUI=1: assim a apresentacao tem tudo o que
# foi testado - freio, detector YOLO, alerta por LiDAR, vigia e o guarda que reinicia o Nav2 se a
# posicao do robo parar de chegar (ver README, secao 8).
# Antes de rodar: feche jogos, videos e abas pesadas do navegador (PC carregado = mais travamentos).
# Dica: na janela do Gazebo, botao direito no robo > "Follow" para a camera seguir o robo.
# =====================================================================================
CEN=${1:-cenario2.yaml}
echo "Modo apresentacao: $CEN"
echo "1) o Gazebo abre em ~30-60 s;  2) o Nav2 sobe;  3) o RViz abre;  4) o robo comeca as entregas."
echo "Se o Nav2 travar, aparece 'MAPA LOCAL CONGELOU' e ele volta sozinho em ~10 s."
GUI=1 exec bash /mnt/c/Users/beatr/Downloads/ubers_delivery_robot/scripts/rodar_cenario.sh "$CEN" camera:=true
