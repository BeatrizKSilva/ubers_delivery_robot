#!/usr/bin/env python3
"""gravador.py - grava, sem abrir janela, o que e preciso para o video do teste:
  - 2 imagens por segundo da camera anotada pelo YOLO (/deteccao/imagem), em JPG
    (com -p camera_crua:=true grava a camera crua, quando o detector nao esta rodando);
  - a trajetoria do robo (/odom) em trajetoria.csv (t, x, y), 5 vezes por segundo.
Uso: ros2 run entregador gravador --ros-args -p pasta:=/caminho/da/pasta"""
import os
import numpy as np
import cv2
import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from nav_msgs.msg import Odometry


class Gravador(Node):
    def __init__(self):
        super().__init__('gravador', parameter_overrides=[Parameter('use_sim_time', value=True)])
        self.pasta = self.declare_parameter('pasta', '/tmp/gravacao').value
        os.makedirs(os.path.join(self.pasta, 'quadros'), exist_ok=True)
        self.traj = open(os.path.join(self.pasta, 'trajetoria.csv'), 'w')
        self.traj.write('t,x,y\n')
        self.t_img = self.t_odom = -1.0
        self.anotada = False
        self.n = 0
        # so UMA assinatura de imagem (cada assinatura extra de imagem pesa no DDS): a anotada
        # pelo YOLO; com camera_crua:=true grava a camera sem o detector
        topico = '/camera/frontal/image_raw' if self.declare_parameter('camera_crua', False).value else '/deteccao/imagem'
        self.create_subscription(Image, topico, lambda m: self.salvar(m, True), qos_profile_sensor_data)
        self.create_subscription(Odometry, '/odom', self.cb_odom, 10)

    def agora(self):
        return self.get_clock().now().nanoseconds / 1e9

    def salvar(self, m, anotada):
        if anotada: self.anotada = True
        elif self.anotada: return                      # ja tem a imagem do YOLO: ignora a crua
        t = self.agora()
        if t - self.t_img < 0.5: return
        self.t_img = t
        a = np.frombuffer(m.data, np.uint8).reshape(m.height, m.width, -1)[:, :, :3]
        if m.encoding == 'rgb8': a = a[:, :, ::-1]
        a = np.ascontiguousarray(a)
        cv2.putText(a, f't={t:6.1f}s', (m.width - 120, m.height - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        cv2.imwrite(os.path.join(self.pasta, 'quadros', f'{self.n:05d}.jpg'), a, [cv2.IMWRITE_JPEG_QUALITY, 80])
        self.n += 1

    def cb_odom(self, m):
        t = self.agora()
        if t - self.t_odom < 0.2: return
        self.t_odom = t
        self.traj.write(f'{t:.2f},{m.pose.pose.position.x:.3f},{m.pose.pose.position.y:.3f}\n'); self.traj.flush()


def main():
    rclpy.init()
    rclpy.spin(Gravador())


if __name__ == '__main__':
    main()
