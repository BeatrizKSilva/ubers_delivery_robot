#!/usr/bin/env python3
"""
guarda_nav2.py - "cao de guarda" do Nav2.

PROBLEMA (diagnostico das Rodadas 2 a 6): de vez em quando um processo do Nav2 para de receber
a posicao do robo (TF) e fica usando a ULTIMA que recebeu, sem nenhum erro.
  - no controlador (mapa de custo LOCAL): o mapa "fica para tras", o robo sai dele e o controlador
    falha ("Resulting plan has 0 poses");
  - no planejador (mapa de custo GLOBAL): os caminhos saem de onde o robo estava ha dezenas de
    segundos (vigia: "plano global comeca a 13-20 m do robo") e o robo fica parado.
Reiniciar o processo resolve (Rodada 4). A causa de fundo (recepcao de mensagens dentro do
processo) nao foi encontrada.

COMO DETECTA: cada mapa de custo publica, a cada atualizacao, o contorno do robo onde ELE acha
que o robo esta (published_footprint), com o carimbo de tempo da posicao (TF) que usou.
  - local : (atraso do carimbo > 2 s e contorno a mais de 0,5 m) ou contorno a mais de 1 m, por 1 s;
  - global: (atraso do carimbo > 4 s e contorno a mais de 0,5 m) ou contorno a mais de 1,5 m, por 2 s
            (o mapa global atualiza so 1 vez por segundo);
  - qualquer um: contorno parado de chegar por 8 s.
O QUE FAZ: publica "CONGELOU" em /guarda/congelou (o script de entregas espera o Nav2 voltar e
repete o destino) e cria resultados/logs/nav2_congelou (o rodar_cenario.sh mata e sobe o Nav2).
A cada 30 s escreve no log o atraso normal do TF (para conferir que os limites fazem sentido).
"""
import math, os
import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from nav_msgs.msg import Odometry
from geometry_msgs.msg import PolygonStamped
from std_msgs.msg import String

ESPERA_DEPOIS = 25.0   # s sem checar depois de um aviso (o Nav2 volta em ~8 s)
SEM_CONTORNO = 8.0     # s sem receber o contorno = congelado
DIST_MIN = 0.5         # m: com o TF atrasado, so reinicia se o robo ja andou isso desde a posicao usada
ATRASO_ABSURDO = 30.0  # s: TF tao velho que o Nav2 esta quebrado mesmo com o robo parado
# nome: (topico, atraso maximo do carimbo [s], distancia maxima [m], tempo ruim seguido [s])
MAPAS = {'local': ('/local_costmap/published_footprint', 2.0, 1.0, 1.0),
         'global': ('/global_costmap/published_footprint', 4.0, 1.5, 2.0)}


class Guarda(Node):
    def __init__(self):
        super().__init__('guarda_nav2', parameter_overrides=[Parameter('use_sim_time', value=True)])
        self.pose = None; self.t_pausa = -1e9; self.reinicios = 0
        self.m = {n: {'centro': None, 't_rec': None, 'carimbo': 0.0, 't_ruim': None, 'max_atraso': 0.0}
                  for n in MAPAS}
        self.create_subscription(Odometry, '/odom', self.cb_odom, 10)
        for n, (top, *_r) in MAPAS.items():
            self.create_subscription(PolygonStamped, top, lambda msg, n=n: self.cb_contorno(n, msg), 10)
        self.pub = self.create_publisher(String, '/guarda/congelou', 10)
        self.sinal = os.path.join(os.environ.get('PROJ', '.'), 'resultados', 'logs', 'nav2_congelou')
        self.create_timer(0.25, self.checar)
        self.create_timer(30.0, self.relatar)

    def agora(self): return self.get_clock().now().nanoseconds / 1e9

    def cb_odom(self, m): self.pose = (m.pose.pose.position.x, m.pose.pose.position.y)

    def cb_contorno(self, n, m):
        pts = m.polygon.points
        if not pts: return
        d = self.m[n]
        d['centro'] = (sum(p.x for p in pts) / len(pts), sum(p.y for p in pts) / len(pts))
        d['t_rec'] = self.agora()
        d['carimbo'] = m.header.stamp.sec + m.header.stamp.nanosec * 1e-9

    def relatar(self):
        t = self.agora()
        partes = []
        for n, d in self.m.items():
            if d['t_rec'] is not None:
                partes.append(f"{n}: atraso max {d['max_atraso']:.2f} s")
            d['max_atraso'] = 0.0
        if partes: self.get_logger().info('TF normal (ultimos 30 s) - ' + ' | '.join(partes))

    def checar(self):
        t = self.agora()
        if self.pose is None or t - self.t_pausa < ESPERA_DEPOIS: return
        for n, (top, max_atraso, max_dist, tempo) in MAPAS.items():
            d = self.m[n]
            if d['t_rec'] is None: continue                       # ainda nao chegou nenhum contorno
            atraso = t - d['carimbo']; dist = math.dist(self.pose, d['centro']); sem = t - d['t_rec']
            d['max_atraso'] = max(d['max_atraso'], atraso)
            # TF atrasado so importa se o robo andou desde entao (Rodada 7: com o robo parado, o
            # guarda reiniciava o Nav2 36 vezes seguidas sem necessidade - contorno a 0,0 m)
            ruim = (atraso > max_atraso and dist > DIST_MIN) or dist > max_dist or atraso > ATRASO_ABSURDO
            if sem > SEM_CONTORNO:
                ruim, tempo = True, 0.0
            if not ruim:
                d['t_ruim'] = None; continue
            if d['t_ruim'] is None: d['t_ruim'] = t
            if t - d['t_ruim'] >= tempo:
                self.get_logger().warn(
                    f'MAPA {n.upper()} CONGELADO: robo em ({self.pose[0]:.1f}, {self.pose[1]:.1f}), contorno a {dist:.1f} m, '
                    f'carimbo (TF usado) atrasado {atraso:.1f} s, ultimo contorno ha {sem:.1f} s -> avisando para reiniciar o Nav2')
                self.avisar(); return

    def avisar(self):
        self.reinicios += 1
        open(self.sinal, 'w').write('congelou\n')           # o rodar_cenario.sh ve e reinicia o Nav2
        self.pub.publish(String(data='CONGELOU'))            # o script de entregas espera o Nav2 voltar
        self.get_logger().info(f'aviso numero {self.reinicios} enviado')
        self.t_pausa = self.agora()
        for d in self.m.values():                            # recomeca do zero com o Nav2 novo
            d.update(centro=None, t_rec=None, carimbo=0.0, t_ruim=None, max_atraso=0.0)


def main():
    rclpy.init()
    rclpy.spin(Guarda())


if __name__ == '__main__':
    main()
