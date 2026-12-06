#!/usr/bin/env python3
"""figurantes.py - SO PARA O VIDEO de apresentacao (nao e usado nos testes do relatorio).
Faz uma pessoa "sair" na frente do robo na rua oeste (ida) e um cachorro cruzar na frente dele
na rua leste (volta): o modelo aparece ~2,3 m a frente do robo e some depois de alguns segundos.
Assim o encontro com pessoa e cachorro acontece sempre no video, e o freio (YOLO) aparece."""
import math, os
import rclpy
from rclpy.node import Node
from nav_msgs.msg import Odometry
from gazebo_msgs.srv import SpawnEntity, DeleteEntity
from ament_index_python.packages import get_package_share_directory

MOD = os.path.join(get_package_share_directory('condominio_mundo'), 'models')
DUR = 7.0  # s (tempo de simulacao) que o figurante fica na frente do robo

class Figurantes(Node):
    def __init__(self):
        super().__init__('figurantes')
        self.set_parameters([rclpy.parameter.Parameter('use_sim_time', value=True)])
        self.spawn = self.create_client(SpawnEntity, '/spawn_entity')
        self.delete = self.create_client(DeleteEntity, '/delete_entity')
        self.create_subscription(Odometry, '/odom', self.cb, 10)
        self.feito = {'pessoa': False, 'cachorro': False}
        self.ativo = None; self.t_ativo = 0.0; self.t0 = None

    def cb(self, m):
        p = m.pose.pose.position; q = m.pose.pose.orientation
        yaw = math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))
        t = self.get_clock().now().nanoseconds / 1e9
        v = m.twist.twist.linear.x
        if self.ativo and t - self.t_ativo > DUR:
            self.delete.call_async(DeleteEntity.Request(name=self.ativo))
            self.get_logger().info(f'{self.ativo} saiu de cena (t={t:.1f})'); self.ativo = None
        if self.ativo or v < 0.25:
            return
        # pessoa: rua oeste, na ida (indo para o norte)
        if not self.feito['pessoa'] and p.x < -9 and 8 < p.y < 22 and math.sin(yaw) > 0.5:
            self.por('pessoa', 'standing_person', p, yaw, yaw + math.pi, t)
        # cachorro: rua leste, na volta (indo para o sul)
        elif self.feito['pessoa'] and not self.feito['cachorro'] and p.x > 10 and 12 < p.y < 38 and math.sin(yaw) < -0.5:
            self.por('cachorro', 'labrador', p, yaw, yaw + math.pi / 2, t)

    def por(self, tipo, modelo, p, yaw, yaw_mod, t):
        nome = 'figurante_' + tipo
        req = SpawnEntity.Request(name=nome, xml=open(os.path.join(MOD, modelo, 'model.sdf')).read(), reference_frame='world')
        d = 2.3
        req.initial_pose.position.x = p.x + d * math.cos(yaw); req.initial_pose.position.y = p.y + d * math.sin(yaw)
        req.initial_pose.orientation.z = math.sin(yaw_mod / 2); req.initial_pose.orientation.w = math.cos(yaw_mod / 2)
        self.spawn.call_async(req)
        self.feito[tipo] = True; self.ativo = nome; self.t_ativo = t
        self.get_logger().info(f'{nome} entrou na frente do robo em ({req.initial_pose.position.x:.1f}, {req.initial_pose.position.y:.1f}) t={t:.1f}')

def main():
    rclpy.init(); n = Figurantes(); rclpy.spin(n)

if __name__ == '__main__':
    main()
