# Robô de entregas no condomínio (estilo Uber Eats)

Simulação em **ROS 2 Humble + Gazebo Classic 11 + Nav2** de um robô de entregas, com o modelo visual
"Uber's delivery robot". Ele sai da portaria, lê os pedidos, visita só as casas com entrega (na ordem
do vizinho mais próximo), deixa um pacote na frente de cada uma, espera 3 s e volta.
No caminho, desvia de obstáculos e para quando o YOLO vê uma pessoa perto.

> O histórico completo de cada decisão e de cada problema está em `ferramentas/README_diario_de_bordo.md`.

---

## 1. Resultado honesto (leia antes de apresentar)

| O que funciona bem | O que ainda não é perfeito |
|---|---|
| Mundo do condomínio completo: 8 casas, ruas, adereços, 2 pedestres andando e um Labrador passeando | Um processo do Nav2 às vezes **para de receber a posição do robô** (seção 8). O `guarda_nav2` percebe e reinicia o Nav2 em ~8 s; a causa de fundo não foi encontrada |
| **Última bateria (Rodada 7, 12 execuções): 40 de 42 entregas (95%) e 11 de 12 execuções perfeitas** (antes das melhorias: 53%) | Com 3 execuções por cenário, as porcentagens podem variar uns 10 pontos de uma bateria para outra |
| Ordem por vizinho mais próximo, pacote no Gazebo, nova tentativa e log | O YOLO não reconhece o cachorro vindo de frente e de longe (vira "pessoa"); de lado a 3 m acerta 82% (seção 10) |
| YOLOv8n na GPU: **100% de acerto nas pessoas**; o robô freia para pessoa ou animal perto | A localização é "perfeita" (transform fixo). O AMCL fica disponível como opção, mas perdia o robô |
| Testes sem janela, com métricas em CSV, vídeo e trajeto gerados automaticamente | |

**Para apresentar:** use o cenário 3 ou o 2, que já completaram, e mostre também o vídeo gravado
(`resultados/testes/.../video_camera.mp4` e `trajeto.png`), que comprova uma execução bem-sucedida.

---

## 2. Instalação (já feita neste PC)
- Ubuntu 22.04 no WSL2, ROS 2 Humble, Gazebo 11, Nav2, SLAM Toolbox e TurtleBot3, que já estavam instalados.
- Instalados durante o projeto, com `sudo apt`: `xvfb ffmpeg mesa-utils python3-rosdep python3-venv ros-humble-rmw-cyclonedds-cpp`.
- Duas venvs Python, para não mexer no Python do sistema:
  - `~/condominio_ws/.venv`: conversão do modelo, geração do mundo e gráficos (trimesh, pycollada, numpy 1.26, matplotlib).
  - `~/condominio_ws/.venv_yolo`: `ultralytics` 8.3.40. Ela reaproveita o PyTorch com CUDA que já existe em `~/.local`.
- **Sempre, antes de qualquer comando:**
  ```bash
  source /mnt/c/Users/beatr/Downloads/ubers_delivery_robot/scripts/ambiente.sh
  compilar          # só depois de mudar algum arquivo
  ```
  O `ambiente.sh` carrega o ROS, o workspace, a GPU NVIDIA para o Gazebo e a configuração de rede (seção 9).

## 3. Como rodar
| Para quê | Comando |
|---|---|
| **Apresentação** (Gazebo + RViz com janela) | `bash $PROJ/scripts/apresentacao.sh cenario3.yaml` (Ctrl+C fecha tudo) |
| Um cenário sem janela | `bash $PROJ/scripts/rodar_cenario.sh cenario2.yaml` |
| Bateria de testes, com vídeo e métricas | `bash $PROJ/scripts/run_teste.sh 2` (2 repetições dos 4 cenários) ou `bash $PROJ/scripts/run_teste.sh 1 cenario3` |
| Só o mundo, com janela | `ros2 launch condominio_mundo simulacao.launch.py gui:=true` |
| Teste do robô sozinho | `subir_sim /tmp/l.log ros2 launch uber_robot_description robo_vazio.launch.py` e depois `ros2 run uber_robot_description teste_movimento.py` |

**Cenários** (`condominio_ws/src/entregador/config/`):

| Arquivo | O que faz |
|---|---|
| `cenario1.yaml` | Casa 3 |
| `cenario2.yaml` | Casas 1, 5 e 7 |
| `cenario3.yaml` | Todas as 8 casas |
| `cenario4.yaml` | Casas 2 e 6, com 2 caixas azuis no caminho; passa pelo pedestre e pelo cachorro |

**Trocar os pedidos:** edite `pedidos: [1, 5, 7]` no arquivo do cenário (ou em `pedidos.yaml`) e rode `compilar`.

**Onde ficam os resultados:**
- `resultados/resumo.csv`: uma linha por execução.
- `resultados/entregas_<cenario>_<data>.csv`: detalhes por casa.
- `resultados/testes/<data>/<cenario>_<n>/`: vídeo, gif, trajeto, recursos e log.

## 4. Estrutura de pastas
```
modelos_baixados/          originais: robô (Sketchfab), modelos do Fuel, plugin de colisão dos actors
ferramentas/               scripts de preparo: converter_robo, preparar_modelos, gerar_mundo, gerar_cenarios,
                           configurar_nav, ajustar_mapa, areas_proibidas, teste_yolo, gerar_video ...
scripts/                   ambiente.sh, rodar_cenario.sh, run_teste.sh, apresentacao.sh, ponte.sh, configs de DDS
condominio_ws/src/
  uber_robot_description/  robô: URDF/xacro, mesh, launch, filtro_scan, teste_movimento, explorar_mapa
  condominio_mundo/        mundo, modelos, mapa, parâmetros do Nav2/SLAM, launches, plugin de colisão dos actors
  entregador/              entregas (lógica), detector (YOLO), alerta_lidar, freio, gravador, vigia, guarda_nav2
resultados/                planta, mapa, fotos, CSVs, vídeos e logs
```

## 5. Como funciona (para explicar na apresentação)
1. **O robô** (`uber_robot.urdf.xacro`): a "pele" 3D da Uber é só aparência, e a física usa formas simples.
   - Base diferencial: 2 rodas motrizes e 2 rodízios.
   - Sensores: LiDAR 360° (10 Hz), câmera 320×240 (10 Hz) e IMU.
   - Velocidade máxima de 0,5 m/s.
2. **O mundo** (`gerar_mundo.py`): uma "planta" em Python gera o `.world`, as coordenadas das casas e o desenho da planta.
3. **O mapa:** o robô percorre as ruas sozinho com o SLAM Toolbox (`explorar_mapa.py`), e o mapa é salvo.
   Depois, `areas_proibidas.py` deixa livre só rua, calçada e portaria.
4. **O Nav2** planeja e segue o caminho, desviando do que o LiDAR vê. Ele usa o contorno real do robô (0,84 × 0,62 m).
5. **O entregador** (`entregas.py`):
   1. Ordena as casas pelo **vizinho mais próximo**, usando a distância pelas ruas calculada pelo Nav2.
   2. Navega até cada casa; se falhar, tenta mais uma vez e, se falhar de novo, pula a casa.
   3. Faz aparecer o pacote, espera 3 s e, no fim, volta à portaria.
   4. Grava as métricas.
6. **A detecção:**
   - `detector.py` (YOLOv8n) marca as pessoas na imagem e avisa quando há uma **perto e à frente** (menos de cerca de 2,5 m).
   - `alerta_lidar.py` avisa quando há um objeto à frente que não estava no mapa.
   - `freio.py` fica entre o Nav2 e as rodas e segura a velocidade em zero: até a pessoa sair (no máximo 30 s) ou por 5 s, no caso de objeto desconhecido.
     Ele também zera a velocidade se o Nav2 parar de mandar comandos (o "cão de guarda").

## 6. Licenças dos modelos
- **Robô:** This work is based on "Uber's delivery robot"
  (https://sketchfab.com/3d-models/ubers-delivery-robot-8a31364eefb44b6db6be58fb8e5c737b) by RoboticModels
  (https://sketchfab.com/RoboticModels) licensed under CC-BY-4.0 (http://creativecommons.org/licenses/by/4.0/).
  Alterações: convertido para COLLADA, escalado para 0,79 m, polígonos reduzidos e cores lisas.
- **Gazebo Fuel (OpenRobotics), CC0:** House 1/2/3, Oak tree, Pine Tree, Lamp Post, Fire hydrant, Mailbox, Postbox, Construction Cone, FoodCourtBenchLong, Stop Sign e Standing person.
- **CC-BY 4.0:** TrashBin (Open Robotics), fence (athackst), Security Booth (kevinhalim9) e Dog (Google, Google Scanned Objects; não é mais usado).
- **Cachorro:** This work is based on "Labrador Dog" (https://sketchfab.com/3d-models/labrador-dog-1f56cfbab07e4fe49b5d9e521c82073a) by kenchoo (https://sketchfab.com/kenchoo) licensed under CC-BY-4.0 (http://creativecommons.org/licenses/by/4.0/). Alterações: convertido para OBJ, escala de 0,70 m de altura, textura de 1024 px. Ele anda pelo plugin `PasseioPlugin` (do projeto); as pernas não mexem.
- **Outros:**
  - Plugin `ActorCollisionsPlugin`: exemplo oficial do gazebo-classic, Apache 2.0.
  - Pesos `yolov8n.pt`: Ultralytics, AGPL-3.0.
  - Animação `walk.dae`: vem com o Gazebo 11.

## 7. Decisões e simplificações (o que um avaliador vai perguntar)
| Decisão | Por quê |
|---|---|
| Corpo do robô **com** colisão, numa categoria (0x02) que o LiDAR ignora (`MascaraColisaoPlugin`) | Sem colisão, o robô "entrava" em caixas e pacotes e ficava preso; com uma colisão comum, o LiDAR via o próprio corpo. |
| Controlador **Regulated Pure Pursuit** no lugar do DWB | Com o corpo com colisão, o DWB não achava folga para manobrar; o RPP segue o caminho e reduz a velocidade perto de obstáculos (Rodada 1: 53% → 74%). |
| Mapa de custo local 2D (`ObstacleLayer`) | O LiDAR é 2D; a camada 3D (voxel) era mais pesada e não acrescentava nada. |
| Rodas publicando a 30 Hz (antes 100 Hz) e TF das rodas só uma vez | Eram ~400 mensagens de posição por segundo, sem necessidade. |
| `guarda_nav2` + reinício do Nav2 por processo | Ver seção 8. Pedir o reinício ao próprio Nav2 (lifecycle) não funcionava: o pedido ficava sem resposta. |
| Localização "perfeita" (map→odom fixo) | No Gazebo a odometria já é a posição exata, e o AMCL às vezes parava de atualizar. Num robô real, o AMCL seria obrigatório (`LOC=amcl`). |
| Câmera de 320×240 | Com 640×480, o PC ficava sobrecarregado (carga 11, simulação até 4 vezes mais lenta), e o YOLO continuou com 100% nas pessoas. |
| Só rua, calçada e portaria são navegáveis | O robô cortava caminho pela praça e pelos jardins e acabava preso em árvores e varandas. |
| Pedestres esperam 25 s na calçada | Andando sem parar, eles bloqueavam a única saída o tempo todo. |
| Robô para só para pessoa perto (menos de cerca de 2,5 m) | Parando para uma pessoa a 5 m, o robô quase não andava. |

## 8. Diagnóstico das falhas e melhorias (Etapa 7, rodadas de 26 a 28/11)
Método: **uma mudança por rodada**, 12 execuções por rodada (4 cenários × 3), comparando com a rodada anterior.
O `vigia.py` grava um CSV por execução (`resultados/diag/vigia_*.csv`) e uma imagem a cada travamento.

| Rodada | Mudança | Entregas | Execuções perfeitas |
|---|---|---|---|
| base | versão de 07/11 | 16/30 (53%) | 2/8 |
| 1 | corpo com colisão + controlador Regulated Pure Pursuit | 31/42 (74%) | 6/12 |
| 2 | mapa de custo local 2D | 34/42 (81%) | 6/12 |
| 3 | guarda pedindo reinício ao Nav2 (lifecycle) | cancelada: o pedido nunca respondia e o robô ficava 50 min parado | – |
| 5 | guarda reinicia os **processos** do Nav2 | 33/42 (79%) | 6/12 |
| 6 | menos mensagens de TF (rodas a 30 Hz) | 40/42 (95%) | 9/12 |
| 7 | guarda vigia também o mapa global (planejador) | **40/42 (95%)** | **11/12** |
| 8 | recuperação mais robusta (ver abaixo); teste só do cenário 4, ×3 | 5/6 | 2/3, com 6 a 10 reinícios do Nav2 por execução |

(A rodada 4 testou o reinício por processo e encontrou um bug: o `pkill` matava também o filtro `grep` do script de entregas. Corrigido.)

**O problema principal ("mapa local congelado"):** de vez em quando, um processo do Nav2 (o controlador ou o
planejador) **para de receber a posição do robô (TF)** e continua usando a última, sem nenhuma mensagem de erro.
- No controlador, o mapa de custo local fica para trás; o robô sai dele e o Nav2 falha com `Resulting plan has 0 poses`.
- No planejador, os caminhos saem de onde o robô estava 20–40 s antes, e o robô não consegue voltar à portaria.
- Como foi provado: o mapa de custo publica o contorno do robô com o carimbo de tempo da posição que usou. No
  congelamento, o carimbo para enquanto as mensagens continuam chegando.
- O que **não** era a causa (testado): a camada 3D do mapa (Rodada 2), assinantes extras do mapa inteiro (Rodada 5),
  o excesso de mensagens de TF (Rodada 6).
- Contorno: `guarda_nav2.py` vigia os contornos do mapa local e do global. Se a posição usada estiver atrasada
  e o robô já tiver andado mais de 0,5 m, ele avisa; o `rodar_cenario.sh` mata e sobe o Nav2 de novo (~8 s) e o
  `entregas.py` repete o mesmo destino sem gastar tentativa. Tudo fica em `resultados/logs/guarda.log` e `nav2_reinicios.log`.
- Rodada 8 (ajustes da recuperação): o `entregas.py` espera o aviso do `rodar_cenario.sh` (arquivo
  `resultados/logs/nav2_voltou`) em vez de `waitUntilNav2Active()`, que às vezes travava para sempre; o guarda
  não reinicia com o robô parado (evita reinícios em laço), a não ser que a posição esteja mais de 30 s atrasada.
- **O congelamento piora com o PC carregado:** no teste da Rodada 8 a placa de vídeo estava em 70–90% por outros
  programas do Windows (sem nenhum processo do projeto rodando) e houve 6 a 10 congelamentos por execução, contra 1 a 2
  na Rodada 7. Para apresentar: feche jogos/vídeos/navegador pesado antes de rodar.
- Próximo passo, se alguém quiser a causa de fundo: com `sudo apt install gdb`, tirar `thread apply all bt` do
  processo congelado, ou testar outro RMW (Fast DDS com memória compartilhada).

## 9. Problemas comuns e soluções
| Problema | Solução |
|---|---|
| Nós do ROS não se enxergam; LiDAR e câmera "somem" | No WSL com rede espelhada ou VPN, pacotes UDP grandes se perdem. O `ambiente.sh` usa o CycloneDDS só local, com pacotes de até 1400 bytes, e `GAZEBO_IP=127.0.0.1` |
| `gzserver ... exit code -11` ao iniciar | Falha intermitente do Gazebo com a câmera. O `subir_sim` tenta de novo até 3 vezes; o mesh do robô é o leve, de 44 mil triângulos |
| Nav2 não ativa | O `rodar_cenario.sh` espera 90 s e reinicia o Nav2. Confira se há processos antigos (`parar_sim`) |
| Processos antigos atrapalhando | `parar_sim` (definido no `ambiente.sh`) |
| Gazebo lento | O `ambiente.sh` usa a GPU NVIDIA (`GALLIUM_DRIVER=d3d12`). Nos testes, deixe o Gazebo sem janela |
| Robô travado num cenário | Veja `resultados/logs/guarda.log` (reinícios do Nav2) e `resultados/diag/` (vigia). Rode de novo |
| Ponte do Claude parada | `bash $PROJ/scripts/ponte.sh` (para cancelar um job: crie o arquivo `ponte/cancelar`) |

## 10. Cachorro realista (atualização)
- O modelo antigo (objeto escaneado com cara de pelúcia) tinha 0% de acerto no YOLO. Foi trocado pelo **Labrador** (kenchoo, CC-BY),
  convertido com `ferramentas/conv_lab.py` (está no commit).
- **`PasseioPlugin`** (`condominio_mundo/src`): faz o cachorro ir e voltar pela calçada leste (y de 20 a 40 m), a 0,8 m/s, esperando 10 s em cada ponta.
  A colisão dele fica na categoria 0x04, igual à dos pedestres: o LiDAR vê, mas ele não prende o robô.
- **Detector:** gato, cachorro, cavalo, ovelha e vaca viram "animal". De lado, o YOLO às vezes chama o Labrador de "cavalo".
  O "perto" do animal é a caixa ocupar mais de 25% da altura da imagem; para pessoas continua 60%.

| Teste (YOLO) | Acerto |
|---|---|
| Labrador parado de frente a 3 m | 99% |
| Labrador parado de lado a 2,5 m | 85% |
| Labrador parado de lado a 5 m | 28% (o resto como "cavalo", que agora também conta como animal) |
| Labrador passando de lado a 3 m | **82%** |
| Labrador vindo de frente, de longe | 0% como animal (às vezes vira "pessoa": pequeno e escuro) |
