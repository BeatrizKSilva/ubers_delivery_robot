#!/usr/bin/env python3
"""
vigia.py - DIAGNOSTICO de travamento (Etapa 7). Nao controla nada, so observa.

Quando o robo fica 25 s sem andar 0,3 m, salva em resultados/diag/:
  travamento_<t>.png : mapa de custo LOCAL do Nav2 em volta do robo + contorno do robo
                       + plano global (/plan) + texto com os ultimos comandos
  travamento_<t>.txt : os mesmos numeros em texto
Com isso da para separar 3 causas:
  (a) Nav2 manda velocidade ~0 (planejador/controlador travado ou mapa de custo "sujo");
  (b) o freio esta segurando (alerta do YOLO/LiDAR);
  (c) o Nav2 manda andar, o freio repassa, mas o robo nao se move (preso fisicamente).
"""
import math, os, time
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry, OccupancyGrid, Path
from std_msgs.msg import String

PASTA = os.path.join(os.environ.get('PROJ', '.'), 'resultados', 'diag')


class Vigia(Node):
    def __init__(self):
        super().__init__('vigia', parameter_overrides=[Parameter('use_sim_time', value=True)])
        os.makedirs(PASTA, exist_ok=True)
        self.pose = None; self.costmap = None; self.plano = None
        self.cmd = Twist(); self.cmd_robo = Twist(); self.t_cmd = -1; self.t_cmd_robo = -1
        self.freio = 'nenhum'; self.ref = None; self.t_ref = None; self.ultimo_diag = -999
        self.create_subscription(Odometry, '/odom', self.cb_odom, 10)
        self.create_subscription(OccupancyGrid, '/local_costmap/costmap', lambda m: setattr(self, 'costmap', m), 1)
        self.create_subscription(Path, '/plan', lambda m: setattr(self, 'plano', m), 1)
        self.create_subscription(Twist, '/cmd_vel', self.cb_cmd, 10)
        self.create_subscription(Twist, '/cmd_vel_robo', self.cb_cmd_robo, 10)
        self.create_subscription(String, '/freio/estado', lambda m: setattr(self, 'freio', m.data), 10)
        self.create_timer(1.0, self.checar)

    def agora(self): return self.get_clock().now().nanoseconds / 1e9
    def cb_cmd(self, m): self.cmd, self.t_cmd = m, self.agora()
    def cb_cmd_robo(self, m): self.cmd_robo, self.t_cmd_robo = m, self.agora()

    def cb_odom(self, m):
        q = m.pose.pose.orientation
        self.pose = (m.pose.pose.position.x, m.pose.pose.position.y,
                     math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z)))

    def checar(self):
        if self.pose is None: return
        t = self.agora()
        if self.ref is None or math.dist(self.pose[:2], self.ref) > 0.3:
            self.ref, self.t_ref = self.pose[:2], t
            return
        # parado ha 25 s, e alguem ainda manda comandos (=> ha uma tarefa ativa)
        if t - self.t_ref > 25 and t - self.t_cmd < 3 and t - self.ultimo_diag > 60:
            self.ultimo_diag = t
            self.salvar(t)

    def salvar(self, t):
        import matplotlib; matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        x, y, yaw = self.pose
        txt = (f't={t:.1f}s  robo=({x:.2f}, {y:.2f}, {math.degrees(yaw):.0f} graus)  parado ha {t - self.t_ref:.0f} s\n'
               f'Nav2 /cmd_vel: vx={self.cmd.linear.x:.2f} wz={self.cmd.angular.z:.2f} (ha {t - self.t_cmd:.1f} s)\n'
               f'rodas /cmd_vel_robo: vx={self.cmd_robo.linear.x:.2f} wz={self.cmd_robo.angular.z:.2f} (ha {t - self.t_cmd_robo:.1f} s)\n'
               f'freio: {self.freio}\n')
        # diagnostico automatico
        if abs(self.cmd.linear.x) < 0.02 and abs(self.cmd.angular.z) < 0.05:
            txt += 'DIAGNOSTICO: (a) o Nav2 esta mandando velocidade ~0\n'
        elif abs(self.cmd_robo.linear.x) < 0.02 and abs(self.cmd_robo.angular.z) < 0.05:
            txt += 'DIAGNOSTICO: (b) o Nav2 manda andar mas o FREIO segura\n'
        else:
            txt += 'DIAGNOSTICO: (c) comando chega nas rodas mas o robo nao anda (preso fisicamente?)\n'
        base = os.path.join(PASTA, f'travamento_{int(t)}')
        open(base + '.txt', 'w').write(txt)
        fig, ax = plt.subplots(figsize=(6, 6))
        c = self.costmap
        if c is not None:
            a = np.array(c.data, dtype=np.int16).reshape(c.info.height, c.info.width)
            a = np.where(a < 0, 50, a)
            ox, oy, r = c.info.origin.position.x, c.info.origin.position.y, c.info.resolution
            ax.imshow(a, origin='lower', cmap='magma_r', vmin=0, vmax=100,
                      extent=[ox, ox + c.info.width * r, oy, oy + c.info.height * r])
        # contorno do robo (0,84 x 0,62)
        cs, sn = math.cos(yaw), math.sin(yaw)
        cant = [(0.42, 0.31), (0.42, -0.31), (-0.42, -0.31), (-0.42, 0.31), (0.42, 0.31)]
        ax.plot([x + cs * px - sn * py for px, py in cant], [y + sn * px + cs * py for px, py in cant], 'c-', lw=2)
        ax.arrow(x, y, 0.6 * cs, 0.6 * sn, head_width=0.15, color='c')
        if self.plano is not None and self.plano.poses:
            ax.plot([p.pose.position.x for p in self.plano.poses], [p.pose.position.y for p in self.plano.poses], 'g-', lw=1.5)
        ax.set_xlim(x - 3.5, x + 3.5); ax.set_ylim(y - 3.5, y + 3.5)
        ax.set_title(txt, fontsize=7, loc='left')
        fig.savefig(base + '.png', dpi=90, bbox_inches='tight'); plt.close(fig)
        self.get_logger().info('travamento registrado: ' + base)


def main():
    rclpy.init()
    rclpy.spin(Vigia())


if __name__ == '__main__':
    main()
