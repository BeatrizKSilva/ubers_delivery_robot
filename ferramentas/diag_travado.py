#!/usr/bin/env python3
"""Diagnostico: robo em (-8, 46) olhando para o norte anda devagar; registra a pose real
(gazebo) a cada 0,5 s, a menor leitura do LiDAR e salva a imagem da camera."""
import math, sys, time, rclpy, numpy as np
from rclpy.qos import qos_profile_sensor_data
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan, Image
rclpy.init(); n = rclpy.create_node('diag', parameter_overrides=[rclpy.parameter.Parameter('use_sim_time', value=True)])
st = {}
n.create_subscription(Odometry, 'odom', lambda m: st.__setitem__('o', m), 10)
n.create_subscription(LaserScan, 'scan_raw', lambda m: st.__setitem__('s', m), qos_profile_sensor_data)
n.create_subscription(Image, 'camera/frontal/image_raw', lambda m: st.__setitem__('i', m), qos_profile_sensor_data)
pub = n.create_publisher(Twist, 'cmd_vel', 10)
t0 = time.time(); tl = 0
while time.time() - t0 < 40:
    tw = Twist(); tw.linear.x = 0.3; pub.publish(tw); rclpy.spin_once(n, timeout_sec=0.05)
    if time.time() - tl > 2 and 'o' in st:
        tl = time.time(); p = st['o'].pose.pose.position; q = st['o'].pose.pose.orientation
        pit = math.asin(max(-1, min(1, 2*(q.w*q.y-q.z*q.x))))
        s = st.get('s'); mn = min([r for r in s.ranges if math.isfinite(r)], default=99) if s else -1
        print(f"t={time.time()-t0:4.1f} odom x={p.x:.2f} y={p.y:.2f} z={p.z:.3f} pitch={math.degrees(pit):.1f} lidar_min={mn:.2f}", flush=True)
pub.publish(Twist())
if 'i' in st:
    m = st['i']; a = np.frombuffer(m.data, np.uint8).reshape(m.height, m.width, -1)[:, :, :3]
    import cv2; cv2.imwrite(sys.argv[1], a[:, :, ::-1]); print("imagem salva")
