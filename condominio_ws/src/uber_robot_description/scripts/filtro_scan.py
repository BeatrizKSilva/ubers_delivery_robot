#!/usr/bin/env python3
"""filtro_scan.py - remove do LiDAR as leituras que caem DENTRO do proprio robo.

Por que existe: no Gazebo Classic (fisica ODE) o LiDAR deste robo as vezes "ve" o proprio
corpo depois que ele anda (0 a ~3% dos raios, varia a cada execucao; testado). Robos reais
fazem o mesmo filtro (ex.: laser_filters/LaserScanBoxFilter).
Regra: para cada raio, calcula a distancia ate a borda do retangulo do robo (+ margem).
Se a leitura for menor ou igual a isso, e o proprio robo -> vira 'inf' (nada).
Entrada: /scan_raw   Saida: /scan (usado pelo Nav2 e pelo SLAM)
"""
import math
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan

class FiltroScan(Node):
    def __init__(self):
        super().__init__('filtro_scan')
        self.declare_parameter('meio_comprimento', 0.395)   # 0,79 m / 2
        self.declare_parameter('meia_largura', 0.285)       # 0,57 m / 2
        self.declare_parameter('margem', -0.02)   # so o que esta DENTRO do corpo (com 5 cm escondia obstaculos encostados no robo - Etapa 7)
        self.cache = None                                   # distancias-limite por raio
        self.pub = self.create_publisher(LaserScan, 'scan', qos_profile_sensor_data)
        self.create_subscription(LaserScan, 'scan_raw', self.cb, qos_profile_sensor_data)
        self.removidos = 0

    def limites(self, msg):
        a = self.get_parameter('meio_comprimento').value + self.get_parameter('margem').value
        b = self.get_parameter('meia_largura').value + self.get_parameter('margem').value
        lim = []
        for i in range(len(msg.ranges)):
            ang = msg.angle_min + i * msg.angle_increment
            c, s = abs(math.cos(ang)), abs(math.sin(ang))
            # distancia do centro ate a borda do retangulo nessa direcao
            lim.append(min(a / c if c > 1e-6 else 1e9, b / s if s > 1e-6 else 1e9))
        return lim

    def cb(self, msg):
        if self.cache is None or len(self.cache) != len(msg.ranges):
            self.cache = self.limites(msg)
        r = list(msg.ranges)
        for i, d in enumerate(r):
            if d <= self.cache[i]:
                r[i] = float('inf'); self.removidos += 1
        msg.ranges = r
        self.pub.publish(msg)

def main():
    rclpy.init(); rclpy.spin(FiltroScan())

if __name__ == '__main__':
    main()
