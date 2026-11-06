#!/usr/bin/env python3
"""teste_mundo.py - Etapa 3: com o robo em (-1, 6) olhando para oeste,
  1) mede se o LiDAR enxerga o pedestre_1 (que cruza x=-6 indo e voltando);
  2) salva fotos: vista de cima, vista em perspectiva e a camera do robo."""
import math, sys, time, subprocess, os
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan, Image
import numpy as np
SAIDA = sys.argv[1]

def sdf_camera(nome, w, h, fov):
    return f"""<?xml version='1.0'?><sdf version='1.6'><model name='{nome}'><static>true</static>
<link name='l'><sensor name='c' type='camera'><update_rate>2</update_rate>
<camera><horizontal_fov>{fov}</horizontal_fov><image><width>{w}</width><height>{h}</height></image>
<clip><near>0.5</near><far>300</far></clip></camera>
<plugin name='p' filename='libgazebo_ros_camera.so'><ros><namespace>{nome}</namespace></ros>
<camera_name>cam</camera_name></plugin></sensor></link></model></sdf>"""

def spawn(nome, x, y, z, pitch, yaw, w=1280, h=960, fov=1.3):
    p = f"/tmp/{nome}.sdf"; open(p, "w").write(sdf_camera(nome, w, h, fov))
    subprocess.run(["ros2", "run", "gazebo_ros", "spawn_entity.py", "-file", p, "-entity", nome,
                    "-x", str(x), "-y", str(y), "-z", str(z), "-P", str(pitch), "-Y", str(yaw)],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)

def salvar(msg, arq):
    a = np.frombuffer(msg.data, np.uint8).reshape(msg.height, msg.width, -1)[:, :, :3]
    try:
        import cv2; cv2.imwrite(arq, a[:, :, ::-1])
    except ImportError:
        from PIL import Image as Im; Im.fromarray(a).save(arq)

class T(Node):
    def __init__(self):
        super().__init__('teste_mundo', parameter_overrides=[rclpy.parameter.Parameter('use_sim_time', value=True)])
        self.frente, self.imgs = [], {}
        self.create_subscription(LaserScan, 'scan', self.cb, qos_profile_sensor_data)
        for t in ['camera/frontal/image_raw', 'cam_topo/cam/image_raw', 'cam_persp/cam/image_raw']:
            self.create_subscription(Image, t, lambda m, t=t: self.imgs.__setitem__(t, m), qos_profile_sensor_data)
    def cb(self, m):
        # raios da frente (+-12 graus). O robo olha para oeste; o pedestre cruza a 5 m.
        i0 = int(round((0 - m.angle_min) / m.angle_increment))
        k = int(math.radians(12) / m.angle_increment)
        r = [x for x in m.ranges[i0-k:i0+k+1] if math.isfinite(x)]
        self.frente.append(min(r) if r else float('inf'))

def main():
    rclpy.init(); n = T()
    t0 = time.time()
    while len(n.frente) < 300 and time.time() - t0 < 120:   # ~30 s de simulacao
        rclpy.spin_once(n, timeout_sec=0.1)
    viu = [d for d in n.frente if 3.5 < d < 6.5]
    longe = [d for d in n.frente if not (d < 12)]
    print(f"LiDAR: {len(n.frente)} varreduras; pedestre visto (3,5-6,5 m) em {len(viu)}; "
          f"frente livre em {len(longe)}; menor distancia {min(n.frente):.2f} m")
    print("PEDESTRE NO LIDAR:", "SIM" if len(viu) >= 5 else "NAO")
    spawn("cam_topo", 0, 29, 95, 1.5707, 1.5707)
    spawn("cam_persp", -2, -13, 9, 0.38, 1.5707)
    t0 = time.time()
    while len(n.imgs) < 3 and time.time() - t0 < 60: rclpy.spin_once(n, timeout_sec=0.1)
    for t, arq in [('cam_topo/cam/image_raw', 'mundo_topo.png'), ('cam_persp/cam/image_raw', 'mundo_perspectiva.png'),
                   ('camera/frontal/image_raw', 'camera_robo.png')]:
        if t in n.imgs: salvar(n.imgs[t], os.path.join(SAIDA, arq)); print("foto salva:", arq)
        else: print("SEM imagem de", t)
    rclpy.shutdown()

if __name__ == '__main__':
    main()
