# Robô de entregas no condomínio (ROS2 Humble + Gazebo Classic 11 + Nav2)

> Documento em construção. Ele cresce a cada etapa do projeto.

## Licença do modelo do robô (obrigatório citar)
This work is based on "Uber's delivery robot"
(https://sketchfab.com/3d-models/ubers-delivery-robot-8a31364eefb44b6db6be58fb8e5c737b)
by RoboticModels (https://sketchfab.com/RoboticModels) licensed under CC-BY-4.0
(http://creativecommons.org/licenses/by/4.0/).
Alterações feitas: conversão para COLLADA, escala para 0,79 m de comprimento, redução de polígonos
(99 mil para 61 mil triângulos) e cores lisas no lugar das texturas (a tela fica sem logotipo).

## Onde fica cada coisa
- **Código-fonte:** esta pasta do Windows, `C:\Users\beatr\Downloads\ubers_delivery_robot`, que no Ubuntu aparece como `/mnt/c/Users/beatr/Downloads/ubers_delivery_robot`.
- **Compilação:** `~/condominio_ws`, no disco do Ubuntu, porque compilar em `/mnt/c` é lento.
  O comando `compilar` (definido em `scripts/ambiente.sh`) lê o fonte daqui e compila lá.

```bash
source /mnt/c/Users/beatr/Downloads/ubers_delivery_robot/scripts/ambiente.sh
compilar
```

## Estrutura de pastas
```
modelos_baixados/ubers_delivery_robot/   modelo original do Sketchfab (glTF) + license.txt
ferramentas/converter_robo.py            converte glTF -> .dae (trimesh, sem Blender)
scripts/ambiente.sh                      carrega ROS + workspace + GPU; funções compilar/parar_sim/subir_sim
scripts/diagnostico.sh                   diagnóstico da Etapa 0 (só leitura)
scripts/ponte.sh                         ponte para o Claude executar comandos (Ctrl+C para parar)
condominio_ws/src/uber_robot_description robô: URDF, mesh, launch e teste
```

## O robô (Etapa 1), explicado de forma simples
- **Aparência e física são coisas separadas.** O mesh 3D da Uber é só "pele" (`<visual>`).
  Quem bate e rola de verdade são caixas, cilindros e esferas simples, que deixam a simulação leve e estável.
- **Tamanho:** 0,79 × 0,57 × 1,13 m. Foi escolhido porque o robô real da Serve Robotics (o que a Uber Eats usa) tem cerca de 0,79 × 0,64 × 1,05 m.
  Ficou um pouco maior que os 0,6 m do pedido original, para bater com o robô real.
- **Base diferencial:** 2 rodas motrizes no meio e 2 rodízios sem atrito na frente e atrás.
  Os rodízios ficam 4 mm acima do chão, para o peso ficar nas rodas e elas não patinarem. Esse problema apareceu nos testes.
- **Massa:** 45 kg no total, com o centro de massa baixo para não tombar. O robô real pesa cerca de 73 kg.
  Usamos menos para a física ficar mais estável.
- **Velocidade máxima** de cerca de 0,5 m/s. O limite fica no Nav2, na Etapa 4.
- **Sensores:**
  - LiDAR 2D de 360 amostras a 10 Hz, a 0,30 m do chão, numa "fresta" da colisão.
  - Câmera frontal de 640×480 a 10 Hz.
  - IMU a 50 Hz.
- **Por que o corpo superior está num link separado:** com tudo num link só, o LiDAR "via" o próprio robô
  quando ele inclinava 1,5° ao frear. Separar resolveu (testado).
- **Rodas:** as rodas do mesh não giram. Elas fazem parte do visual, e as rodas físicas são invisíveis.

### Teste do robô (sem janela)
```bash
source /mnt/c/Users/beatr/Downloads/ubers_delivery_robot/scripts/ambiente.sh
subir_sim /tmp/launch.log ros2 launch uber_robot_description robo_vazio.launch.py
ros2 run uber_robot_description teste_movimento.py     # deve terminar com "RESULTADO: PASSOU"
parar_sim
```
Para ver com janela: `ros2 launch uber_robot_description robo_vazio.launch.py gui:=true`

## Problemas comuns
| Problema | Causa | Solução |
|---|---|---|
| `gzserver ... exit code -11` ao iniciar | Falha intermitente do Gazebo 11 no WSL (cerca de 1 vez em 3) | A função `subir_sim` já tenta de novo até 3 vezes |
| Gazebo lento | O OpenGL estava usando a Intel ou a CPU | O `ambiente.sh` define `GALLIUM_DRIVER=d3d12` e `MESA_D3D12_DEFAULT_ADAPTER_NAME=NVIDIA` |
| `trimesh` dá erro de numpy | O numpy do sistema é antigo (1.21) | A venv `~/condominio_ws/.venv` usa numpy 1.26.4 |
