#!/usr/bin/env python3
"""
detector.py - deteccao de objetos com YOLOv8 nano na camera frontal do robo.

Roda com o Python da venv do YOLO (ver scripts/rodar_cenario.sh):
  ~/condominio_ws/.venv_yolo/bin/python -m entregador.detector

Assina:  /camera/frontal/image_raw
Publica: /deteccao/imagem   imagem com as caixas desenhadas (e a zona a frente em amarelo)
         /deteccao/objetos  JSON com todas as deteccoes (classe, confianca, caixa, se esta na zona)
         /deteccao/alerta   True quando ha PESSOA, CACHORRO ou GATO na zona a frente
"Zona a frente" = faixa central da imagem (40% da largura) e objeto PERTO: a caixa ocupa mais
de 60% da altura da imagem (cerca de 2,5 m ou menos).
Bicicleta e carro sao detectados e registrados, mas nao pausam o robo (o Nav2 desvia).
GPU (CUDA) se o PyTorch enxergar; senao CPU.
"""
import json, os, time
import numpy as np
import cv2
import torch
import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from std_msgs.msg import Bool, String
from ultralytics import YOLO

# Classes do COCO usadas. Gato, cachorro, cavalo, ovelha e vaca viram "animal": num condominio, quando
# o YOLO diz "cavalo" e quase certamente o cachorro (teste com o Labrador: de lado a 5 m ele
# respondeu "horse" em 81 de 86 imagens).
CLASSES = {0: 'pessoa', 1: 'bicicleta', 2: 'carro', 15: 'animal', 16: 'animal', 17: 'animal', 18: 'animal', 19: 'animal'}
PAUSAM = {'pessoa', 'animal'}
# "perto" = altura da caixa / altura da imagem acima disto (cerca de 2,5 m ou menos com esta camera).
# O cachorro (0,7 m) e bem mais baixo que uma pessoa (1,8 m), entao o limite dele e menor.
ALTURA_PERTO = {'pessoa': 0.60, 'animal': 0.25}
PESOS = os.path.expanduser('~/condominio_ws/modelos_yolo/yolov8n.pt')


def img_para_np(m):
    """sensor_msgs/Image (rgb8 ou bgr8) -> matriz BGR do OpenCV (sem cv_bridge)."""
    a = np.frombuffer(m.data, np.uint8).reshape(m.height, m.width, -1)[:, :, :3]
    return a[:, :, ::-1].copy() if m.encoding == 'rgb8' else a.copy()


def np_para_img(a, cabecalho):
    m = Image(); m.header = cabecalho
    m.height, m.width = a.shape[:2]; m.encoding = 'bgr8'; m.step = a.shape[1] * 3
    m.data = a.tobytes()
    return m


class Detector(Node):
    def __init__(self):
        super().__init__('detector_yolo', parameter_overrides=[Parameter('use_sim_time', value=True)])
        self.declare_parameter('confianca', 0.35)
        self.declare_parameter('hz', 5.0)                 # quantas imagens por segundo processar
        self.declare_parameter('todas_classes', False)    # diagnostico: publica tambem as outras 75 classes do COCO
        self.gpu = torch.cuda.is_available()
        self.dev = 0 if self.gpu else 'cpu'
        self.tam = 320                                   # a camera e 320x240
        self.modelo = YOLO(PESOS)
        self.get_logger().info(f'YOLOv8n carregado em {"GPU (CUDA)" if self.gpu else "CPU"}, imgsz={self.tam}')
        self.pub_img = self.create_publisher(Image, '/deteccao/imagem', qos_profile_sensor_data)
        self.pub_obj = self.create_publisher(String, '/deteccao/objetos', 10)
        self.pub_alerta = self.create_publisher(Bool, '/deteccao/alerta', 10)
        self.create_subscription(Image, '/camera/frontal/image_raw', self.cb, qos_profile_sensor_data)
        self.ultima, self.ultimo_alerta = 0.0, -99.0
        self.tempos = []

    def cb(self, msg):
        agora = time.time()
        if agora - self.ultima < 1.0 / self.get_parameter('hz').value:
            return                                         # pula quadros para nao pesar
        self.ultima = agora
        img = img_para_np(msg)
        h, w = img.shape[:2]
        t0 = time.time()
        r = self.modelo.predict(img, imgsz=self.tam, conf=self.get_parameter('confianca').value,
                                classes=None if self.get_parameter('todas_classes').value else list(CLASSES), device=self.dev, verbose=False)[0]
        self.tempos.append(time.time() - t0)
        zx0, zx1 = int(0.30 * w), int(0.70 * w)
        cv2.rectangle(img, (zx0, 0), (zx1, h - 1), (0, 220, 255), 1)          # faixa central (zona a frente)
        dets, alerta = [], False
        for b in r.boxes:
            c = CLASSES.get(int(b.cls), self.modelo.names[int(b.cls)]); conf = float(b.conf)
            nome_coco = self.modelo.names[int(b.cls)]
            x0, y0, x1, y1 = [int(v) for v in b.xyxy[0].tolist()]
            cx = (x0 + x1) / 2
            # "perto" = a pessoa/animal ocupa mais de 60% da altura da imagem (~2,5 m ou menos
            # com esta camera). Antes valia ate ~5 m e o robo ficava parado esperando pedestres
            # que iam e voltavam longe dele (testado: 64 paradas sem chegar)
            perto = (y1 - y0) > ALTURA_PERTO.get(c, 0.60) * h
            na_zona = zx0 <= cx <= zx1 and perto
            if na_zona and c in PAUSAM:
                alerta = True
            cor = (0, 0, 255) if na_zona else (0, 200, 0)
            cv2.rectangle(img, (x0, y0), (x1, y1), cor, 2)
            cv2.putText(img, f'{c} {conf:.2f}' if c != 'animal' else f'animal ({nome_coco}) {conf:.2f}', (x0, max(12, y0 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, cor, 1)
            dets.append({'classe': c, 'coco': nome_coco, 'conf': round(conf, 3), 'caixa': [x0, y0, x1, y1], 'na_zona': na_zona})
        if alerta:
            self.ultimo_alerta = agora
        ativo = agora - self.ultimo_alerta < 0.6            # segura o alerta 0,6 s (evita piscar)
        if ativo:
            cv2.putText(img, 'PARAR: pessoa/animal a frente', (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        self.pub_alerta.publish(Bool(data=ativo))
        self.pub_obj.publish(String(data=json.dumps({'t': msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9,
                                                     'deteccoes': dets, 'alerta': ativo})))
        self.pub_img.publish(np_para_img(img, msg.header))
        if len(self.tempos) == 50:
            self.get_logger().info(f'tempo medio por imagem: {1000 * sum(self.tempos) / 50:.0f} ms')
            self.tempos = []


def main():
    rclpy.init()
    rclpy.spin(Detector())


if __name__ == '__main__':
    main()
