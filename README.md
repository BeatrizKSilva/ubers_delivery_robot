# Robô de entregas em condomínio (ROS 2 + Gazebo + Nav2)

Simulação de um robô de entregas, no estilo dos robôs de delivery de calçada, que atende as casas de um
condomínio fechado. O robô:

1. sai da portaria e lê a lista de pedidos (`pedidos.yaml`);
2. visita **só** as casas com pedido, na ordem do **vizinho mais próximo** (distância pelas ruas, calculada pelo Nav2);
3. deixa um pacote na frente de cada casa, espera 3 s e segue;
4. volta para a portaria;
5. no caminho, desvia de obstáculos (Nav2 + LiDAR) e **para** quando a câmera (YOLOv8n) vê uma pessoa ou um animal perto.

Tecnologias: **ROS 2 Humble**, **Gazebo Classic 11**, **Nav2**, **SLAM Toolbox**, **CycloneDDS**, **YOLOv8n (Ultralytics)**.
Visual do robô: modelo "Uber's delivery robot" (Sketchfab, CC-BY 4.0; ver Créditos).

---

## Resultados

Bateria de testes sem janela: 4 cenários × 3 execuções (12 execuções, 42 entregas).

| Versão | O que mudou | Entregas | Execuções perfeitas* |
|---|---|---|---|
| Inicial | Nav2 com controlador DWB, corpo do robô sem colisão | 16/30 (53%) | 2/8 |
| Rodada 1 | corpo com colisão + controlador Regulated Pure Pursuit | 31/42 (74%) | 6/12 |
| Rodada 2 | mapa de custo local 2D | 34/42 (81%) | 6/12 |
| Rodada 6 | menos mensagens de TF (rodas a 30 Hz) | 40/42 (95%) | 9/12 |
| **Rodada 7** | **"guarda" que reinicia o Nav2 quando ele para de receber a posição do robô** | **40/42 (95%)** | **11/12** |

\* todas as casas entregues **e** volta à portaria.

Detecção (YOLOv8n, câmera 320×240): **100%** nas pessoas; cachorro de lado a 3 m: 82%; de frente a 3 m (parado): 99%.

**Limitações conhecidas**
- Às vezes um processo do Nav2 para de receber a posição do robô (seção "Problema conhecido"). O sistema detecta e se
  recupera sozinho em ~10 s, mas a causa de fundo não foi identificada. Isso acontece mais com o PC carregado.
- Com 3 execuções por cenário, as porcentagens podem variar uns 10 pontos entre baterias.
- O YOLO não reconhece bem o cachorro vindo de frente e de longe (às vezes o classifica como "pessoa").
- A localização usa a posição exata do simulador (map→odom fixo). O AMCL está disponível como opção (`LOC=amcl`), mas foi menos confiável nos testes.

---

## Requisitos

- Ubuntu 22.04 (testado no WSL2 do Windows 11, com GPU NVIDIA)
- ROS 2 Humble, Gazebo Classic 11, Nav2, SLAM Toolbox, TurtleBot3 (pacotes de exemplo)
- `ros-humble-rmw-cyclonedds-cpp`, `xvfb`, `ffmpeg`, `python3-venv`, `python3-rosdep`
- Python: duas venvs
  - ferramentas (conversão de modelos, geração do mundo, gráficos): `trimesh`, `pycollada`, `numpy<2`, `matplotlib`
  - detector: `ultralytics==8.3.40` com PyTorch (CUDA recomendado); pesos `yolov8n.pt`

## Instalação

1. Clone o repositório.
2. Abra `scripts/ambiente.sh` e ajuste no início os caminhos do projeto (`PROJ`) e do workspace (`WS`).
   Os scripts em `scripts/` fazem `source` desse arquivo pelo caminho completo: se mudar a pasta do projeto, ajuste também a linha `source` deles.
3. Crie as venvs (por exemplo `~/condominio_ws/.venv` e `~/condominio_ws/.venv_yolo`) e coloque `yolov8n.pt` em `~/condominio_ws/modelos_yolo/`.
4. Compile:
   ```bash
   source scripts/ambiente.sh
   compilar
   ```

O `ambiente.sh` carrega o ROS e o workspace, configura a GPU para o Gazebo no WSL (`GALLIUM_DRIVER=d3d12`) e a rede do DDS (seção "Solução de problemas").
Ele também define funções úteis: `compilar`, `parar_sim`, `subir_sim` e `esperar_nav2`.

## Como rodar

Sempre comece com `source scripts/ambiente.sh`.

| Para quê | Comando |
|---|---|
| Demonstração com janelas (Gazebo + RViz) | `bash $PROJ/scripts/apresentacao.sh [cenarioN.yaml]` (padrão: cenário 2; Ctrl+C fecha tudo) |
| Um cenário sem janela | `bash $PROJ/scripts/rodar_cenario.sh cenario2.yaml` |
| Bateria de testes com vídeo e métricas | `bash $PROJ/scripts/run_teste.sh 3` (3× os 4 cenários) ou `bash $PROJ/scripts/run_teste.sh 1 cenario3` |
| Só o mundo, com janela | `ros2 launch condominio_mundo simulacao.launch.py gui:=true` |

**Cenários** (`condominio_ws/src/entregador/config/`):

| Arquivo | Pedidos |
|---|---|
| `cenario1.yaml` | casa 3 |
| `cenario2.yaml` | casas 1, 5 e 7 |
| `cenario3.yaml` | as 8 casas |
| `cenario4.yaml` | casas 2 e 6, com caixas no caminho, pedestre e cachorro |

Para mudar os pedidos, edite a lista `pedidos:` do cenário (ou `pedidos.yaml`) e rode `compilar`.

**Resultados gerados**
- `resultados/resumo.csv`: uma linha por execução (entregas, volta à portaria, colisões, paradas, tempo).
- `resultados/entregas_<cenario>_<data>.csv`: detalhe por casa.
- `resultados/testes/<data>/<cenario>_<n>/`: vídeo da câmera, trajeto, uso de CPU/RAM/GPU e logs.
- `resultados/logs/guarda.log` e `nav2_reinicios.log`: reinícios automáticos do Nav2.

## Estrutura

```
condominio_ws/src/
  uber_robot_description/  robô: URDF/xacro, malha 3D, filtro do LiDAR, scripts de teste e de mapeamento
  condominio_mundo/        mundo, modelos, mapa, parâmetros do Nav2/SLAM, launches e plugins do Gazebo
                           (colisão dos pedestres, máscara de colisão do robô, passeio do cachorro)
  entregador/              entregas (lógica), detector (YOLO), alerta_lidar, freio, vigia, guarda_nav2, gravador
ferramentas/               preparo: conversão do robô e dos modelos, gerador do mundo e dos cenários,
                           ajuste do mapa, áreas proibidas, teste do YOLO, gerador de vídeo
scripts/                   ambiente.sh, rodar_cenario.sh, run_teste.sh, apresentacao.sh, configuração do CycloneDDS
modelos_baixados/          arquivos originais dos modelos 3D, com as licenças
resultados/                mapa, planta, CSVs, vídeos, logs e diagnósticos
```

## Como funciona

1. **Robô** (`uber_robot.urdf.xacro`): base diferencial (2 rodas motrizes + 2 rodízios), LiDAR 360° (10 Hz),
   câmera 320×240 (10 Hz) e IMU. Velocidade máxima de 0,5 m/s. A malha 3D é só aparência; a física usa formas simples.
2. **Mundo** (`ferramentas/gerar_mundo.py`): uma planta em Python gera o `.world` (8 casas, ruas, calçadas, portaria,
   adereços, 2 pedestres animados e um cachorro que passeia), as coordenadas das casas e o desenho da planta.
3. **Mapa**: o robô percorre as ruas sozinho com o SLAM Toolbox e o mapa é salvo. Depois, só ruas, calçadas e portaria
   ficam livres (`areas_proibidas.py`), para o robô não cortar caminho por jardins e praças.
4. **Navegação (Nav2)**: planejador NavFn + controlador Regulated Pure Pursuit, usando o contorno real do robô (0,84 × 0,62 m).
5. **Entregas** (`entregas.py`): ordena as casas pelo vizinho mais próximo; navega até cada uma, com uma nova tentativa
   antes de pular a casa; faz aparecer o pacote; volta à portaria; grava as métricas.
6. **Segurança**:
   - `detector.py` (YOLOv8n) marca pessoas e animais e avisa quando há um perto e à frente;
   - `alerta_lidar.py` avisa sobre objetos à frente que não estão no mapa;
   - `freio.py` fica entre o Nav2 e as rodas e segura o robô parado: até a pessoa ou o animal sair (máx. 30 s),
     ou por 5 s para objetos desconhecidos. Também para o robô se o Nav2 deixar de mandar comandos.
7. **Diagnóstico e recuperação**: `vigia.py` registra travamentos (CSV e imagem); `guarda_nav2.py` detecta o Nav2
   "congelado" e o `rodar_cenario.sh` reinicia os processos dele.

## Decisões de projeto

| Decisão | Motivo |
|---|---|
| Corpo do robô com colisão numa categoria (0x02) que o LiDAR ignora | Sem colisão, o robô "entrava" em caixas e pacotes; com colisão comum, o LiDAR via o próprio corpo |
| Controlador Regulated Pure Pursuit no lugar do DWB | O DWB não achava folga para manobrar com o corpo real; o RPP segue o caminho e desacelera perto de obstáculos |
| Mapa de custo local 2D | O LiDAR é 2D; a camada 3D (voxel) só adicionava custo |
| Rodas publicando a 30 Hz | Antes eram ~400 mensagens de posição por segundo, sem necessidade |
| Localização "perfeita" (map→odom fixo) | No simulador a odometria já é exata; o AMCL às vezes parava de atualizar |
| Câmera 320×240 | Com 640×480 a simulação ficava até 4× mais lenta, sem ganho no acerto em pessoas |
| Pedestres pedem passagem e esperam na calçada | Andando sem parar, bloqueavam a única saída |
| Robô para só para pessoa/animal **perto** (~2,5 m) | Parando a 5 m, o robô quase não andava |

## Problema conhecido: Nav2 deixa de receber a posição do robô

De vez em quando, um processo do Nav2 (controlador ou planejador) **para de receber a posição do robô (TF)** e continua
usando a última que recebeu, sem nenhuma mensagem de erro:
- no controlador, o mapa de custo local fica para trás, o robô sai dele e o Nav2 falha com `Resulting plan has 0 poses`;
- no planejador, os caminhos saem de onde o robô estava segundos antes, e o robô fica parado.

**Como foi identificado**: cada mapa de custo publica o contorno do robô (`published_footprint`) com o carimbo de tempo
da posição que usou. No problema, o carimbo para de avançar enquanto as mensagens continuam chegando.

**O que foi descartado** (testado): a camada 3D do mapa, assinantes extras do mapa inteiro e o excesso de mensagens de TF.

**Recuperação**: `guarda_nav2.py` vigia os dois contornos. Se a posição usada estiver atrasada e o robô já tiver andado
mais de 0,5 m, ou se estiver mais de 30 s atrasada, ele avisa. O `rodar_cenario.sh` mata e sobe o Nav2 de novo (~8 s), e
o `entregas.py` repete o mesmo destino sem contar como tentativa.

**Para investigar a causa**: obter a pilha de chamadas do processo congelado (`gdb -p <pid>`, `thread apply all bt`)
ou testar outro RMW (por exemplo, Fast DDS com memória compartilhada).

## Detecção de pessoas e animais

- Classes que fazem o robô parar: pessoa; e gato, cachorro, cavalo, ovelha e vaca, agrupados como "animal"
  (de lado, o YOLO às vezes chama o cachorro de "cavalo").
- "Perto": a caixa da detecção ocupa mais de 60% da altura da imagem (pessoa) ou 25% (animal).
- Medido com `ferramentas/teste_yolo.py`:

| Teste | Acerto |
|---|---|
| Pessoas a 2,5 e 5 m (paradas e andando) | 100% |
| Cachorro parado de frente a 3 m | 99% |
| Cachorro parado de lado a 2,5 m | 85% |
| Cachorro passando de lado a 3 m | 82% |
| Cachorro vindo de frente, de longe | 0% como animal |

## Solução de problemas

| Problema | Solução |
|---|---|
| Nós do ROS não se enxergam; LiDAR e câmera "somem" | Em WSL com rede espelhada ou VPN, pacotes UDP grandes se perdem. O `ambiente.sh` usa o CycloneDDS só local (`scripts/cyclonedds_local.xml`), com pacotes de até 1400 bytes, e `GAZEBO_IP=127.0.0.1` |
| `gzserver ... exit code -11` ao iniciar | Falha intermitente do Gazebo com a câmera. O `subir_sim` tenta até 3 vezes; use a malha leve do robô |
| Nav2 não ativa | O `rodar_cenario.sh` espera 90 s e reinicia. Confira se há processos antigos: `parar_sim` |
| Robô parado no meio do caminho | Veja `resultados/logs/guarda.log`, `nav2_reinicios.log` e `resultados/diag/` |
| Muitos reinícios do Nav2 / simulação lenta | Feche programas pesados (jogos, vídeos, navegador). Nos testes, rode sem janela |

## Créditos e licenças

- **Robô**: This work is based on "Uber's delivery robot"
  (https://sketchfab.com/3d-models/ubers-delivery-robot-8a31364eefb44b6db6be58fb8e5c737b) by RoboticModels
  (https://sketchfab.com/RoboticModels) licensed under CC-BY-4.0 (http://creativecommons.org/licenses/by/4.0/).
  Alterações: convertido para COLLADA, escalado para 0,79 m, polígonos reduzidos e cores lisas.
- **Cachorro**: This work is based on "Labrador Dog"
  (https://sketchfab.com/3d-models/labrador-dog-1f56cfbab07e4fe49b5d9e521c82073a) by kenchoo
  (https://sketchfab.com/kenchoo) licensed under CC-BY-4.0 (http://creativecommons.org/licenses/by/4.0/).
  Alterações: convertido para OBJ, escala de 0,70 m de altura, textura de 1024 px.
- **Gazebo Fuel (Open Robotics), CC0**: House 1/2/3, Oak tree, Pine Tree, Lamp Post, Fire hydrant, Mailbox, Postbox,
  Construction Cone, FoodCourtBenchLong, Stop Sign e Standing person.
- **Gazebo Fuel, CC-BY 4.0**: TrashBin (Open Robotics), fence (athackst), Security Booth (kevinhalim9).
- **Outros**: plugin `ActorCollisionsPlugin` (exemplo oficial do gazebo-classic, Apache 2.0); pesos `yolov8n.pt`
  (Ultralytics, AGPL-3.0); animação `walk.dae` (distribuída com o Gazebo 11).
