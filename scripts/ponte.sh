#!/usr/bin/env bash
# =============================================================
# ponte.sh - "ponte" entre o Claude e o seu Ubuntu.
# O Claude escreve scripts em ponte/fila/. Este loop executa cada
# um (em ordem), salva a saida em ponte/saida/<nome>.log e o codigo
# de saida em <nome>.status. Pare a qualquer momento com Ctrl+C.
# Para CANCELAR so o job atual: crie o arquivo ponte/cancelar.
# Ele NAO tem sudo: comandos com sudo vao falhar e eu te peco.
# =============================================================
P=/mnt/c/Users/beatr/Downloads/ubers_delivery_robot/ponte
echo "Ponte ligada (v2, com cancelamento). Ctrl+C para parar."
while true; do
  for f in $(ls "$P/fila"/*.sh 2>/dev/null | sort); do
    n=$(basename "$f" .sh)
    mv "$f" "$P/feitos/$n.sh"
    echo "[$(date +%T)] rodando $n"
    ( cd ~ && exec setsid timeout 3h bash -l "$P/feitos/$n.sh" ) > "$P/saida/$n.log" 2>&1 < /dev/null &
    JOB=$!
    while kill -0 $JOB 2>/dev/null; do
      if [ -e "$P/cancelar" ]; then
        echo "[$(date +%T)] CANCELANDO $n"; echo "CANCELADO" >> "$P/saida/$n.log"
        kill -TERM -$JOB 2>/dev/null; sleep 3; kill -9 -$JOB 2>/dev/null
        mv "$P/cancelar" "$P/feitos/cancelado_$n" 2>/dev/null
      fi
      sleep 2
    done
    wait $JOB; echo $? > "$P/saida/$n.status"
    echo "[$(date +%T)] fim $n (codigo $(cat "$P/saida/$n.status"))"
  done
  sleep 2
done
