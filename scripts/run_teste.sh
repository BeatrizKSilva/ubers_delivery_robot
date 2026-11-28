#!/usr/bin/env bash
# =====================================================================================
# run_teste.sh - Etapa 7: testes SEM janelas (gzserver sem gzclient, sem RViz).
#   bash scripts/run_teste.sh [repeticoes] [cenarios...]
#   ex.: bash scripts/run_teste.sh 1 cenario1 cenario2      (padrao: 1 vez os 4 cenarios)
# Para cada execucao: sobe mundo + Nav2 + detector, roda o cenario, grava camera e trajeto,
# encerra tudo e gera em resultados/testes/<data>/<cenario>_<n>/:
#   video_camera.mp4, video_camera.gif, trajeto.png, recursos.log, entregas.log
# No fim: tabela-resumo (resultados/resumo.csv) e alerta se o notebook ficou sobrecarregado.
# =====================================================================================
source /mnt/c/Users/beatr/Downloads/ubers_delivery_robot/scripts/ambiente.sh
REP=${1:-1}; shift
CENARIOS=${@:-cenario1 cenario2 cenario3 cenario4}
PASTA=$PROJ/resultados/testes/$(date +%Y%m%d_%H%M)
mkdir -p $PASTA
CFG=$WS/install/entregador/share/entregador/config
echo "testes em $PASTA | repeticoes: $REP | cenarios: $CENARIOS"
for r in $(seq 1 $REP); do
  for c in $CENARIOS; do
    G=$PASTA/${c}_$r; mkdir -p $G
    echo "----- $c (execucao $r de $REP) -----"
    GRAVAR=$G bash $PROJ/scripts/rodar_cenario.sh $c.yaml camera:=true 2>&1 | grep -E "FIM|RESULTADO|Nav2 n|caiu"
    cp $PROJ/resultados/logs/recursos.log $PROJ/resultados/logs/guarda.log $PROJ/resultados/logs/nav2_reinicios.log $PROJ/resultados/logs/nav2_threads.log $G/ 2>/dev/null
    echo "  congelou: mapa local $(grep -c 'MAPA LOCAL CONGELADO' $G/guarda.log 2>/dev/null)x, mapa global $(grep -c 'MAPA GLOBAL CONGELADO' $G/guarda.log 2>/dev/null)x | Nav2 voltou: $(grep -c 'de volta' $G/nav2_reinicios.log 2>/dev/null)x"
    cp "$(ls -t $PROJ/resultados/logs/entregas_${c}_* | head -1)" $G/entregas.log 2>/dev/null
    ~/condominio_ws/.venv/bin/python -W ignore $PROJ/ferramentas/gerar_video.py $G \
        $WS/install/condominio_mundo/share/condominio_mundo/maps/condominio.yaml $CFG/$c.yaml 2>&1 | tail -2
    # sobrecarga? RTF MEDIO < 0,9 (simulacao mais lenta que o real; quedas curtas sao normais), carga > 10 (12 nucleos) ou RAM > 6500 MB
    awk '{for(i=1;i<=NF;i++){split($i,a,"="); if(a[1]=="RTF"&&a[2]!=""){n++; s+=a[2]; if(a[2]<mr||mr=="")mr=a[2]} if(a[1]=="carga"&&a[2]>mc)mc=a[2]; if(a[1]=="RAM"){v=a[2]+0; if(v>mm)mm=v}}}
         END{printf "  recursos: RTF medio %.2f (min %.2f) | carga max %.1f | RAM max %d MB\n", s/n, mr, mc, mm;
             if(s/n<0.9||mc>10||mm>6500) print "  ATENCAO: notebook sobrecarregado nesta execucao"}' $G/recursos.log
    grep -o "GPU=[0-9]* %, [0-9]* MiB" $G/recursos.log | sort -t= -k2 -n | tail -1 | sed 's/^/  pico /'
  done
done
echo "===== resumo (ultimas execucoes) ====="
tail -n $((REP * $(echo $CENARIOS | wc -w))) $PROJ/resultados/resumo.csv | column -s, -t
