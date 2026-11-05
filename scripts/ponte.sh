#!/usr/bin/env bash
# =============================================================
# ponte.sh - "ponte" entre o Claude e o seu Ubuntu.
# O Claude escreve scripts em ponte/fila/. Este loop executa cada
# um (em ordem), salva a saida em ponte/saida/<nome>.log e o codigo
# de saida em <nome>.status. Pare a qualquer momento com Ctrl+C.
# Ele NAO tem sudo: comandos com sudo vao falhar e eu te peco.
# =============================================================
P=/mnt/c/Users/beatr/Downloads/ubers_delivery_robot/ponte
echo "Ponte ligada. Ctrl+C para parar."
while true; do
  for f in $(ls "$P/fila"/*.sh 2>/dev/null | sort); do
    n=$(basename "$f" .sh)
    mv "$f" "$P/feitos/$n.sh"                       # tira da fila antes de rodar
    echo "[$(date +%T)] rodando $n"
    ( cd ~ && sudo -n true 2>/dev/null; timeout 3h bash -l "$P/feitos/$n.sh" ) \
        > "$P/saida/$n.log" 2>&1 < /dev/null
    echo $? > "$P/saida/$n.status"                  # 0 = deu certo
    echo "[$(date +%T)] fim $n (codigo $(cat "$P/saida/$n.status"))"
  done
  sleep 2
done
