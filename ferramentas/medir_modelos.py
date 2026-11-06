"""Mede a caixa (bounding box) de cada modelo baixado, ja aplicando o <scale> do SDF."""
import sys, glob, os, re, warnings
warnings.filterwarnings("ignore")
import trimesh, logging
logging.disable(logging.CRITICAL)
base = sys.argv[1]
for d in sorted(glob.glob(base + "/*/")):
    n = os.path.basename(d.rstrip("/"))
    if n.startswith("_"): continue
    sdf = open(d + "model.sdf").read()
    vis = re.search(r"<visual.*?</visual>", sdf, re.S)
    sc = re.search(r"<scale>([^<]*)</scale>", vis.group(0) if vis else "")
    s = [float(x) for x in sc.group(1).split()] if sc else [1, 1, 1]
    uri = re.search(r"<mesh>\s*<uri>([^<]*)</uri>", vis.group(0) if vis else "")
    if not uri: print(f"{n:18s} sem mesh no visual"); continue
    arq = uri.group(1).split("/")[-1]
    cand = glob.glob(d + "**/" + arq, recursive=True)
    if not cand: print(f"{n:18s} mesh {arq} nao achado"); continue
    try:
        m = trimesh.load(cand[0], force="scene")
        un = 1.0
        if arq.lower().endswith('.dae'):
            u = re.search(r'<unit[^>]*meter="([0-9.eE+-]+)"', open(cand[0], errors='ignore').read(5000))
            un = float(u.group(1)) if u else 1.0
        ext = m.extents * s * un   # trimesh ignora a unidade do COLLADA; o Gazebo usa
        print(f"{n:18s} {arq:28s} tamanho x,y,z = {ext.round(2)} m  (scale {s})")
    except Exception as e:
        print(f"{n:18s} erro {e}")
