"""gerar_mundo.py - gera o mundo do condominio a partir de uma "planta" em Python.

Gera 3 arquivos:
  condominio_mundo/worlds/condominio.world  -> o mundo do Gazebo
  condominio_mundo/config/casas.yaml        -> portaria + casas + ponto de entrega (usado na Etapa 5)
  resultados/planta_condominio.png          -> desenho visto de cima, para conferir

Planta (em metros, X para a direita/leste, Y para cima/norte):
  - Rua em anel (formato "U" fechado): esquerda x=-14, direita x=+14, baixo y=6, topo y=50.
  - Rua de entrada vindo da portaria (0, -6) ate a rua de baixo.
  - 8 casas: 3 a oeste, 2 ao norte e 3 a leste. Entrega na calcada em frente.
  - Praca no meio com arvores e bancos. Muro em volta de tudo.
"""
import math, os, sys
def yaml_dump(l): return "areas:\n" + "".join(f"  - [{a}, {b}, {c}, {d}]\n" for a, b, c, d in l)
PKG = sys.argv[1]            # .../condominio_ws/src/condominio_mundo
RES = sys.argv[2]            # .../resultados

# ------------------------------------------------------------------ dados da planta
RUA_L = 6.0   # largura da rua
CAL = 2.0     # largura da calcada
# (numero, modelo, x, y, yaw, ponto de entrega (x, y, yaw do robo))
CASAS = [
    (1, "house_1", -26, 11, math.pi/2,  (-18, 11, math.pi)),
    (2, "house_2", -26, 28, math.pi/2,  (-18, 28, math.pi)),
    (3, "house_3", -26, 45, math.pi/2,  (-18, 45, math.pi)),
    (4, "house_1",  -8, 62, 0.0,        ( -8, 54, math.pi/2)),
    (5, "house_2",   8, 62, 0.0,        (  8, 54, math.pi/2)),
    (6, "house_3",  26, 45, -math.pi/2, ( 18, 45, 0.0)),
    (7, "house_1",  26, 28, -math.pi/2, ( 18, 28, 0.0)),
    (8, "house_2",  26, 11, -math.pi/2, ( 18, 11, 0.0)),
]
PORTARIA = (0.0, -6.0, math.pi/2)    # robo comeca aqui, olhando para o norte

# placas planas so visuais (sem colisao, nao pesam): (nome, x0, x1, y0, y1, cor)
ASFALTO, CALCADA, GRAMA = "0.25 0.25 0.27 1", "0.72 0.70 0.66 1", "0.35 0.55 0.30 1"
PISOS = [
    ("grama_geral", -34, 34, -14, 72, GRAMA, 0.002),
    ("rua_entrada", -3, 3, -12, 3, ASFALTO, 0.006),
    ("rua_baixo", -17, 17, 3, 9, ASFALTO, 0.006),
    ("rua_topo", -17, 17, 47, 53, ASFALTO, 0.006),
    ("rua_esq", -17, -11, 3, 53, ASFALTO, 0.006),
    ("rua_dir", 11, 17, 3, 53, ASFALTO, 0.006),
    ("calc_esq_fora", -19, -17, 1, 55, CALCADA, 0.010),
    ("calc_dir_fora", 17, 19, 1, 55, CALCADA, 0.010),
    ("calc_topo_fora", -19, 19, 53, 55, CALCADA, 0.010),
    ("calc_baixo_fora_e", -19, -3, 1, 3, CALCADA, 0.010),
    ("calc_baixo_fora_d", 3, 19, 1, 3, CALCADA, 0.010),
    ("calc_esq_dentro", -11, -9, 9, 47, CALCADA, 0.010),
    ("calc_dir_dentro", 9, 11, 9, 47, CALCADA, 0.010),
    ("calc_baixo_dentro", -9, 9, 9, 11, CALCADA, 0.010),
    ("calc_topo_dentro", -9, 9, 45, 47, CALCADA, 0.010),
    ("portaria_piso", -9, 9, -12, -1, CALCADA, 0.004),
]
# muro em volta (com colisao): (x0, x1, y0, y1)
MUROS = [(-34, 34, -14.2, -14), (-34, 34, 72, 72.2), (-34.2, -34, -14, 72), (34, 34.2, -14, 72)]

# objetos: (modelo, nome, x, y, yaw)
ADERECOS = [("security_booth", "guarita", 7.5, -6.5, 0.0),
            ("stop_sign", "pare", 3.6, 0.0, math.pi),   # no gramado: na calcada o robo prendeu nele (testado)
            ("fence", "cerca_1", -6.0, -2.0, math.pi/2), ("fence", "cerca_2", -11.0, -2.0, math.pi/2),
            ("standing_person", "porteiro", 5.0, -9.5, math.pi/2),
            ("fire_hydrant", "hidrante", -19.5, 6.0, 0.0),
            ("construction_cone", "cone_1", -17.9, 35.0, 0.0),  # no caminho, entre as casas 2 e 3
            ("construction_cone", "cone_2", -17.6, 35.8, 0.0),
            ("construction_cone", "cone_3", 0.8, 6.0, 0.0)]     # na rua de baixo
for i, y in enumerate([21, 35, 49]):
    ADERECOS += [("lamp_post", f"poste_o{i}", -20.4, y, 0.0), ("lamp_post", f"poste_l{i}", 20.4, y, math.pi)]
# caixa de correio de cada casa: no jardim, FORA da calcada (antes ficava na borda da calcada e o
# robo, que nao tem colisao no corpo, chegou a ficar preso em cima de uma - testado)
for n, _, cx, cy, _, (ex, ey, _) in CASAS:
    if abs(ex) == 18: ADERECOS.append(("mailbox", f"correio_{n}", ex - 2.8 if ex < 0 else ex + 2.8, ey + 2.5, 0.0))
    else:             ADERECOS.append(("mailbox", f"correio_{n}", ex + 2.5, ey + 2.8, math.pi/2))
for i, (x, y) in enumerate([(-5, 18), (5, 18), (-5, 38), (5, 38)]):
    ADERECOS.append(("oak_tree" if i % 2 == 0 else "pine_tree", f"arvore_{i}", x, y, 0.0))
ADERECOS += [("bench", "banco_1", -2.0, 28, 0.0), ("bench", "banco_2", 2.0, 28, math.pi),
             ("trash_bin", "lixo_1", 0, 31.5, 0.0), ("trash_bin", "lixo_2", -12.0, 1.5, 0.0)]

# pedestres (actors): trajeto ida e volta, 1 m/s. Cruzam a rota do robo.
PEDESTRES = [("pedestre_1", (-6.0, 1.5), (-6.0, 10.5)),     # atravessa a rua de baixo
             ("pedestre_2", (-20.4, 31.0), (-8.0, 31.0))]   # atravessa a rua da esquerda

ESCALA_ACTOR = """
        <scaling collision="LHipJoint_LeftUpLeg_collision" scale="0.01 0.001 0.001"/>
        <scaling collision="LeftUpLeg_LeftLeg_collision" scale="8.0 8.0 1.0"/>
        <scaling collision="LeftLeg_LeftFoot_collision" scale="8.0 8.0 1.0"/>
        <scaling collision="LeftFoot_LeftToeBase_collision" scale="4.0 4.0 1.5"/>
        <scaling collision="RHipJoint_RightUpLeg_collision" scale="0.01 0.001 0.001"/>
        <scaling collision="RightUpLeg_RightLeg_collision" scale="8.0 8.0 1.0"/>
        <scaling collision="RightLeg_RightFoot_collision" scale="8.0 8.0 1.0"/>
        <scaling collision="RightFoot_RightToeBase_collision" scale="4.0 4.0 1.5"/>
        <scaling collision="LowerBack_Spine_collision" scale="12.0 20.0 5.0" pose="0.05 0 0 0 -0.2 0"/>
        <scaling collision="Spine_Spine1_collision" scale="0.01 0.001 0.001"/>
        <scaling collision="Neck_Neck1_collision" scale="0.01 0.001 0.001"/>
        <scaling collision="Neck1_Head_collision" scale="5.0 5.0 3.0"/>
        <scaling collision="LeftShoulder_LeftArm_collision" scale="0.01 0.001 0.001"/>
        <scaling collision="LeftArm_LeftForeArm_collision" scale="5.0 5.0 1.0"/>
        <scaling collision="LeftForeArm_LeftHand_collision" scale="5.0 5.0 1.0"/>
        <scaling collision="LeftFingerBase_LeftHandIndex1_collision" scale="4.0 4.0 3.0"/>
        <scaling collision="RightShoulder_RightArm_collision" scale="0.01 0.001 0.001"/>
        <scaling collision="RightArm_RightForeArm_collision" scale="5.0 5.0 1.0"/>
        <scaling collision="RightForeArm_RightHand_collision" scale="5.0 5.0 1.0"/>
        <scaling collision="RightFingerBase_RightHandIndex1_collision" scale="4.0 4.0 3.0"/>"""

# ------------------------------------------------------------------ montagem do .world
def piso(nome, x0, x1, y0, y1, cor, z):
    return f"""      <visual name="{nome}"><pose>{(x0+x1)/2} {(y0+y1)/2} {z} 0 0 0</pose>
        <geometry><box><size>{x1-x0} {y1-y0} 0.004</size></box></geometry>
        <material><ambient>{cor}</ambient><diffuse>{cor}</diffuse></material></visual>\n"""

def incluir(modelo, nome, x, y, yaw):
    return f"""    <include><uri>model://{modelo}</uri><name>{nome}</name><static>true</static>
      <pose>{x:.2f} {y:.2f} 0 0 0 {yaw:.4f}</pose></include>\n"""

# cachorro (Labrador realista, kenchoo, CC-BY) que PASSEIA pela calcada leste, ida e volta,
# esperando 10 s em cada ponta (plugin PasseioPlugin do pacote condominio_mundo)
CACHORRO = {"nome": "cachorro", "pontos": [(18.6, 20.0), (18.6, 40.0)], "velocidade": 0.8, "espera": 10.0}

def cachorro(c):
    (x0, y0), (x1, y1) = c["pontos"][0], c["pontos"][-1]
    pts = "".join(f"<ponto>{x} {y}</ponto>" for x, y in c["pontos"])
    return f"""    <model name="{c['nome']}"><static>true</static>
      <pose>{x0} {y0} 0 0 0 {math.atan2(y1-y0, x1-x0):.4f}</pose>
      <link name="link">
        <collision name="corpo"><pose>0.05 0 0.35 0 0 0</pose><geometry><box><size>0.95 0.32 0.60</size></box></geometry></collision>
        <visual name="visual"><geometry><mesh><uri>model://labrador/meshes/labrador.obj</uri></mesh></geometry></visual>
      </link>
      <plugin name="passeio" filename="libPasseioPlugin.so">{pts}
        <velocidade>{c['velocidade']}</velocidade><espera>{c['espera']}</espera></plugin>
    </model>\n"""

def pedestre(nome, a, b):
    d = math.dist(a, b); t = d / 1.0
    ya, yb = math.atan2(b[1]-a[1], b[0]-a[0]), math.atan2(a[1]-b[1], a[0]-b[0])
    # atravessa, ESPERA 25 s na calcada (como uma pessoa de verdade), vira e volta.
    # Sem espera (ou com so 8 s) o pedestre ficava indo e voltando quase sem parar e o robo
    # passava a maior parte do tempo esperando (testado).
    E = 25.0
    wps = [(0, a, ya), (t, b, ya), (t+E, b, ya), (t+E+1, b, yb), (2*t+E+1, a, yb), (2*t+2*E+1, a, yb), (2*t+2*E+2, a, ya)]
    w = "".join(f"          <waypoint><time>{tt:.1f}</time><pose>{p[0]} {p[1]} 0 0 0 {yy:.4f}</pose></waypoint>\n" for tt, p, yy in wps)
    return f"""    <actor name="{nome}">
      <skin><filename>file://media/models/walk.dae</filename><scale>1.0</scale></skin>
      <animation name="walking"><filename>file://media/models/walk.dae</filename><scale>1.0</scale>
        <interpolate_x>true</interpolate_x></animation>
      <plugin name="colisao_{nome}" filename="libActorCollisionsPlugin.so">{ESCALA_ACTOR}
      </plugin>
      <script><loop>true</loop><auto_start>true</auto_start>
        <trajectory id="0" type="walking">
{w}        </trajectory></script>
    </actor>\n"""

w = ['<?xml version="1.0"?>\n<!-- GERADO por ferramentas/gerar_mundo.py: edite o script, nao este arquivo -->\n<sdf version="1.6">\n  <world name="condominio">\n']
w.append("""    <!-- servico /gazebo/set_entity_state: usado nos testes para teleportar o robo -->
    <plugin name="estado_gazebo" filename="libgazebo_ros_state.so">
      <ros><namespace>/gazebo</namespace></ros><update_rate>1.0</update_rate></plugin>
    <physics type="ode"><max_step_size>0.002</max_step_size><real_time_factor>1</real_time_factor>
      <real_time_update_rate>500</real_time_update_rate></physics>
    <scene><shadows>false</shadows><grid>false</grid><ambient>0.6 0.6 0.6 1</ambient>
      <background>0.7 0.8 0.95 1</background></scene>
    <light name="sol" type="directional"><cast_shadows>false</cast_shadows><pose>0 0 30 0 0 0</pose>
      <diffuse>0.9 0.9 0.9 1</diffuse><specular>0.1 0.1 0.1 1</specular><direction>-0.4 0.3 -0.9</direction></light>
    <model name="chao"><static>true</static><link name="link">
      <collision name="c"><geometry><plane><normal>0 0 1</normal><size>200 200</size></plane></geometry>
        <surface><friction><ode><mu>1.0</mu><mu2>1.0</mu2></ode></friction></surface></collision>
""")
w += [piso(*p) for p in PISOS]
w.append("    </link></model>\n")
w.append('    <model name="muro"><static>true</static><link name="link">\n')
for i, (x0, x1, y0, y1) in enumerate(MUROS):
    g = f"<geometry><box><size>{x1-x0} {y1-y0} 2.0</size></box></geometry>"
    w.append(f'      <collision name="c{i}"><pose>{(x0+x1)/2} {(y0+y1)/2} 1.0 0 0 0</pose>{g}</collision>\n'
             f'      <visual name="v{i}"><pose>{(x0+x1)/2} {(y0+y1)/2} 1.0 0 0 0</pose>{g}'
             f'<material><ambient>0.85 0.82 0.75 1</ambient><diffuse>0.85 0.82 0.75 1</diffuse></material></visual>\n')
w.append("    </link></model>\n")
for n, mod, x, y, yaw, _ in CASAS:
    w.append(incluir(mod, f"casa_{n}", x, y, yaw))
base = list(w)
os.makedirs(f"{PKG}/worlds", exist_ok=True)
# mundo completo (com pedestres e cachorro)
w = base + [incluir(*a) for a in ADERECOS] + [pedestre(*p) for p in PEDESTRES] + [cachorro(CACHORRO)] + ["  </world>\n</sdf>\n"]
open(f"{PKG}/worlds/condominio.world", "w").write("".join(w))
# mundo para gerar o MAPA: sem o que se move (pedestres e cachorro),
# senao eles virariam obstaculos fixos no mapa
w = base + [incluir(*a) for a in ADERECOS] + ["  </world>\n</sdf>\n"]
open(f"{PKG}/worlds/condominio_mapeamento.world", "w").write("".join(w))

# ------------------------------------------------------------------ casas.yaml
y = ["# GERADO por ferramentas/gerar_mundo.py",
     "# Coordenadas no frame 'map' (= mundo do Gazebo, o mapa e gerado com o robo partindo da portaria)",
     f"portaria: {{x: {PORTARIA[0]}, y: {PORTARIA[1]}, yaw: {PORTARIA[2]:.4f}}}", "casas:"]
for n, mod, x, yy, _, (ex, ey, eyaw) in CASAS:
    y.append(f"  {n}: {{x: {ex}, y: {ey}, yaw: {eyaw:.4f}}}   # {mod} em ({x}, {yy})")
os.makedirs(f"{PKG}/config", exist_ok=True)
open(f"{PKG}/config/casas.yaml", "w").write("\n".join(y) + "\n")

# ------------------------------------------------------------------ areas permitidas (para o mapa do Nav2)
# o robo so anda em rua, calcada e no piso da portaria; o resto (gramados, jardins) vira proibido.
# As calcadas externas ganham 0,5 m de folga para o lado das casas (o robo para nelas para entregar).
perm = []
for nome, x0, x1, y0, y1, cor, _ in PISOS:
    if cor == GRAMA: continue
    if nome.startswith("calc_esq_fora"): x0 -= 0.5
    if nome.startswith("calc_dir_fora"): x1 += 0.5
    if nome.startswith("calc_topo_fora"): y1 += 0.5
    perm.append([x0, x1, y0, y1])
open(f"{PKG}/config/areas_permitidas.yaml", "w").write("# GERADO por gerar_mundo.py: retangulos [x0, x1, y0, y1] onde o robo pode andar\n" + yaml_dump(perm))

# ------------------------------------------------------------------ planta.png
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
TAM = {"house_1": (11.0, 8.6), "house_2": (8.5, 6.5), "house_3": (8.8, 5.8)}
fig, ax = plt.subplots(figsize=(8, 9))
cores = {GRAMA: "#7fae6a", ASFALTO: "#45454a", CALCADA: "#c9c3b6"}
for nome, x0, x1, y0, y1, cor, _ in PISOS:
    ax.add_patch(Rectangle((x0, y0), x1-x0, y1-y0, color=cores[cor], zorder=1 if cor == GRAMA else 2))
for x0, x1, y0, y1 in MUROS:
    ax.add_patch(Rectangle((x0, y0), x1-x0, y1-y0, color="#8a7f6a", zorder=3))
for n, mod, x, yy, yaw, (ex, ey, _) in CASAS:
    a, b = TAM[mod]
    if abs(math.sin(yaw)) > 0.5: a, b = b, a
    ax.add_patch(Rectangle((x-a/2, yy-b/2), a, b, color="#c0504d", zorder=4))
    ax.text(x, yy, str(n), color="white", ha="center", va="center", fontsize=14, weight="bold", zorder=5)
    ax.plot(ex, ey, "o", color="#f2c14e", ms=7, zorder=6)
simb = {"construction_cone": ("^", "#ff7f0e"), "labrador": ("*", "#8b4513"), "lamp_post": ("|", "black"),
        "mailbox": ("s", "#1f77b4"), "oak_tree": ("o", "#2e7d32"), "pine_tree": ("o", "#1b5e20"),
        "standing_person": ("P", "#9467bd"), "security_booth": ("s", "#555555")}
for mod, nome, x, yy, _ in ADERECOS:
    m, c = simb.get(mod, ("x", "#333333"))
    ax.plot(x, yy, m, color=c, ms=12 if mod in ("security_booth", "oak_tree") else 7, zorder=6)
for nome, a, b in PEDESTRES:
    ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="<->", color="#9467bd", lw=2), zorder=7)
ax.annotate("", xy=CACHORRO["pontos"][-1], xytext=CACHORRO["pontos"][0], arrowprops=dict(arrowstyle="<->", color="#8b4513", lw=2), zorder=7)
ax.plot(PORTARIA[0], PORTARIA[1], "D", color="#00bcd4", ms=11, zorder=8)
ax.text(PORTARIA[0]+1.2, PORTARIA[1]-1.5, "portaria (inicio)", fontsize=9, zorder=8)
ax.set_xlim(-36, 36); ax.set_ylim(-16, 74); ax.set_aspect("equal")
ax.set_title("Condominio - casas (vermelho), entregas (amarelo), pedestres (roxo), cachorro (marrom), cones (^)", fontsize=9)
ax.set_xlabel("x (m)"); ax.set_ylabel("y (m)")
os.makedirs(RES, exist_ok=True)
fig.savefig(f"{RES}/planta_condominio.png", dpi=110, bbox_inches="tight")
print("mundo, casas.yaml e planta gerados")
