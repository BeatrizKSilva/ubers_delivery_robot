#!/usr/bin/env python3
"""teste_yolo.py - Etapa 6: mede a taxa de acerto do YOLO em cada pessoa/animal do mundo.
Teleporta o robo para olhar cada alvo, deixa o detector rodando ~20 s (simulados) e conta:
  taxa = quadros em que a classe certa foi detectada / quadros em que o alvo estava na frente
"No campo de visao" = o alvo esta a menos de 12 m e dentro do angulo da camera (+-0,55 rad)."""
import json, math, sys, time, os
import numpy as np, cv2, rclpy
from rclpy.parameter import Parameter
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import String
from sensor_msgs.msg import Image
from gazebo_msgs.srv import SetEntityState, GetEntityState
from gazebo_msgs.msg import EntityState
SAIDA = sys.argv[1]
# (nome do teste, entidade no Gazebo, classe esperada, robo x, y, yaw)
TESTES = [("porteiro a 5 m", "porteiro", "pessoa", 0.0, -9.5, 0.0),
          ("porteiro a 2,5 m", "porteiro", "pessoa", 2.5, -9.5, 0.0),
          ("pedestre_1 cruzando a 5 m", "pedestre_1", "pessoa", -1.0, 6.0, math.pi),
          ("pedestre_2 cruzando a 5 m", "pedestre_2", "pessoa", -14.0, 26.0, math.pi/2),
          ("cachorro passando de lado a 3 m", "cachorro", "animal", 15.6, 30.0, 0.0),
          ("cachorro vindo de frente", "cachorro", "animal", 18.6, 17.0, math.pi/2)]
FAIXAS = [(0, 4), (4, 8), (8, 12)]   # taxa separada por distancia (m)

rclpy.init()
n = rclpy.create_node('teste_yolo', parameter_overrides=[Parameter('use_sim_time', value=True)])
st = {'obj': None, 'img': None}
n.create_subscription(String, '/deteccao/objetos', lambda m: st.__setitem__('obj', json.loads(m.data)), 10)
n.create_subscription(Image, '/deteccao/imagem', lambda m: st.__setitem__('img', m), qos_profile_sensor_data)
cs, cg = n.create_client(SetEntityState, '/gazebo/set_entity_state'), n.create_client(GetEntityState, '/gazebo/get_entity_state')
cs.wait_for_service(30); cg.wait_for_service(30)

def chamar(cli, req):
    f = cli.call_async(req); rclpy.spin_until_future_complete(n, f, timeout_sec=5); return f.result()

def agora(): return n.get_clock().now().nanoseconds / 1e9

def pos(nome):
    q = GetEntityState.Request(); q.name = nome; r = chamar(cg, q)
    return (r.state.pose.position.x, r.state.pose.position.y) if r and r.success else None

resultado = []
for titulo, alvo, classe, x, y, yaw in TESTES:
    e = EntityState(); e.name = 'uber_robot'; e.reference_frame = 'world'
    e.pose.position.x, e.pose.position.y, e.pose.position.z = x, y, 0.02
    e.pose.orientation.z, e.pose.orientation.w = math.sin(yaw/2), math.cos(yaw/2)
    q = SetEntityState.Request(); q.state = e; chamar(cs, q)
    t_fim = agora() + 2.0
    while agora() < t_fim: rclpy.spin_once(n, timeout_sec=0.05)    # estabiliza
    outros = {}
    vis = acerto = zona = 0; ultimo_t = None; melhor = None; confs = []
    fx = {f: [0, 0] for f in FAIXAS}; img_outro = {}
    t_fim = agora() + 40.0   # 40 s: o cachorro anda, precisa dar tempo de passar na frente
    while agora() < t_fim:
        rclpy.spin_once(n, timeout_sec=0.05)
        o = st['obj']
        if o is None or o['t'] == ultimo_t: continue
        ultimo_t = o['t']
        p = pos(alvo)
        if p is None: continue
        d = math.dist(p, (x, y)); ang = math.atan2(p[1]-y, p[0]-x) - yaw
        ang = math.atan2(math.sin(ang), math.cos(ang))
        if d > 12 or abs(ang) > 0.55: continue                      # fora da camera
        vis += 1
        achou = [dd for dd in o['deteccoes'] if dd['classe'] == classe]
        for f in FAIXAS:
            if f[0] <= d < f[1]: fx[f][0] += 1; fx[f][1] += bool(achou)
        if achou:
            acerto += 1; confs.append(max(a['conf'] for a in achou))
            zona += any(a['na_zona'] for a in achou)
            if st['img'] is not None: melhor = st['img']
        elif melhor is None and st['img'] is not None and vis > 5:
            melhor = st['img']
        for dd in o['deteccoes']:
            if dd['classe'] != classe:
                outros[dd['classe']] = outros.get(dd['classe'], 0) + 1
                # guarda 1 imagem de cada classe "errada", com a distancia do alvo, para ver o que foi
                if dd['classe'] not in img_outro and st['img'] is not None: img_outro[dd['classe']] = (st['img'], d)
    taxa = 100 * acerto / vis if vis else float('nan')
    linha = f"{titulo:28s} quadros na frente: {vis:3d} | detectado como {classe}: {acerto:3d} ({taxa:5.1f}%) | na zona: {zona:3d} | conf media: {np.mean(confs) if confs else 0:.2f} | outras classes: {outros}"
    linha += " | por distancia: " + ", ".join(f"{a}-{b} m: {h}/{v}" for (a, b), (v, h) in fx.items())
    print(linha, flush=True); resultado.append(linha)
    for c, (im, dist) in img_outro.items():
        a = np.frombuffer(im.data, np.uint8).reshape(im.height, im.width, 3)
        cv2.imwrite(os.path.join(SAIDA, f"yolo_{titulo.replace(' ', '_').replace(',', '_')}_viu_{c}_{dist:.0f}m.png"), a)
    if melhor is not None:
        a = np.frombuffer(melhor.data, np.uint8).reshape(melhor.height, melhor.width, 3)
        cv2.imwrite(os.path.join(SAIDA, f"yolo_{titulo.replace(' ', '_').replace(',', '_')}.png"), a)
open(os.path.join(SAIDA, "yolo_taxa_acerto.txt"), "w").write("\n".join(resultado) + "\n")
rclpy.shutdown()
