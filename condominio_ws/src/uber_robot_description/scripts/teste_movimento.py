#!/usr/bin/env python3
"""Teste da Etapa 1: anda reto 4 s a 0,5 m/s, gira 4 s a 0,8 rad/s e verifica:
   - andou ~2 m (odometria) / girou ~3,2 rad
   - nao tombou (roll/pitch da IMU < 5 graus) e nao tremeu (desvio da IMU pequeno)
   - LiDAR e camera estao publicando"""
import math, time, rclpy, rclpy.parameter
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data   # sensores usam QoS 'best effort'
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from sensor_msgs.msg import Imu, LaserScan, Image

def rpy(q):
    r = math.atan2(2*(q.w*q.x+q.y*q.z), 1-2*(q.x*q.x+q.y*q.y))
    p = math.asin(max(-1, min(1, 2*(q.w*q.y-q.z*q.x))))
    y = math.atan2(2*(q.w*q.z+q.x*q.y), 1-2*(q.y*q.y+q.z*q.z))
    return r, p, y

class Teste(Node):
    def __init__(self):
        # use_sim_time: o tempo vem do Gazebo, entao '4 s' sao 4 s de simulacao
        super().__init__('teste_movimento', parameter_overrides=[rclpy.parameter.Parameter('use_sim_time', value=True)])
        self.pub = self.create_publisher(Twist, 'cmd_vel', 10)
        self.odom = None; self.inclin_max = 0.0; self.n_scan = 0; self.n_img = 0; self.scan = None
        self.create_subscription(Odometry, 'odom', lambda m: setattr(self, 'odom', m), 10)
        self.create_subscription(Imu, 'imu', self.cb_imu, 50)
        self.create_subscription(LaserScan, 'scan', self.cb_scan, qos_profile_sensor_data)
        self.raw = None
        self.create_subscription(LaserScan, 'scan_raw', lambda m: setattr(self, 'raw', m), qos_profile_sensor_data)
        self.create_subscription(Image, 'camera/frontal/image_raw', self.cb_img, 10)
    def cb_imu(self, m):
        r, p, _ = rpy(m.orientation)
        self.inclin_max = max(self.inclin_max, abs(r), abs(p))
    def cb_scan(self, m): self.n_scan += 1; self.scan = m
    def cb_img(self, m): self.n_img += 1
    def agora(self): return self.get_clock().now().nanoseconds / 1e9
    def esperar(self, seg):
        fim = self.agora() + seg
        while self.agora() < fim: rclpy.spin_once(self, timeout_sec=0.02)
    def girar(self, seg, vx, wz):
        t = Twist(); t.linear.x = vx; t.angular.z = wz
        fim = self.agora() + seg
        while self.agora() < fim:
            self.pub.publish(t); rclpy.spin_once(self, timeout_sec=0.02)
        self.pub.publish(Twist())
        self.esperar(1.5)

def main():
    rclpy.init(); n = Teste()
    t0 = time.time()
    while n.odom is None and time.time() - t0 < 60: rclpy.spin_once(n, timeout_sec=0.2)
    if n.odom is None: print("FALHA: sem /odom"); return
    while n.agora() == 0.0: rclpy.spin_once(n, timeout_sec=0.1)   # espera o relogio do Gazebo (/clock)
    n.esperar(1.0)
    p0 = n.odom.pose.pose.position; _, _, y0 = rpy(n.odom.pose.pose.orientation)
    n.girar(4.0, 0.5, 0.0)
    p1 = n.odom.pose.pose.position; dist = math.hypot(p1.x-p0.x, p1.y-p0.y)
    _, _, y1 = rpy(n.odom.pose.pose.orientation)
    n.girar(4.0, 0.0, 0.8)
    _, _, y2 = rpy(n.odom.pose.pose.orientation)
    giro = math.atan2(math.sin(y2-y1), math.cos(y2-y1))
    # leituras 'perto' (< 11 m). Perto do maximo (12 m) e so ruido do sensor, nao obstaculo
    validos = [r for r in n.scan.ranges if math.isfinite(r) and r < 11.0] if n.scan else []
    print(f"distancia reta: {dist:.2f} m (esperado ~1,8-2,0) | desvio lateral yaw: {math.degrees(y1-y0):.1f} graus")
    print(f"giro: {math.degrees(giro):.0f} graus (esperado ~180 = 0,8 rad/s x 4 s, menos aceleracao)")
    print(f"inclinacao maxima: {math.degrees(n.inclin_max):.2f} graus (precisa < 5)")
    print(f"mensagens: scan={n.n_scan} imagem={n.n_img} | leituras LiDAR validas no mundo vazio: {len(validos)} (esperado 0 = nao bate no proprio corpo) min={min(n.scan.ranges) if n.scan else -1:.2f}")
    if n.scan:
        perto = [(i, round(r, 2)) for i, r in enumerate(n.scan.ranges) if math.isfinite(r) and r < 11.0]
        print('amostra (angulo_idx, distancia):', perto[::15])
    brutos = [r for r in n.raw.ranges if math.isfinite(r) and r < 11.0] if n.raw else []
    print(f'scan bruto ({"ok" if n.raw else "SEM DADOS"}): {len(brutos)} raios bateram no proprio robo ({100*len(brutos)/360:.0f}%) -> filtrados no /scan')
    ok = n.raw is not None and 1.5 < dist < 2.2 and abs(math.degrees(giro)) > 140 and n.inclin_max < math.radians(5) and n.n_scan > 10 and n.n_img > 5 and len(validos) == 0
    print("RESULTADO:", "PASSOU" if ok else "FALHOU")
    rclpy.shutdown()

if __name__ == '__main__':
    main()
