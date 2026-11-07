"""areas_proibidas.py - deixa LIVRE no mapa so onde o robo pode andar (rua, calcada, portaria);
todo o resto vira "ocupado". Motivos (testados):
  - parte da praca saiu livre no mapa do SLAM e o robo ficou preso no tronco de uma arvore;
  - os jardins na frente das casas tambem: o Nav2 cortou caminho por eles e o robo entrou
    na varanda da casa 8 (o corpo do robo nao tem colisao).
As areas permitidas vem de condominio_mundo/config/areas_permitidas.yaml (gerado com o mundo).
Uso: python areas_proibidas.py <mapa.yaml> <areas_permitidas.yaml>  (guarda o original em .orig.pgm)"""
import sys, os, shutil, yaml
from PIL import Image
arq, arq_areas = sys.argv[1], sys.argv[2]
m = yaml.safe_load(open(arq))
areas = yaml.safe_load(open(arq_areas))["areas"]
pgm = os.path.join(os.path.dirname(arq), m["image"])
orig = pgm.replace(".pgm", ".orig.pgm")
if not os.path.exists(orig):
    shutil.copy(pgm, orig)                # sempre parte do mapa original do SLAM
img = Image.open(orig).convert("L")
px = img.load(); W, H = img.size; res = m["resolution"]; ox, oy = m["origin"][0], m["origin"][1]
n = 0
for j in range(H):
    wy = oy + (H - 1 - j + 0.5) * res          # linha 0 da imagem = topo (y maximo)
    faixas = [(a[0], a[1]) for a in areas if a[2] <= wy <= a[3]]
    for i in range(W):
        wx = ox + (i + 0.5) * res
        dentro = any(x0 <= wx <= x1 for x0, x1 in faixas)
        if not dentro and px[i, j] != 0:
            px[i, j] = 0; n += 1                   # 0 = preto = ocupado
        elif dentro and px[i, j] == 205:
            # rua/calcada que o LiDAR nao "pintou" (raio sem obstaculo ate 12 m fica desconhecido no
            # SLAM): sabemos que e piso livre, entao marca como livre (254)
            px[i, j] = 254
img.save(pgm)
print(f"{len(areas)} areas permitidas; {n} celulas marcadas como proibidas")
