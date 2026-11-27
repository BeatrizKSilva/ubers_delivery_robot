#!/usr/bin/env python3
"""
guarda_nav2.py - "cao de guarda" do Nav2 (Rodada 3).

Problema (diagnostico do vigia, 26/11): as vezes o mapa de custo LOCAL do Nav2 "congela": para de
acompanhar o robo, sem nenhuma mensagem de erro. O robo segue alguns metros, sai do mapa local, e a
partir dai o controlador falha sempre ("Resulting plan has 0 poses") e as manobras de recuperacao
tambem ("Pose Goes Off Grid"). O robo fica parado ate o tempo acabar. Aconteceu em 3 de 12 execucoes
mesmo trocando a camada 3D pela 2D (Rodada 2), entao a causa nao e a camada.

Rodada 3 (pedir RESET/STARTUP ao lifecycle_manager) NAO funcionou: o pedido nunca respondia,
o controlador estava travado por dentro. Rodada 4: este no so DETECTA e AVISA:
  - publica "CONGELOU" em /guarda/congelou (o script de entregas espera o Nav2 voltar);
  - cria o arquivo resultados/logs/nav2_congelou (o rodar_cenario.sh mata os processos do Nav2 e
    sobe tudo de novo: processo novo = sem travamento).
Deteccao (Rodada 5): o mapa local publica, a cada atualizacao, o contorno do robo onde ELE acha
que o robo esta (/local_costmap/published_footprint, mensagem pequena). Se esse contorno ficar a
mais de 1,0 m da posicao real (/odom) por 3 s, ou parar de chegar por 6 s, o mapa congelou.
(Antes lia o mapa inteiro, /local_costmap/costmap, mensagem grande e "confiavel": suspeita de que
assinantes extras de mensagens grandes ajudam a travar o Nav2 - ver diario de bordo.) Depois de um aviso, espera 60 s antes de vigiar de novo.
"""
import math, os
import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from nav_msgs.msg import Odometry
from geometry_msgs.msg import PolygonStamped
from std_msgs.msg import String

LIMITE_DIST = 1.0      # m entre o robo real e o robo 'do mapa local'
LIMITE_TEMPO = 3.0     # s seguidos acima do limite
SEM_MAPA = 6.0         # s sem receber o contorno do mapa local
ESPERA_DEPOIS = 25.0   # s sem checar depois de um aviso (o Nav2 volta em ~8 s; o congelamento costuma voltar rapido)


class Guarda(Node):
    def __init__(self):
        super().__init__('guarda_nav2', parameter_overrides=[Parameter('use_sim_time', value=True)])
        self.pose = None; self.centro = None; self.t_mapa = None; self.t_carimbo = 0.0
        self.t_ruim = None; self.t_pausa = -1e9; self.estado = 'ok'; self.reinicios = 0
        self.create_subscription(Odometry, '/odom', self.cb_odom, 10)
        self.create_subscription(PolygonStamped, '/local_costmap/published_footprint', self.cb_mapa, 10)
        self.pub = self.create_publisher(String, '/guarda/congelou', 10)
        self.sinal = os.path.join(os.environ.get('PROJ', '.'), 'resultados', 'logs', 'nav2_congelou')
        self.create_timer(0.5, self.checar)

    def agora(self): return self.get_clock().now().nanoseconds / 1e9

    def cb_odom(self, m): self.pose = (m.pose.pose.position.x, m.pose.pose.position.y)

    def cb_mapa(self, m):
        pts = m.polygon.points
        if not pts: return
        self.centro = (sum(p.x for p in pts) / len(pts), sum(p.y for p in pts) / len(pts))
        self.t_mapa = self.agora()
        # carimbo de tempo do contorno = carimbo da posicao (TF) que o mapa local usou. Se o TF que o
        # controlador recebe estiver "velho", este carimbo fica para tras do relogio (diagnostico)
        self.t_carimbo = m.header.stamp.sec + m.header.stamp.nanosec * 1e-9

    def checar(self):
        t = self.agora()
        if self.estado != 'ok' or self.pose is None or self.t_mapa is None: return
        if t - self.t_pausa < ESPERA_DEPOIS: return
        d = math.dist(self.pose, self.centro)
        ruim = d > LIMITE_DIST or t - self.t_mapa > SEM_MAPA
        if not ruim:
            self.t_ruim = None; return
        if self.t_ruim is None:
            self.t_ruim = t; return
        if t - self.t_ruim >= LIMITE_TEMPO:
            self.get_logger().warn(f'MAPA LOCAL CONGELADO: robo em ({self.pose[0]:.1f}, {self.pose[1]:.1f}), '
                                   f'robo do mapa local a {d:.1f} m do real, ultimo contorno recebido ha {t - self.t_mapa:.1f} s, '
                                   f'carimbo do contorno (TF usado) atrasado {t - self.t_carimbo:.1f} s -> avisando para reiniciar o Nav2')
            self.avisar()

    def avisar(self):
        self.reinicios += 1
        open(self.sinal, 'w').write('congelou\n')          # o rodar_cenario.sh ve e reinicia o Nav2
        self.pub.publish(String(data='CONGELOU'))           # o script de entregas espera o Nav2 voltar
        self.get_logger().info(f'aviso numero {self.reinicios} enviado')
        self.t_pausa = self.agora(); self.t_ruim = None; self.t_mapa = None

def main():
    rclpy.init()
    rclpy.spin(Guarda())


if __name__ == '__main__':
    main()
