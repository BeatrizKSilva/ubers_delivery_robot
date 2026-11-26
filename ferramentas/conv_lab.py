"""Converte o Labrador (glTF, Y para cima, frente em +Z) para OBJ+MTL+textura no padrao do Gazebo:
X para frente, Z para cima, em metros, com os pes no chao (z=0). Textura reduzida para 1024 px."""
import sys, numpy as np, trimesh
from PIL import Image
src, dst, altura = sys.argv[1], sys.argv[2], float(sys.argv[3])
s = trimesh.load(src, force="scene")
R = np.array([[0,0,1,0],[1,0,0,0],[0,1,0,0],[0,0,0,1]], float)   # (x,y,z)_ros = (z,x,y)_gltf
partes = []
for n in s.graph.nodes_geometry:
    T, g = s.graph[n]; m = s.geometry[g].copy(); m.apply_transform(T); m.apply_transform(R); partes.append(m)
mn = np.min([p.bounds[0] for p in partes], 0); mx = np.max([p.bounds[1] for p in partes], 0)
k = altura / (mx[2] - mn[2]); c = np.array([(mn[0]+mx[0])/2, (mn[1]+mx[1])/2, mn[2]])
for p in partes:
    p.apply_translation(-c); p.apply_scale(k)
    mat = p.visual.material
    img = getattr(mat, "baseColorTexture", None) or getattr(mat, "image", None)
    if img is not None:
        img = img.convert("RGB").resize((1024, 1024))
        p.visual = trimesh.visual.TextureVisuals(uv=p.visual.uv, image=img)
cena = trimesh.Scene(partes)
print("tamanho final (C x L x A) m:", (np.array(cena.extents)).round(3), "triangulos:", sum(len(p.faces) for p in partes))
cena.export(dst + "/labrador.obj")
