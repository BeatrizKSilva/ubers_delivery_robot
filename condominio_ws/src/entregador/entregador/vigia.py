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
Rodada 2: tambem grava resultados/diag/vigia_<data>.csv a cada 1 s, com a posicao do robo pela
odometria e pelo TF (map->base_footprint), o centro do mapa de custo local e a distancia do
plano global ao robo. Serve para testar a suspeita de que o mapa local "fica para tras" do robo.
"""
import math, os, time
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry, OccupancyGrid, Path
from std_msgs.msg import String
from tf2_ros import Buffer, TransformListener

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
        self.create_subscription(Twist, '/cmd_vel', self.cb_cmd, 10)
        self.create_subscription(Twist, '/cmd_vel_robo', self.cb_cmd_robo, 10)
        self.create_subscription(String, '/freio/estado', lambda m: setattr(self, 'freio', m.data), 10)
        self.tf = Buffer(); self.tfl = TransformListener(self.tf, self)
        self.t_plano = -1
        self.create_subscription(Path, '/plan', self.cb_plano, 1)
        # caminho que o CONTROLADOR (RPP) recebeu de fato (pode ser diferente do /plan se o BT nao repassar)
        self.plano_ctrl = None
        self.create_subscription(Path, '/received_global_plan', lambda m: setattr(self, 'plano_ctrl', m), 1)
        self.csv = open(os.path.join(PASTA, time.strftime('vigia_%Y%m%d_%H%M%S.csv')), 'w')
        self.csv.write('t,odom_x,odom_y,tf_x,tf_y,costmap_cx,costmap_cy,costmap_dist,plano_ini_dist,plano_min_dist,plano_idade,plano_ctrl_min_dist,vx_nav2,wz_nav2,freio\n')
        self.create_timer(1.0, self.checar)

    def cb_plano(self, m): self.plano, self.t_plano = m, self.agora()

    def medidas(self, t):
        # posicao pelo TF (o que o Nav2 usa) - pode diferir da odometria se algo estiver errado
        try:
            tr = self.tf.lookup_transform('map', 'base_footprint', rclpy.time.Time())
            tf_xy = (tr.transform.translation.x, tr.transform.translation.y)
        except Exception:
            tf_xy = (float('nan'), float('nan'))
        x, y = self.pose[:2]
        c = self.costmap
        if c is not None:
            cx = c.info.origin.position.x + c.info.width * c.info.resolution / 2
            cy = c.info.origin.position.y + c.info.height * c.info.resolution / 2
        else:
            cx = cy = float('nan')
        if self.plano is not None and self.plano.poses:
            pts = [(p.pose.position.x, p.pose.position.y) for p in self.plano.poses]
            ini = math.dist(pts[0], (x, y)); mn = min(math.dist(p, (x, y)) for p in pts)
        else:
            ini = mn = float('nan')
        self.ctrl_min = float('nan')
        if self.plano_ctrl is not None and self.plano_ctrl.poses:
            self.ctrl_min = min(math.dist((p.pose.position.x, p.pose.position.y), (x, y)) for p in self.plano_ctrl.poses)
        return tf_xy, (cx, cy), math.dist((cx, cy), (x, y)) if c is not None else float('nan'), ini, mn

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
        tf_xy, cc, cd, ini, mn = self.medidas(t)
        self.csv.write(f'{t:.1f},{self.pose[0]:.2f},{self.pose[1]:.2f},{tf_xy[0]:.2f},{tf_xy[1]:.2f},{cc[0]:.2f},{cc[1]:.2f},{cd:.2f},'
                       f'{ini:.2f},{mn:.2f},{t - self.t_plano:.1f},{self.ctrl_min:.2f},{self.cmd.linear.x:.2f},{self.cmd.angular.z:.2f},{self.freio}\n')
        self.csv.flush()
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
        tf_xy, cc, cd, ini, mn = self.medidas(t)
        txt += (f'TF map->base: ({tf_xy[0]:.2f}, {tf_xy[1]:.2f}) | centro do mapa local a {cd:.2f} m do robo\n'
                f'plano global: comeca a {ini:.2f} m do robo, ponto mais perto a {mn:.2f} m, recebido ha {t - self.t_plano:.1f} s\n'
                f'caminho do controlador (RPP): ponto mais perto a {self.ctrl_min:.2f} m\n')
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
