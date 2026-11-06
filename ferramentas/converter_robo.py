"""
converter_robo.py - converte o modelo glTF do Sketchfab ("Uber's delivery robot",
RoboticModels, CC-BY-4.0) para COLLADA (.dae), formato que o Gazebo Classic le.

O que o script faz (sem Blender, so Python):
  1. Le a cena glTF (malhas + transformacoes). glTF nao tem camera/luz como malha,
     entao so pegamos as geometrias (cameras/luzes ficam de fora automaticamente).
  2. Gira os eixos: glTF usa Y para cima; ROS/Gazebo usa Z para cima e X para frente.
  3. Escala para o tamanho real (comprimento alvo em metros).
  4. Centraliza: origem no centro do robo, na altura do chao (z = 0).
  5. Reduz poligonos (decimate) das malhas muito grandes.
  6. Usa cores lisas por material (sem texturas -> leve; a tela fica sem logotipo).
Uso:  python converter_robo.py scene.gltf saida.dae [comprimento_m]
"""
import sys
import numpy as np
import trimesh
import collada
from collada import material, source, geometry, scene

ORIGEM, DESTINO = sys.argv[1], sys.argv[2]
COMPRIMENTO_ALVO = float(sys.argv[3]) if len(sys.argv) > 3 else 0.79   # Serve real ~0,79 m
MAX_FACES_POR_MALHA = int(sys.argv[4]) if len(sys.argv) > 4 else 4000   # limite do decimate

cena = trimesh.load(ORIGEM, force="scene")

# Descobre a frente: assumimos frente = eixo horizontal mais comprido (verificado no log)
R = np.array([[0, 0, 1],    # X_ros = Z_gltf  (frente)
              [1, 0, 0],    # Y_ros = X_gltf  (lado)
              [0, 1, 0]],   # Z_ros = Y_gltf  (cima)
             dtype=float)

# Cores aproximadas de cada material do modelo (difusa, emissao)
CORES = {
    "WhitePlastic": ((0.92, 0.92, 0.92), (0, 0, 0)),
    "GreyMetalicPlastic": ((0.70, 0.71, 0.73), (0, 0, 0)),
    "BlackPlastic": ((0.06, 0.06, 0.06), (0, 0, 0)),
    "Wheels": ((0.08, 0.08, 0.08), (0, 0, 0)),
    "LinePattern": ((0.15, 0.15, 0.15), (0, 0, 0)),
    "WhiteFrontalLights": ((1.0, 1.0, 0.95), (0.9, 0.9, 0.85)),
    "TransmisiveRedPlastic": ((0.75, 0.10, 0.10), (0, 0, 0)),
    "RedLight": ((0.95, 0.15, 0.15), (0.8, 0.05, 0.05)),
    "Screen": ((0.12, 0.20, 0.50), (0.10, 0.18, 0.45)),
    "Sensors": ((0.04, 0.04, 0.05), (0, 0, 0)),
}

por_material, faces_antes = {}, 0
for no in cena.graph.nodes_geometry:
    T, nome_geo = cena.graph[no]
    g = cena.geometry[nome_geo].copy()
    if not isinstance(g, trimesh.Trimesh):
        continue                                  # ignora pontos/linhas
    g.apply_transform(T)
    faces_antes += len(g.faces)
    if len(g.faces) > MAX_FACES_POR_MALHA:        # decimate (reduz triangulos)
        try:
            g = g.simplify_quadric_decimation(face_count=MAX_FACES_POR_MALHA)
        except Exception as e:
            print("decimate indisponivel:", e)
    mat = getattr(getattr(g.visual, "material", None), "name", None) or "WhitePlastic"
    por_material.setdefault(mat, []).append((g.vertices @ R.T, g.faces))

todos = np.vstack([v for lst in por_material.values() for v, _ in lst])
mn, mx = todos.min(0), todos.max(0)
print("tamanho original (eixos ROS X,Y,Z):", (mx - mn).round(3))
k = COMPRIMENTO_ALVO / (mx[0] - mn[0])
centro = np.array([(mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, mn[2]])
print(f"escala {k:.4f} -> tamanho final C x L x A = {((mx - mn) * k).round(3)} m")

dae = collada.Collada()
nos, faces_depois = [], 0
for i, (mat, lst) in enumerate(sorted(por_material.items())):
    dif, emi = CORES.get(mat, ((0.8, 0.8, 0.8), (0, 0, 0)))
    ef = material.Effect(f"ef{i}", [], "phong", diffuse=dif + (1.0,), ambient=dif + (1.0,),
                         emission=emi + (1.0,), specular=(0.2, 0.2, 0.2, 1.0), shininess=20.0)
    m = material.Material(f"mat{i}", mat, ef)
    dae.effects.append(ef); dae.materials.append(m)
    V, F, off = [], [], 0
    for v, f in lst:
        V.append((v - centro) * k); F.append(f + off); off += len(v)
    V, F = np.vstack(V), np.vstack(F)
    N = trimesh.Trimesh(V, F, process=False).vertex_normals
    vs = source.FloatSource(f"v{i}", V.astype(np.float32).ravel(), ("X", "Y", "Z"))
    ns = source.FloatSource(f"n{i}", N.astype(np.float32).ravel(), ("X", "Y", "Z"))
    geo = geometry.Geometry(dae, f"g{i}", mat, [vs, ns])
    il = source.InputList(); il.addInput(0, "VERTEX", f"#v{i}"); il.addInput(0, "NORMAL", f"#n{i}")
    geo.primitives.append(geo.createTriangleSet(F.astype(np.int32).ravel(), il, f"ref{i}"))
    dae.geometries.append(geo)
    nos.append(scene.GeometryNode(geo, [scene.MaterialNode(f"ref{i}", m, inputs=[])]))
    faces_depois += len(F)
    print(f"  material {mat:24s} {len(F):6d} triangulos")
dae.scenes.append(scene.Scene("cena", [scene.Node("robo", children=nos)]))
dae.scene = dae.scenes[0]
dae.assetInfo.upaxis = "Z_UP"
dae.assetInfo.unitname, dae.assetInfo.unitmeter = "meter", 1.0
dae.write(DESTINO)
print(f"triangulos: {faces_antes} -> {faces_depois}; salvo em {DESTINO}")
