#!/usr/bin/env python3
"""teste_nav.py - Etapa 4: Nav2 leva o robo da portaria ate a casa 1 e volta.
Mede: sucesso, tempo (simulado) e a menor distancia do LiDAR (para ver se raspou em algo)."""
import math, time, rclpy
from rclpy.qos import qos_profile_sensor_data
from geometry_msgs.msg import PoseStamped
from sensor_msgs.msg import LaserScan
from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult

def pose(nav, x, y, yaw):
    p = PoseStamped(); p.header.frame_id = 'map'; p.header.stamp = nav.get_clock().now().to_msg()
    p.pose.position.x, p.pose.position.y = float(x), float(y)
    p.pose.orientation.z, p.pose.orientation.w = math.sin(yaw/2), math.cos(yaw/2)
    return p

def main():
    rclpy.init()
    nav = BasicNavigator()
    menor = [99.0]
    def cb(m):
        v = [r for r in m.ranges if math.isfinite(r)]
        if v: menor[0] = min(menor[0], min(v))
    nav.create_subscription(LaserScan, 'scan', cb, qos_profile_sensor_data)
    nav.setInitialPose(pose(nav, 0.0, -6.0, math.pi/2))
    nav.waitUntilNav2Active()
    for nome, alvo in [("casa 1", (-18.0, 11.0, math.pi)), ("portaria", (0.0, -6.0, math.pi/2))]:
        menor[0] = 99.0
        t0 = nav.get_clock().now().nanoseconds / 1e9
        nav.goToPose(pose(nav, *alvo))
        while not nav.isTaskComplete():
            rclpy.spin_once(nav, timeout_sec=0.2)
            if nav.get_clock().now().nanoseconds / 1e9 - t0 > 240: nav.cancelTask()
        r = nav.getResult()
        dt = nav.get_clock().now().nanoseconds / 1e9 - t0
        print(f"{nome}: {'CHEGOU' if r == TaskResult.SUCCEEDED else 'FALHOU ' + str(r)} em {dt:.0f} s simulados; "
              f"obstaculo mais proximo no LiDAR: {menor[0]:.2f} m")
    rclpy.shutdown()

if __name__ == '__main__':
    main()
