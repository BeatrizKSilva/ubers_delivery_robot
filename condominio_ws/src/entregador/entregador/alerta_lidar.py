#!/usr/bin/env python3
"""
alerta_lidar.py - "plano B" do detector: avisa quando ha um objeto NAO MAPEADO logo a frente.

Por que existe: o YOLO acerta 95-100% nas pessoas do Gazebo, mas 0% no cachorro (o modelo 3D
parece uma pelucia; o YOLO responde "bed"/"bird"). Entao, alem da camera, olhamos o LiDAR:
  1. pega os pontos do LiDAR numa "caixa" a frente do robo (0,45 a 2,5 m, 0,45 m para cada lado);
  2. leva cada ponto para o mapa (a odometria do Gazebo ja e a posicao no mundo = mapa);
  3. se o ponto cai numa celula LIVRE do mapa, e algo que nao existia quando o mapa foi feito
     (pessoa, animal, caixa nova...). Com 3 pontos ou mais: /deteccao/alerta_lidar = True.
Ele nao sabe O QUE e (pode ser uma caixa). Por isso o entregador pausa so 5 s por este alerta
(e 30 s quando o YOLO confirma pessoa/animal) e depois deixa o Nav2 desviar.
"""
import math
import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import qos_profile_sensor_data, QoSProfile, DurabilityPolicy, ReliabilityPolicy
from sensor_msgs.msg import LaserScan
from nav_msgs.msg import OccupancyGrid, Odometry
from std_msgs.msg import Bool

X_MIN, X_MAX, LADO = 0.45, 2.5, 0.45      # caixa a frente do robo (m)
MIN_PONTOS = 3


class AlertaLidar(Node):
    def __init__(self):
        super().__init__('alerta_lidar', parameter_overrides=[Parameter('use_sim_time', value=True)])
        self.mapa, self.pose = None, None
        qmapa = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL, reliability=ReliabilityPolicy.RELIABLE)
        self.create_subscription(OccupancyGrid, '/map', lambda m: setattr(self, 'mapa', m), qmapa)
        self.create_subscription(Odometry, '/odom', self.cb_odom, 10)
        self.create_subscription(LaserScan, '/scan', self.cb_scan, qos_profile_sensor_data)
        self.pub = self.create_publisher(Bool, '/deteccao/alerta_lidar', 10)
        self.ativo = False

    def cb_odom(self, m):
        q = m.pose.pose.orientation
        self.pose = (m.pose.pose.position.x, m.pose.pose.position.y,
                     math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z)))

    def livre_no_mapa(self, wx, wy):
        m = self.mapa
        i = int((wx - m.info.origin.position.x) / m.info.resolution)
        j = int((wy - m.info.origin.position.y) / m.info.resolution)
        if not (0 <= i < m.info.width and 0 <= j < m.info.height):
            return False
        # considera a vizinhanca (+-2 celulas = 10 cm): nao alarma na borda de uma parede mapeada
        for dj in range(-2, 3):
            for di in range(-2, 3):
                ii, jj = i + di, j + dj
                if 0 <= ii < m.info.width and 0 <= jj < m.info.height and m.data[jj * m.info.width + ii] != 0:
                    return False
        return True

    def cb_scan(self, s):
        if self.mapa is None or self.pose is None:
            return
        x, y, yaw = self.pose
        c, sn = math.cos(yaw), math.sin(yaw)
        n = 0
        for k, r in enumerate(s.ranges):
            if not math.isfinite(r):
                continue
            a = s.angle_min + k * s.angle_increment
            px, py = r * math.cos(a), r * math.sin(a)          # ponto no frame do robo
            if X_MIN <= px <= X_MAX and abs(py) <= LADO:
                if self.livre_no_mapa(x + c * px - sn * py, y + sn * px + c * py):
                    n += 1
        novo = n >= MIN_PONTOS
        if novo != self.ativo:
            self.get_logger().info(f'objeto nao mapeado a frente: {"SIM" if novo else "nao"} ({n} pontos)')
        self.ativo = novo
        self.pub.publish(Bool(data=novo))


def main():
    rclpy.init()
    rclpy.spin(AlertaLidar())


if __name__ == '__main__':
    main()
