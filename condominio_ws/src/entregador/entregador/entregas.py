#!/usr/bin/env python3
"""
entregas.py - o "cerebro" do robo de entregas.

  ros2 run entregador entregas --pedidos cenario2.yaml

Passo a passo:
  1. Le o arquivo de pedidos (portaria, pontos de entrega das casas, lista de pedidos).
  2. Ordena as casas pelo VIZINHO MAIS PROXIMO: a partir de onde o robo esta, vai sempre
     para a casa ainda nao visitada mais perto. "Perto" = comprimento do caminho que o
     planejador do Nav2 calcula pelas ruas (se falhar, usa a distancia em linha reta).
  3. Para cada casa: navega ate a calcada em frente; se nao chegar, tenta mais 1 vez; se falhar
     de novo, pula a casa e registra no log.
  4. Chegou: faz aparecer uma caixa (o pacote) no chao, na frente da casa, e espera 3 s.
  5. No fim volta para a portaria e grava as metricas em resultados/*.csv.
  Durante o trajeto:
  - pessoa/animal a frente (YOLO) ou objeto nao mapeado (LiDAR): quem para o robo e o FREIO
    (entregador/freio.py), sem cancelar a rota do Nav2; aqui so registramos as paradas;
  - obstaculos fisicos sao desviados pelo proprio Nav2 (LiDAR + costmap);
  - "colisao" = algo a menos de 5 cm da borda do robo no LiDAR (o corpo nao tem colisao fisica).
  - se o mapa de custo local do Nav2 congelar, o guarda_nav2 avisa em /guarda/congelou e o
    rodar_cenario.sh reinicia os processos do Nav2; aqui esperamos o Nav2 voltar e repetimos o
    mesmo destino SEM gastar uma tentativa (Rodada 4).
"""
import argparse, csv, math, os, time, datetime
import yaml
import rclpy
from rclpy.parameter import Parameter
from rclpy.qos import qos_profile_sensor_data
from geometry_msgs.msg import PoseStamped, Pose
from sensor_msgs.msg import LaserScan
from nav_msgs.msg import Odometry
from std_msgs.msg import String
from gazebo_msgs.srv import SpawnEntity
from ament_index_python.packages import get_package_share_directory
from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult

ESPERA_ENTREGA = 3.0      # s parado na frente da casa
DIST_PACOTE = 1.6         # m: o pacote fica a 1,6 m do centro do robo, do lado da casa
TIMEOUT_NAV = 300.0       # s (simulados) por tentativa
MEIO_C, MEIO_L = 0.395, 0.285   # metade do comprimento/largura do robo (m)
PROJ = os.environ.get('PROJ', os.getcwd())

# pacote ESTATICO (nao e empurrado): o corpo do robo nao tem colisao, e um pacote solto
# acabava "dentro" do robo ao girar, e o Nav2 travava achando um obstaculo dentro dele (testado)
PACOTE_SDF = """<?xml version='1.0'?><sdf version='1.6'><model name='{n}'><static>true</static>
<link name='l'>
<collision name='c'><geometry><box><size>0.40 0.30 0.25</size></box></geometry></collision>
<visual name='v'><geometry><box><size>0.40 0.30 0.25</size></box></geometry>
<material><ambient>0.65 0.45 0.25 1</ambient><diffuse>0.65 0.45 0.25 1</diffuse></material></visual>
</link></model></sdf>"""
OBSTACULO_SDF = """<?xml version='1.0'?><sdf version='1.6'><model name='{n}'><static>true</static>
<link name='l'><collision name='c'><geometry><box><size>{s} {s} 0.8</size></box></geometry></collision>
<visual name='v'><geometry><box><size>{s} {s} 0.8</size></box></geometry>
<material><ambient>0.2 0.3 0.8 1</ambient><diffuse>0.2 0.3 0.8 1</diffuse></material></visual>
</link></model></sdf>"""


# linha central das ruas (anel): x=-14 e x=14 (y de 6 a 50), y=6 e y=50 (x de -14 a 14), entrada x=0
def ponto_na_rua(x, y):
    """Ponto mais proximo na linha central da rua: usado para 'desenroscar' o robo antes de tentar de novo."""
    cands = []
    for cx in (-14.0, 14.0):
        cands.append((cx, min(max(y, 6.0), 50.0)))
    for cy in (6.0, 50.0):
        cands.append((min(max(x, -14.0), 14.0), cy))
    cands.append((0.0, min(max(y, -6.0), 6.0)))
    return min(cands, key=lambda c: math.dist(c, (x, y)))


def pose_msg(nav, x, y, yaw):
    p = PoseStamped()
    p.header.frame_id = 'map'
    p.header.stamp = nav.get_clock().now().to_msg()
    p.pose.position.x, p.pose.position.y = float(x), float(y)
    p.pose.orientation.z, p.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
    return p


class Entregador:
    def __init__(self, arq_pedidos, localizacao='perfeita'):
        self.localizacao = localizacao
        self.cfg = yaml.safe_load(open(arq_pedidos))
        self.cenario = os.path.splitext(os.path.basename(arq_pedidos))[0]
        self.nav = BasicNavigator()
        self.nav.set_parameters([Parameter('use_sim_time', value=True)])
        self.colisoes, self._ult_colisao = 0, -99.0
        self.paradas = 0
        self.paradas_lidar = 0
        self.pose_robo = (0.0, 0.0)
        # as paradas sao feitas pelo FREIO (entregador/freio.py); aqui so registramos
        self.nav.create_subscription(String, '/freio/estado', self.cb_freio, 10)
        self.nav.create_subscription(Odometry, '/odom', lambda m: setattr(self, 'pose_robo', (m.pose.pose.position.x, m.pose.pose.position.y)), 10)
        self.nav.create_subscription(LaserScan, 'scan_raw', self.cb_scan, qos_profile_sensor_data)
        self.spawn_cli = self.nav.create_client(SpawnEntity, '/spawn_entity')
        self.congelou = False; self.reinicios_nav2 = 0
        self.nav.create_subscription(String, '/guarda/congelou', lambda m: setattr(self, 'congelou', True), 10)
        os.makedirs(f'{PROJ}/resultados/logs', exist_ok=True)
        carimbo = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        self.arq_log = open(f'{PROJ}/resultados/logs/entregas_{self.cenario}_{carimbo}.log', 'w')
        self.arq_csv = f'{PROJ}/resultados/entregas_{self.cenario}_{carimbo}.csv'
        self.linhas = []

    # ---------------------------------------------------------------- utilidades
    def log(self, txt):
        linha = f'[{self.agora():7.1f}s] {txt}'
        print(linha, flush=True)
        self.arq_log.write(linha + '\n'); self.arq_log.flush()

    def agora(self):
        return self.nav.get_clock().now().nanoseconds / 1e9

    def esperar(self, seg):
        fim = self.agora() + seg
        while self.agora() < fim:
            rclpy.spin_once(self.nav, timeout_sec=0.05)

    def cb_freio(self, m):
        p = m.data.split(':')
        if p[0] == 'FREIO':
            if p[1] == 'yolo':
                self.paradas += 1; self.log('PARADA: pessoa/animal a frente (camera/YOLO): freio acionado')
            else:
                self.paradas_lidar += 1; self.log('PARADA: objeto nao mapeado a frente (LiDAR): freio acionado')
        else:
            self.log(f'  freio solto apos {p[3]} s ' + ('(area livre)' if p[2] == 'livre' else '(limite de espera: o Nav2 desvia)'))

    def cb_scan(self, m):
        # menor folga entre a leitura e a borda do retangulo do robo
        folga, ang_min = 99.0, 0.0
        for i, r in enumerate(m.ranges):
            if not math.isfinite(r): continue
            a = m.angle_min + i * m.angle_increment
            c, s = abs(math.cos(a)), abs(math.sin(a))
            borda = min(MEIO_C / c if c > 1e-6 else 1e9, MEIO_L / s if s > 1e-6 else 1e9)
            if r - borda < folga: folga, ang_min = r - borda, a
        t = self.agora()
        if folga < 0.05 and t - self._ult_colisao > 3.0:      # conta 1 evento a cada 3 s no maximo
            self.colisoes += 1; self._ult_colisao = t
            n_perto = sum(1 for r in m.ranges if math.isfinite(r) and r < 0.8)
            self.log(f'COLISAO: obstaculo a {max(folga, 0)*100:.0f} cm da borda do robo, angulo {math.degrees(ang_min):.0f} graus, '
                     f'robo em ({self.pose_robo[0]:.1f}, {self.pose_robo[1]:.1f}), {n_perto} raios < 0,8 m')

    def spawn(self, nome, xml, x, y, z):
        if not self.spawn_cli.wait_for_service(timeout_sec=5.0):
            self.log('AVISO: /spawn_entity indisponivel'); return
        req = SpawnEntity.Request()
        req.name, req.xml, req.reference_frame = nome, xml, 'world'
        req.initial_pose = Pose(); req.initial_pose.position.x, req.initial_pose.position.y, req.initial_pose.position.z = x, y, z
        fut = self.spawn_cli.call_async(req)
        rclpy.spin_until_future_complete(self.nav, fut, timeout_sec=10.0)

    def distancia(self, a, b):
        """Comprimento do caminho planejado pelas ruas de a ate b (cai para linha reta se falhar)."""
        try:
            path = self.nav.getPath(pose_msg(self.nav, *a), pose_msg(self.nav, *b), use_start=True)
            if path and len(path.poses) > 1:
                pts = [(p.pose.position.x, p.pose.position.y) for p in path.poses]
                return sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
        except Exception:
            pass
        return math.dist(a[:2], b[:2])

    # ---------------------------------------------------------------- logica
    def ordenar(self, inicio, pedidos):
        """Vizinho mais proximo: sempre a casa restante mais perto de onde o robo estara."""
        casas = self.cfg['casas']
        restantes, ordem, atual, total = list(pedidos), [], inicio, 0.0
        while restantes:
            d = {n: self.distancia(atual, (casas[n]['x'], casas[n]['y'], casas[n]['yaw'])) for n in restantes}
            prox = min(d, key=d.get)
            self.log(f'  de {tuple(round(v, 1) for v in atual[:2])}: ' + ', '.join(f'casa {n}={d[n]:.0f} m' for n in sorted(d)) + f' -> casa {prox}')
            ordem.append(prox); total += d[prox]; restantes.remove(prox)
            atual = (casas[prox]['x'], casas[prox]['y'], casas[prox]['yaw'])
        return ordem, total

    def esperar_nav2_voltar(self):
        """O Nav2 esta sendo reiniciado (mapa congelou): espera o rodar_cenario.sh avisar que ele voltou.
        (Antes usava nav.waitUntilNav2Active(), que as vezes travava para sempre esperando a resposta
        de um no que tinha acabado de ser morto - Rodada 8.)"""
        self.reinicios_nav2 += 1
        self.log(f'  MAPA LOCAL CONGELOU: Nav2 sendo reiniciado (reinicio {self.reinicios_nav2}), esperando ele voltar')
        arq = f'{PROJ}/resultados/logs/nav2_voltou'
        def lido():
            try: return int(open(arq).read().strip() or 0)
            except Exception: return 0
        antes, t0 = lido(), self.agora()
        while lido() <= antes and self.agora() - t0 < 120.0:
            self.esperar(0.5)
        self.congelou = False
        self.esperar(3.0)                                          # deixa os mapas de custo encherem
        self.log('  Nav2 de volta: repetindo o mesmo destino' if lido() > antes else '  AVISO: o Nav2 nao avisou que voltou em 120 s; tentando assim mesmo')

    def desenroscar(self):
        """Vai para o meio da rua mais proxima (sem pausas) antes de tentar de novo."""
        rx, ry = self.pose_robo
        px, py = ponto_na_rua(rx, ry)
        self.log(f'  desenroscando: robo em ({rx:.1f}, {ry:.1f}), indo para o meio da rua ({px:.1f}, {py:.1f})')
        self.nav.clearAllCostmaps(); self.esperar(1.0)
        self.nav.goToPose(pose_msg(self.nav, px, py, math.atan2(py - ry, px - rx)))
        t0 = self.agora()
        while not self.nav.isTaskComplete() and self.agora() - t0 < 60:
            rclpy.spin_once(self.nav, timeout_sec=0.05)
            if self.congelou:                                      # Nav2 reiniciando: nao da para cancelar
                self.esperar_nav2_voltar(); return
        if not self.nav.isTaskComplete(): self.nav.cancelTask()

    def navegar(self, x, y, yaw, nome):
        """Uma tentativa de ir ate (x, y, yaw). Retorna True se chegou. Se o Nav2 for reiniciado no meio
        (mapa local congelou), espera ele voltar e repete o mesmo destino (ate 3 vezes) sem contar tentativa."""
        for _ in range(4):
            r = self._navegar_uma_vez(x, y, yaw, nome)
            if r is not None: return r
        return False

    def _navegar_uma_vez(self, x, y, yaw, nome):
        t0 = self.agora()
        self.nav.goToPose(pose_msg(self.nav, x, y, yaw))
        while True:
            rclpy.spin_once(self.nav, timeout_sec=0.05)
            if self.congelou:                       # o objetivo morreu junto com o Nav2: nao chamar cancelTask
                self.esperar_nav2_voltar(); return None
            if self.nav.isTaskComplete():
                return self.nav.getResult() == TaskResult.SUCCEEDED
            if self.agora() - t0 > TIMEOUT_NAV:
                self.nav.cancelTask(); self.log(f'  tempo esgotado indo para {nome}')
                return False

    def executar(self):
        cfg = self.cfg
        port = (cfg['portaria']['x'], cfg['portaria']['y'], cfg['portaria']['yaw'])
        pedidos = [n for n in cfg['pedidos'] if n in cfg['casas']]
        self.log(f'cenario {self.cenario}: {cfg.get("descricao", "")} | pedidos: {pedidos}')
        if self.localizacao == 'amcl':
            self.nav.setInitialPose(pose_msg(self.nav, *port))
            self.nav.waitUntilNav2Active()
        else:   # localizacao perfeita (map->odom fixo): nao ha AMCL para esperar
            self.nav.waitUntilNav2Active(localizer='map_server')   # espera o map_server (no lugar do AMCL)
        self.esperar(2.0)
        for i, o in enumerate(cfg.get('obstaculos_extras') or []):
            self.spawn(f'obstaculo_{i}', OBSTACULO_SDF.format(n=f'obstaculo_{i}', s=o['lado']), o['x'], o['y'], 0.4)
            self.log(f'obstaculo extra colocado em ({o["x"]}, {o["y"]})')
        ordem, dist = self.ordenar(port, pedidos)
        self.log(f'ordem (vizinho mais proximo): {ordem} | ~{dist:.0f} m ate a ultima casa')
        t_ini = self.agora()
        for k, n in enumerate(ordem, 1):
            c = cfg['casas'][n]
            t0, status, tent = self.agora(), 'PULADA', 0
            for tent in (1, 2):
                self.log(f'[{k}/{len(ordem)}] indo para a casa {n} (tentativa {tent})')
                if self.navegar(c['x'], c['y'], c['yaw'], f'casa {n}'):
                    status = 'ENTREGUE'; break
                self.log(f'  nao chegou na casa {n}')
                self.desenroscar()
            if status == 'ENTREGUE':
                px, py = c['x'] + DIST_PACOTE * math.cos(c['yaw']), c['y'] + DIST_PACOTE * math.sin(c['yaw'])
                self.spawn(f'pacote_casa_{n}', PACOTE_SDF.format(n=f'pacote_casa_{n}'), px, py, 0.125)
                self.log(f'  pacote deixado na frente da casa {n}; esperando {ESPERA_ENTREGA:.0f} s')
                self.esperar(ESPERA_ENTREGA)
            else:
                self.log(f'  casa {n} PULADA apos 2 tentativas (registrado)')
            self.linhas.append({'cenario': self.cenario, 'ordem': k, 'casa': n, 'status': status,
                                'tentativas': tent, 'tempo_s': round(self.agora() - t0, 1)})
        self.log('voltando para a portaria')
        volta = False
        for tent in (1, 2, 3):
            if self.navegar(*port, 'portaria'):
                volta = True; break
            # o Nav2 as vezes nao "fecha" o objetivo (giro final), mas o robo ja esta la (testado:
            # parou a 0,2-1,3 m da portaria). A menos de 1 m conta como chegou.
            if math.dist(self.pose_robo, port[:2]) < 1.0:
                self.log(f'  ja esta a {math.dist(self.pose_robo, port[:2]):.1f} m da portaria: considerado chegou')
                volta = True; break
            self.log(f'  nao chegou na portaria (tentativa {tent})')
            self.desenroscar()
        total = self.agora() - t_ini
        ok = sum(1 for l in self.linhas if l['status'] == 'ENTREGUE')
        self.log(f'FIM: {ok}/{len(ordem)} entregues, voltou a portaria: {volta}, colisoes: {self.colisoes}, '
                 f'paradas por pessoa/animal (YOLO): {self.paradas}, paradas por objeto nao mapeado (LiDAR): {self.paradas_lidar}, '
                 f'reinicios do Nav2: {self.reinicios_nav2}, tempo total: {total:.0f} s')
        with open(self.arq_csv, 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(self.linhas[0].keys()) if self.linhas else ['cenario'])
            w.writeheader(); w.writerows(self.linhas)
        resumo = f'{PROJ}/resultados/resumo.csv'
        novo = not os.path.exists(resumo)
        with open(resumo, 'a', newline='') as f:
            w = csv.writer(f)
            if novo: w.writerow(['data', 'cenario', 'pedidos', 'entregues', 'puladas', 'voltou_portaria',
                                 'colisoes', 'paradas_pessoa_animal', 'paradas_lidar', 'tempo_total_s'])
            w.writerow([datetime.datetime.now().isoformat(timespec='seconds'), self.cenario, len(ordem), ok,
                        len(ordem) - ok, volta, self.colisoes, self.paradas, self.paradas_lidar, round(total, 1)])
        return ok == len(ordem) and volta


def main():
    ap = argparse.ArgumentParser(description='Robo de entregas do condominio')
    ap.add_argument('--pedidos', default='pedidos.yaml',
                    help='arquivo de pedidos (caminho, ou nome dentro de entregador/config)')
    ap.add_argument('--localizacao', default='perfeita', choices=['perfeita', 'amcl'])
    args, _ = ap.parse_known_args()
    arq = args.pedidos
    if not os.path.exists(arq):
        arq = os.path.join(get_package_share_directory('entregador'), 'config', arq)
    rclpy.init()
    e = Entregador(arq, args.localizacao)
    try:
        ok = e.executar()
    finally:
        e.arq_log.close()
    print('RESULTADO:', 'SUCESSO' if ok else 'INCOMPLETO')
    rclpy.shutdown()


if __name__ == '__main__':
    main()
