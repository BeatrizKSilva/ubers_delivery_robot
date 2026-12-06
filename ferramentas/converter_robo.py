"""
converter_robo.py (v2) - converte o modelo glTF do Sketchfab ("Uber's delivery robot",
RoboticModels, CC-BY-4.0) para COLLADA (.dae), formato que o Gazebo Classic le.

Correcoes da v2 (o robo aparecia todo branco e com "riscos" pretos no Gazebo):
  - o nome do material e lido ANTES de reduzir os poligonos (a reducao apagava o material,
    e as rodas e outras pecas caiam no padrao "WhitePlastic": tudo branco);
  - as normais vem do proprio glTF (com cantos vivos). Antes eram recalculadas pela media
    dos vertices, o que escurecia os cantos e criava triangulos pretos nas quinas;
  - VERTEX e NORMAL em offsets separados no .dae (com o mesmo offset o Gazebo embaralhava os
    triangulos e o robo aparecia "aramado", com riscos e partes transparentes);
  - as rodas (pneus com relevo, ~58 mil triangulos) viram cilindros simples do mesmo tamanho;
    outras malhas grandes sao reduzidas e ganham normais suaves por angulo.
Uso:  python converter_robo.py scene.gltf saida.dae [comprimento_m] [max_faces_por_malha] [alvo]
"""
import sys
import numpy as np
import trimesh
import collada
from collada import material, source, geometry, scene

ORIGEM, DESTINO = sys.argv[1], sys.argv[2]
COMPRIMENTO_ALVO = float(sys.argv[3]) if len(sys.argv) > 3 else 0.79
MAX_FACES_POR_MALHA = int(sys.argv[4]) if len(sys.argv) > 4 else 2500   # malhas maiores que isso sao reduzidas
ALVO = int(sys.argv[5]) if len(sys.argv) > 5 else 1200                 # alvo da reducao (o resultado sai ~1,7x maior)

cena = trimesh.load(ORIGEM, force="scene", process=False)
R = np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]], dtype=float)   # glTF (Y para cima) -> ROS (Z para cima)

CORES = {   # (difusa, emissao) - cores lisas por material
    "WhitePlastic": ((0.90, 0.90, 0.90), (0, 0, 0)),
    "GreyMetalicPlastic": ((0.55, 0.57, 0.60), (0, 0, 0)),
    "BlackPlastic": ((0.07, 0.07, 0.08), (0, 0, 0)),
    "Wheels": ((0.10, 0.10, 0.10), (0, 0, 0)),
    "LinePattern": ((0.15, 0.15, 0.15), (0, 0, 0)),
    "WhiteFrontalLights": ((1.0, 1.0, 0.95), (0.9, 0.9, 0.85)),
    "TransmisiveRedPlastic": ((0.75, 0.10, 0.10), (0.2, 0, 0)),
    "RedLight": ((0.95, 0.15, 0.15), (0.8, 0.05, 0.05)),
    "Screen": ((0.12, 0.20, 0.50), (0.10, 0.18, 0.45)),
    "Sensors": ((0.04, 0.04, 0.05), (0, 0, 0)),
    "Sphere__0": ((0.04, 0.04, 0.05), (0, 0, 0)),
}

por_material, faces_antes = {}, 0
for no in cena.graph.nodes_geometry:
    T, nome_geo = cena.graph[no]
    g = cena.geometry[nome_geo].copy()
    if not isinstance(g, trimesh.Trimesh):
        continue
    mat = getattr(getattr(g.visual, "material", None), "name", None) or "WhitePlastic"   # ANTES de reduzir
    faces_antes += len(g.faces)
    g.apply_transform(T)
    if mat == "Wheels":
        # o pneu tem relevo e nao reduz abaixo de ~5600 triangulos: vira um cilindro do mesmo tamanho
        lo, hi = g.bounds; tam = hi - lo; eixo = int(np.argmin(tam))
        cil = trimesh.creation.cylinder(radius=float(np.delete(tam, eixo).max() / 2), height=float(tam[eixo]), sections=48)
        if eixo != 2:
            alvo = np.zeros(3); alvo[eixo] = 1
            cil.apply_transform(trimesh.geometry.align_vectors([0, 0, 1], alvo))
        cil.apply_translation((lo + hi) / 2)
        g = trimesh.graph.smooth_shade(cil, angle=np.radians(35))
    elif len(g.faces) > MAX_FACES_POR_MALHA:
        g.merge_vertices()
        g = g.simplify_quadric_decimation(face_count=ALVO)
        g = trimesh.graph.smooth_shade(g, angle=np.radians(35))          # suave nas curvas, vivo nas quinas
    N = np.asarray(g.vertex_normals)
    por_material.setdefault(mat, []).append((g.vertices @ R.T, g.faces, N @ R.T))

todos = np.vstack([v for lst in por_material.values() for v, _, _ in lst])
mn, mx = todos.min(0), todos.max(0)
k = COMPRIMENTO_ALVO / (mx[0] - mn[0])
centro = np.array([(mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, mn[2]])
print(f"escala {k:.4f} -> tamanho final C x L x A = {((mx - mn) * k).round(3)} m")

dae = collada.Collada()
nos, faces_depois = [], 0
for i, (mat, lst) in enumerate(sorted(por_material.items())):
    dif, emi = CORES.get(mat, ((0.8, 0.8, 0.8), (0, 0, 0)))
    ef = material.Effect(f"ef{i}", [], "phong", diffuse=dif + (1.0,), ambient=dif + (1.0,),
                         emission=emi + (1.0,), specular=(0.25, 0.25, 0.25, 1.0), shininess=25.0)
    m = material.Material(f"mat{i}", mat, ef)
    dae.effects.append(ef); dae.materials.append(m)
    V, F, NN, off = [], [], [], 0
    for v, f, n in lst:
        V.append((v - centro) * k); F.append(f + off); NN.append(n); off += len(v)
    V, F, NN = np.vstack(V), np.vstack(F), np.vstack(NN)
    NN = NN / np.maximum(np.linalg.norm(NN, axis=1, keepdims=True), 1e-9)
    vs = source.FloatSource(f"v{i}", V.astype(np.float32).ravel(), ("X", "Y", "Z"))
    ns = source.FloatSource(f"n{i}", NN.astype(np.float32).ravel(), ("X", "Y", "Z"))
    geo = geometry.Geometry(dae, f"g{i}", mat, [vs, ns])
    # VERTEX e NORMAL em offsets SEPARADOS (0 e 1), como o Blender exporta: o Gazebo Classic le os
    # indices de 2 em 2 quando ha 2 entradas e embaralhava os triangulos com o offset unico (0 e 0)
    il = source.InputList(); il.addInput(0, "VERTEX", f"#v{i}"); il.addInput(1, "NORMAL", f"#n{i}")
    idx = np.stack([F, F], axis=-1).astype(np.int32).ravel()
    geo.primitives.append(geo.createTriangleSet(idx, il, f"ref{i}"))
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
