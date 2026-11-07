#!/usr/bin/env python3
"""
freio.py - "freio de seguranca" entre o Nav2 e as rodas.

  Nav2 --(/cmd_vel)--> freio --(/cmd_vel_robo)--> base diferencial do robo (Gazebo)

O Nav2 continua com a rota ativa; o freio so segura a velocidade em ZERO quando:
  - o YOLO avisa pessoa/animal a frente (/deteccao/alerta): espera a area liberar
    (livre por 1,5 s), no maximo 30 s; se continuar bloqueado, solta por 10 s para o Nav2 desviar;
  - o LiDAR avisa objeto NAO mapeado a frente (/deteccao/alerta_lidar): espera ate 5 s
    (pode ser so uma caixa) e depois solta por 10 s.
Antes, a pausa era feita cancelando e reenviando a rota; nos testes o robo ficou preso num
ciclo de "para/retoma" perto de um pedestre e nao andava (testado).
Cao de guarda: o plugin de rodas do Gazebo repete o ULTIMO comando para sempre. Se o Nav2
parar de mandar /cmd_vel por mais de 0,5 s, o freio manda velocidade zero (num teste o robo
saiu em linha reta pela praca ate o muro por causa de um comando "esquecido").
Publica /freio/estado (texto) para o entregador registrar as paradas.
"""
import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from geometry_msgs.msg import Twist
from std_msgs.msg import Bool, String

LIMITE = {'yolo': 30.0, 'lidar': 5.0}
CAO_DE_GUARDA = 0.5  # s sem /cmd_vel -> manda zero
SOLTA = 10.0          # s sem frear depois de esperar o limite
LIVRE = 1.5           # s de area livre para soltar o freio


class Freio(Node):
    def __init__(self):
        super().__init__('freio', parameter_overrides=[Parameter('use_sim_time', value=True)])
        self.alerta = {'yolo': False, 'lidar': False}
        self.create_subscription(Bool, '/deteccao/alerta', lambda m: self.alerta.__setitem__('yolo', m.data), 10)
        self.create_subscription(Bool, '/deteccao/alerta_lidar', lambda m: self.alerta.__setitem__('lidar', m.data), 10)
        self.create_subscription(Twist, '/cmd_vel', self.cb_cmd, 10)
        self.pub = self.create_publisher(Twist, '/cmd_vel_robo', 10)
        self.pub_estado = self.create_publisher(String, '/freio/estado', 10)
        self.freando = None          # None ou 'yolo'/'lidar'
        self.inicio = 0.0
        self.livre_desde = None
        self.solto_ate = 0.0
        self.ultimo_cmd = 0.0
        self.parado_pelo_cao = True
        self.create_timer(0.1, self.vigiar)

    def agora(self):
        return self.get_clock().now().nanoseconds / 1e9

    def estado(self, txt):
        self.get_logger().info(txt)
        self.pub_estado.publish(String(data=txt))

    def vigiar(self):
        t = self.agora()
        if t - self.ultimo_cmd > CAO_DE_GUARDA and not self.parado_pelo_cao:
            self.pub.publish(Twist()); self.parado_pelo_cao = True
        if self.freando is None:
            if t < self.solto_ate:
                return
            motivo = 'yolo' if self.alerta['yolo'] else 'lidar' if self.alerta['lidar'] else None
            if motivo:
                self.freando, self.inicio, self.livre_desde = motivo, t, None
                self.pub.publish(Twist())
                self.estado(f'FREIO:{motivo}')
            return
        bloqueado = self.alerta['yolo'] or self.alerta['lidar']
        if not bloqueado:
            self.livre_desde = self.livre_desde or t
            if t - self.livre_desde > LIVRE:
                self.estado(f'SOLTO:{self.freando}:livre:{t - self.inicio:.1f}')
                self.freando = None
                self.solto_ate = t + 2.0      # pequena folga para o robo sair do lugar
        else:
            self.livre_desde = None
            if t - self.inicio > LIMITE[self.freando]:
                self.estado(f'SOLTO:{self.freando}:limite:{t - self.inicio:.1f}')
                self.freando = None
                self.solto_ate = t + SOLTA

    def cb_cmd(self, m):
        self.ultimo_cmd = self.agora(); self.parado_pelo_cao = False
        self.pub.publish(Twist() if self.freando else m)


def main():
    rclpy.init()
    rclpy.spin(Freio())


if __name__ == '__main__':
    main()
