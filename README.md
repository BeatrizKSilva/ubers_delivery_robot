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
- **Massa:** 45 kg no total, com o centro de massa a 0,25 m do chão (o robô real pesa cerca de 73 kg).
- **Velocidade máxima** de cerca de 0,5 m/s. O limite fica no Nav2, na Etapa 4.
- **Sensores:**
  - LiDAR 2D de 360 amostras a 10 Hz, a 0,30 m do chão. Ele publica em `/scan_raw`, e o `filtro_scan.py` republica em `/scan`.
  - Câmera frontal de 640×480 a 10 Hz (`/camera/frontal/image_raw`).
  - IMU a 50 Hz (`/imu`).
- **Decisão importante: o corpo NÃO tem colisão, só as rodas e os rodízios têm.**
  Com uma caixa de colisão no corpo, o Gazebo Classic (física ODE) às vezes fazia o LiDAR enxergar o próprio robô,
  de 0 a 30% dos raios e de forma aleatória, mesmo com o laser 10 cm abaixo da caixa.
  Testamos 4 variações: com caixa o melhor resultado foi 4 de 5 rodadas limpas; sem caixa, 5 de 5.
  Consequência: se o Nav2 errar, o corpo atravessa paredes em vez de bater. Por isso as "colisões" das métricas
  são medidas pelo LiDAR (obstáculo a menos de 5 cm da borda do robô).
  A versão com caixa está guardada em `ferramentas/uber_robot_com_caixa.urdf.xacro.bak`.
- **`filtro_scan.py`:** segurança extra. Apaga as leituras que caem dentro do retângulo do robô.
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
| Teste com distâncias estranhas (0 m ou 2,6 m) | O teste media o tempo do relógio do PC, e não o da simulação | Corrigido: o teste usa `use_sim_time` |
| `trimesh` dá erro de numpy | O numpy do sistema é antigo (1.21) | A venv `~/condominio_ws/.venv` usa numpy 1.26.4 |

## Modelos do cenário (Etapa 2): fontes e licenças
Todos foram baixados do Gazebo Fuel (https://app.gazebosim.org/fuel), sem login, para `modelos_baixados/fuel/`.

| Pasta | Modelo no Fuel (dono) | Licença |
|---|---|---|
| house_1, house_2, house_3 | House 1/2/3 (OpenRobotics) | CC0 |
| oak_tree, pine_tree | Oak tree, Pine Tree (OpenRobotics) | CC0 |
| lamp_post, fire_hydrant, mailbox, postbox | Lamp Post, Fire hydrant, Mailbox, Postbox (OpenRobotics) | CC0 |
| construction_cone, bench, stop_sign | Construction Cone, FoodCourtBenchLong, Stop Sign (OpenRobotics) | CC0 |
| standing_person | Standing person (OpenRobotics) | CC0 |
| trash_bin | TrashBin (OpenRobotics) | CC-BY 4.0: crédito à Open Robotics |
| fence | fence (athackst) | CC-BY 4.0: crédito a athackst |
| security_booth | Security Booth (kevinhalim9) | CC-BY 4.0: crédito a kevinhalim9 |
| dog | Dog (GoogleResearch, Google Scanned Objects) | CC-BY 4.0: crédito ao Google |
| actor_collisions | exemplo oficial do gazebo-classic (`examples/plugins/actor_collisions`) | Apache 2.0 |

- **Pessoas andando:** animação `walk.dae`, que já vem com o Gazebo 11, então não precisou baixar.
- **Gato:** não encontramos modelo livre adequado, então o projeto tem só o cachorro como animal.

## O mundo do condomínio (Etapa 3)
- **Gerado por código:** `ferramentas/gerar_mundo.py` cria o `condominio.world`, o `config/casas.yaml` e o `resultados/planta_condominio.png`.
  Para mudar a posição das casas ou dos objetos, edite o script e rode de novo. Não edite o `.world` à mão.
- **Preparação dos modelos:** `ferramentas/preparar_modelos.py` copia os modelos do Fuel e corrige nomes, URIs e escalas.
  - As casas foram reduzidas de 1,5 para 1,0 de escala.
  - O cachorro foi aumentado 2,3 vezes, para ter cerca de 0,5 m.
- **Planta:**
  - Rua em anel, com a portaria e a guarita ao sul.
  - 8 casas: 1, 2 e 3 a oeste; 4 e 5 ao norte; 6, 7 e 8 a leste.
  - Praça no centro, com árvores e bancos.
  - Muro de 2 m em volta.
- **Obstáculos na rota:**
  - 2 pedestres andando, que atravessam a rua de baixo e a da esquerda.
  - 1 cachorro parado na calçada leste.
  - 3 cones: dois entre as casas 2 e 3 e um na rua de baixo.
- **Pedestres e LiDAR:** o plugin `ActorCollisionsPlugin` (exemplo oficial do Gazebo, compilado no pacote) liga a colisão das pessoas.
  Teste: com o robô parado olhando para o caminho do pedestre, o LiDAR o viu a cerca de 4,8 m em 40 de 300 varreduras.
- **Mundo leve:**
  - Sem sombras e com 1 luz só.
  - Ruas e calçadas são placas só visuais, sem colisão.
  - Física a 500 Hz. Com isso o Gazebo roda em tempo real (RTF 1,0), usando cerca de 60% de um núcleo.
- **Abrir:** `ros2 launch condominio_mundo simulacao.launch.py gui:=true`

| Problema | Causa | Solução |
|---|---|---|
| `Unable to find uri[model://...]` e abertura lenta | Caminho dos modelos errado; o Gazebo tentava baixar da internet | Corrigido no `package.xml`, e `GAZEBO_MODEL_DATABASE_URI=""` está no `ambiente.sh` |
| Pedestre "voando" e invisível ao LiDAR | Actor com z=1,0 | Os pés ficam em z=0 |
| Vários `filtro_scan` rodando ao mesmo tempo | Processos de testes antigos que não morreram | O `parar_sim` agora mata todos com `-9` |

## Mapa e Nav2 (Etapa 4)
- **Como o mapa foi gerado (automático):**
  1. Abre o `condominio_mapeamento.world`, que é o mundo sem pedestres e sem cachorro, para eles não virarem "paredes" no mapa.
  2. Liga o SLAM Toolbox.
  3. O `explorar_mapa.py` dirige o robô por uma rota fixa nas ruas.
  4. O `map_saver` grava o resultado em `condominio_mundo/maps/condominio.yaml` e `.pgm`.
  5. Uma prévia fica em `resultados/mapa_condominio.png`.
- **O frame do mapa é igual ao do mundo.** O plugin da base publica a odometria já em coordenadas do mundo, então as coordenadas do `casas.yaml` valem direto no Nav2.
- **Nav2:** o `ferramentas/configurar_nav.py` parte dos arquivos padrão do ROS e muda só o necessário:
  - Footprint (contorno do robô) de 0,84 × 0,62 m, que é o robô com 2,5 cm de folga.
  - Inflação, que é a margem de segurança das paredes: 0,9 m no mapa global e 0,7 m no local.
  - Velocidade máxima de 0,5 m/s.
  - Pose inicial da AMCL na portaria.
  - `allow_unknown: false`: o miolo da praça ficou "desconhecido" no mapa, e assim o robô não planeja passar por lá.
- **Teste:** portaria → casa 1 em 63 s, e casa 1 → portaria em 58 s. O obstáculo mais próximo ficou a 0,80 m, então o robô não raspou em nada.
- **Mapear de novo:** veja o job `ponte/feitos/060_mapear.sh` (cerca de 10 min de simulação).

| Problema | Causa | Solução |
|---|---|---|
| gzserver cai (segfault) logo depois de colocar o robô | Mesh de 61 mil triângulos + câmera | Mesh `uber_robot_leve.dae`, com 44 mil (0 quedas em 5, contra 2 a 3 em 5) |
| Robô "travado" na frente da casa 4 durante o mapeamento | O script somava (0, −6) a uma odometria que já estava no mundo | Corrigido; o explorador agora também pula pontos onde fica preso |
| Mapeamento lento ou instável | Câmera ligada sem necessidade | O mapeamento roda com `camera:=false` |

## Entregas (Etapa 5)
- **Rodar um cenário** (sem janela; sobe tudo, roda e desliga):
  ```bash
  bash /mnt/c/Users/beatr/Downloads/ubers_delivery_robot/scripts/rodar_cenario.sh cenario2.yaml
  ```
  Ou, com a simulação e o Nav2 já no ar: `ros2 run entregador entregas --pedidos cenario2.yaml`
- **Cenários** (`condominio_ws/src/entregador/config/`):

  | Arquivo | O que faz |
  |---|---|
  | `cenario1.yaml` | 1 entrega (casa 3) |
  | `cenario2.yaml` | 3 entregas espalhadas (casas 1, 5 e 7); é também o `pedidos.yaml` padrão |
  | `cenario3.yaml` | Todas as 8 casas |
  | `cenario4.yaml` | Casas 2 e 6, com 2 caixas azuis colocadas no caminho; passa pelo pedestre 2 e pelo cachorro |

- **Trocar os pedidos:** edite a lista `pedidos:` no arquivo do cenário, por exemplo `pedidos: [2, 4, 8]`, e rode `compilar`.
  Os arquivos são gerados por `ferramentas/gerar_cenarios.py`; edite o script se quiser que a mudança fique permanente.
- **Como funciona:** o código está no `entregador/entregas.py`, todo comentado. Em resumo:
  1. **Vizinho mais próximo:** de onde o robô está, vai para a casa ainda não visitada mais perto. A distância é a do caminho pelas ruas, calculada pelo planejador do Nav2.
  2. **Falhas:** se o robô não chegar a uma casa, limpa os mapas de custo e tenta mais 1 vez. Se falhar de novo, pula a casa e registra no log.
  3. **Entrega:** chegou, o código chama o `/spawn_entity` do Gazebo, que faz aparecer uma caixa marrom 1 m à frente do robô. Depois espera 3 s.
  4. **Pausa:** se o detector (Etapa 6) publicar `/deteccao/alerta = true`, o robô pausa e espera a área ficar livre, por até 30 s.
  5. **Métricas:** `resultados/entregas_<cenario>_<data>.csv` traz os detalhes por casa, `resultados/resumo.csv` traz uma linha por execução, e o log fica em `resultados/logs/`.
- **Localização:** o padrão é "perfeita", com `map->odom` fixo. No Gazebo a odometria já é a posição exata, e o AMCL às vezes perdia o robô.
  Para usar o AMCL: `LOC=amcl bash scripts/rodar_cenario.sh cenario2.yaml`

### Resultados (localização perfeita, sem câmera)
| Cenário | Entregues | Voltou à portaria | Colisões | Tempo |
|---|---|---|---|---|
| 1 | 1/1 | sim | 0 | 237 s |
| 2 | 3/3 | sim | 1 (pedestre cruzando: o Nav2 sozinho não para para pessoas; isso entra na Etapa 6) | 415 s |
| 3 | 8/8 | sim | 0 | 396 s |
| 4 | 2/2 | sim | 0 | 289 s |

| Problema | Causa | Solução |
|---|---|---|
| Nós do ROS não se enxergam; LiDAR e câmera "somem" | Na rede espelhada do WSL (com VPN), pacotes UDP grandes não chegam nem pelo 127.0.0.1 | CycloneDDS só local, com pacotes de até 1400 bytes (`scripts/cyclonedds_local.xml`); `GAZEBO_IP=127.0.0.1` |
| Robô "perdido" (`Transform data too old`) | O AMCL parava de atualizar | Localização perfeita como padrão |
| `waitUntilNav2Active` travado | Sem AMCL, ele esperava um nó que não existe | O código espera o `map_server` |
| Cancelar um job da ponte | — | Crie o arquivo `ponte/cancelar` |

## Detecção de pessoas e animais (Etapa 6)
- **`entregador/detector.py`:** YOLOv8 nano (`ultralytics` 8.3.40) na câmera frontal. Roda na GPU (cerca de 60 ms por imagem, 5 imagens por segundo).
  - Publica `/deteccao/imagem` (imagem com as caixas desenhadas), `/deteccao/objetos` (JSON) e `/deteccao/alerta`.
  - O alerta é `true` quando há pessoa, cachorro ou gato na "zona à frente": faixa central da imagem com o objeto perto.
  - Bicicleta e carro são detectados e registrados, mas não param o robô (o Nav2 desvia deles).
  - Roda com o Python da venv `~/condominio_ws/.venv_yolo`, que reaproveita o PyTorch com CUDA de `~/.local` por um arquivo `.pth`, então não foi preciso baixar 2,6 GB de novo.
    Pesos `yolov8n.pt` (6 MB, Ultralytics, licença AGPL-3.0) em `~/condominio_ws/modelos_yolo/`.
- **Taxa de acerto no Gazebo** (`ferramentas/teste_yolo.py`; resultado em `resultados/yolo_taxa_acerto.txt`):

  | Alvo | Acerto |
  |---|---|
  | Porteiro parado a 5 m | 100% |
  | Porteiro parado a 2,5 m | 100% |
  | Pedestre 1 cruzando | 100% |
  | Pedestre 2 cruzando | 100% |
  | Cachorro (5 m, 2,5 m, de costas e de frente) | **0%** |

  O cachorro do Fuel é um objeto escaneado com cara de pelúcia, e o YOLO responde "bed" ou "bird".
- **Plano B para o cachorro: `entregador/alerta_lidar.py`.**
  Pontos do LiDAR numa caixa à frente do robô (0,45 a 2,5 m) que caem em lugar livre no mapa indicam um objeto que não existia quando o mapa foi feito.
  Ele não sabe *o que* é (pode ser uma caixa), então o freio espera só 5 s.
  Para o YOLO funcionar com o animal, seria preciso um modelo 3D de cachorro mais realista (veja "Pendências").
- **`entregador/freio.py`:** fica entre o Nav2 e as rodas (`/cmd_vel` → `/cmd_vel_robo`) e segura a velocidade em zero:
  - Com alerta do YOLO: até a área ficar livre por 1,5 s, no máximo 30 s.
  - Com alerta do LiDAR: até 5 s.
  - Depois do limite, solta por 10 s para o Nav2 desviar.

  O Nav2 mantém a rota o tempo todo; o progress checker aceita até 45 s parado.
- **Resultados com detector e freio** (1 execução de cada):

  | Cenário | Entregues | Voltou | Colisões | Paradas por YOLO | Paradas por LiDAR |
  |---|---|---|---|---|---|
  | 2 | 3/3 | sim | 1 | 4 | 3 |
  | 3 | 8/8 | não (preso na placa de pare, que foi movida para fora da calçada) | 5 | 1 | 11 |
  | 4 | 2/2 | sim | 0 | 7 | 5 |

| Problema | Causa | Solução |
|---|---|---|
| Robô preso ao lado do pedestre, parando e retomando sem sair do lugar | A pausa cancelava e reenviava a rota | O nó `freio` segura a velocidade e mantém a rota |
| Pedestre "prende" as rodas do robô | A colisão do actor empurrava as rodas | Máscaras de colisão: pedestres na categoria 0x04, robô na 0x01. O LiDAR ainda vê os pedestres (com 0x02, que é o bit dos sensores, deixava de ver) |
| Robô entra na praça, nos jardins ou na varanda das casas | O mapa do SLAM tinha áreas "livres" fora das ruas | `ferramentas/areas_proibidas.py` deixa livre só rua, calçada e portaria (a lista vem do `areas_permitidas.yaml`) |
| Robô preso em caixa de correio, placa ou pacote | O corpo do robô não tem colisão | Caixas de correio, postes e placa foram para fora da calçada; o pacote é estático e fica a 1,6 m |

### Pendências
- Cachorro reconhecido pelo YOLO: precisa de um modelo 3D realista. Exemplo: Sketchfab → filtros "Downloadable" e "CC Attribution", busca "dog realistic", formato glTF, menos de 20 MB; salvar em `modelos_baixados/`.
