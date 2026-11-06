"""ajustar_mapa.py - copia o mapa salvo pelo SLAM para o pacote e gera um PNG para conferir.
O frame do mapa = frame do mundo (a odometria do Gazebo ja e no mundo), entao as coordenadas
de casas.yaml valem direto no Nav2."""
import sys, yaml, shutil
from PIL import Image
bruto, destino, png = sys.argv[1], sys.argv[2], sys.argv[3]
m = yaml.safe_load(open(bruto + ".yaml"))
# o mapa do SLAM ja nasce no frame do mundo (odom = mundo), nao precisa deslocar
m["image"] = "condominio.pgm"
shutil.copy(bruto + ".pgm", destino + "/condominio.pgm")
yaml.safe_dump(m, open(destino + "/condominio.yaml", "w"), sort_keys=False)
Image.open(bruto + ".pgm").save(png)
print("mapa ajustado:", m)
