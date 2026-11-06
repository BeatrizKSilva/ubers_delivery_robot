#!/usr/bin/env python3
"""explorar_mapa.py - dirige o robo sozinho pelas ruas do condominio para o SLAM gerar o mapa.
Nao usa Nav2 (ainda nao ha mapa): segue uma lista de pontos com um controle simples
  - se o robo esta virado errado (> 0,4 rad), gira parado;
  - senao anda a 0,4 m/s corrigindo a direcao (proporcional ao erro).
Os pontos estao em coordenadas do MUNDO. O plugin diff_drive publica a odometria ja nas
coordenadas do mundo (odometry_source = world), entao odom = mundo (testado: nasce em (0,-6) e
a odometria marca (0,-6)). Uma versao anterior somava (0,-6) e errava a rota em 6 m."""
import math, time, rclpy, rclpy.clock
from rclpy.node import Node
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry

INICIO = (0.0, 0.0)   # odom = mundo
ROTA = [(0, -1), (-3, 6), (-14, 6), (-14, 28), (-14, 50), (0, 50), (14, 50), (14, 28),
        (14, 6), (4, 6), (2, 2), (0, -1), (0, -9), (-6, -9), (0, -6)]   # (6,-9) removido: o porteiro fica em (5,-9.5)

class Explorador(Node):
    def __init__(self):
        super().__init__('explorador', parameter_overrides=[rclpy.parameter.Parameter('use_sim_time', value=True)])
        self.pub = self.create_publisher(Twist, 'cmd_vel', 10)
        self.pose = None
        self.create_subscription(Odometry, 'odom', self.cb_odom, 10)
        self.i = 0
        self.create_timer(0.05, self.passo)
        self.fim = False
        self.t_odom = None; self.t_log = 0.0
        self.create_timer(1.0, self.vigiar, clock=rclpy.clock.Clock())   # relogio do PC
        self.ultima_msg = time.time()
    def vigiar(self):
        # sem /odom ha mais de 10 s (relogio do PC) = o Gazebo caiu: desiste em vez de esperar para sempre
        if time.time() - self.ultima_msg > 10:
            print('ERRO: /odom parou (o Gazebo caiu?)'); self.fim = True
        elif self.pose and time.time() - self.t_log > 15:
            self.t_log = time.time(); print(f'pose ({self.pose[0]:.1f}, {self.pose[1]:.1f}) indo para o ponto {self.i+1}', flush=True)
    def cb_odom(self, m):
        self.ultima_msg = time.time()
        q = m.pose.pose.orientation
        yaw = math.atan2(2*(q.w*q.z+q.x*q.y), 1-2*(q.y*q.y+q.z*q.z))
        self.pose = (m.pose.pose.position.x + INICIO[0], m.pose.pose.position.y + INICIO[1], yaw)
    def passo(self):
        if self.pose is None or self.fim: return
        x, y, yaw = self.pose
        alvo = ROTA[self.i]
        dx, dy = alvo[0]-x, alvo[1]-y
        # travado (sem chegar 0,5 m mais perto em 30 s): pula o ponto em vez de ficar parado para sempre
        d = math.hypot(dx, dy)
        agora = self.get_clock().now().nanoseconds / 1e9
        if not hasattr(self, 'melhor') or self.melhor[0] != self.i: self.melhor = [self.i, d, agora]
        if d < self.melhor[1] - 0.5: self.melhor[1:] = [d, agora]
        if agora - self.melhor[2] > 30:
            print(f'ponto {self.i+1} {alvo} PULADO (travado em ({x:.1f}, {y:.1f}))', flush=True)
            self.melhor[2] = agora; self.i += 1
            if self.i == len(ROTA): self.pub.publish(Twist()); self.fim = True
            return
        if math.hypot(dx, dy) < 0.3:
            print(f"ponto {self.i+1}/{len(ROTA)} {alvo} ok", flush=True)
            self.i += 1
            if self.i == len(ROTA):
                self.pub.publish(Twist()); self.fim = True
            return
        err = math.atan2(math.sin(math.atan2(dy, dx)-yaw), math.cos(math.atan2(dy, dx)-yaw))
        t = Twist()
        if abs(err) > 0.4: t.angular.z = 0.6 if err > 0 else -0.6
        else: t.linear.x = 0.4; t.angular.z = 1.5*err
        self.pub.publish(t)

def main():
    rclpy.init(); n = Explorador()
    while rclpy.ok() and not n.fim: rclpy.spin_once(n, timeout_sec=0.1)
    print("ROTA COMPLETA")

if __name__ == '__main__':
    main()
