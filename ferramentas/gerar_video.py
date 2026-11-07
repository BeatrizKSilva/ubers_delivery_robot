"""gerar_video.py - depois de um teste, monta (sem abrir janela):
  video_camera.mp4 / video_camera.gif : imagens da camera com as deteccoes do YOLO (ffmpeg)
  trajeto.png                         : caminho do robo desenhado sobre o mapa, com as casas
Uso: python gerar_video.py <pasta da gravacao> <mapa.yaml> <cenario.yaml>"""
import os, sys, subprocess, csv, yaml
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image
pasta, mapa_yaml, cen = sys.argv[1], sys.argv[2], sys.argv[3]
q = os.path.join(pasta, "quadros")
n = len([f for f in os.listdir(q) if f.endswith(".jpg")]) if os.path.isdir(q) else 0
if n > 5:
    # 2 quadros por segundo simulado -> video 4x mais rapido (8 quadros/s)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "8", "-i", f"{q}/%05d.jpg",
                    "-vf", "scale=480:-2", "-c:v", "libx264", "-pix_fmt", "yuv420p", f"{pasta}/video_camera.mp4"], check=True)
    # GIF curto e leve: 1 de cada 2 quadros, 320 px, no maximo 60 s de GIF
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "8", "-i", f"{q}/%05d.jpg", "-t", "60",
                    "-vf", "select=not(mod(n\\,2)),scale=320:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=64[p];[b][p]paletteuse",
                    f"{pasta}/video_camera.gif"], check=True)
    print(f"video: {n} quadros -> video_camera.mp4 e .gif")
m = yaml.safe_load(open(mapa_yaml))
img = Image.open(os.path.join(os.path.dirname(mapa_yaml), m["image"]))
W, H = img.size; r = m["resolution"]; ox, oy = m["origin"][0], m["origin"][1]
fig, ax = plt.subplots(figsize=(6, 8))
ax.imshow(img, cmap="gray", extent=[ox, ox + W * r, oy, oy + H * r], vmin=0, vmax=255)
xs, ys = [], []
arq = os.path.join(pasta, "trajetoria.csv")
if os.path.exists(arq):
    for l in csv.DictReader(open(arq)):
        xs.append(float(l["x"])); ys.append(float(l["y"]))
ax.plot(xs, ys, "-", color="#1f77b4", lw=2, label="trajeto do robo")
c = yaml.safe_load(open(cen))
for k, v in c["casas"].items():
    cor = "#2ca02c" if k in c["pedidos"] else "#bbbbbb"
    ax.plot(v["x"], v["y"], "s", color=cor, ms=9); ax.text(v["x"] + 0.8, v["y"] + 0.8, str(k), fontsize=9)
p = c["portaria"]; ax.plot(p["x"], p["y"], "D", color="#ff7f0e", ms=10, label="portaria")
ax.set_title(f"{os.path.basename(cen)}: trajeto (casas com pedido em verde)", fontsize=9)
ax.legend(loc="lower right", fontsize=8); ax.set_xlim(-25, 25); ax.set_ylim(-14, 60)
fig.savefig(os.path.join(pasta, "trajeto.png"), dpi=100, bbox_inches="tight")
print("trajeto.png gerado")
