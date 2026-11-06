"""gerar_cenarios.py - cria config/pedidos.yaml e cenario1..4.yaml do pacote entregador
a partir de condominio_mundo/config/casas.yaml (coordenadas geradas junto com o mundo)."""
import sys, yaml
casas_yaml, destino = sys.argv[1], sys.argv[2]
c = yaml.safe_load(open(casas_yaml))
CEN = {
    "cenario1": ("Uma entrega", [3], []),
    "cenario2": ("Tres entregas espalhadas", [1, 5, 7], []),
    "cenario3": ("Todas as casas", [1, 2, 3, 4, 5, 6, 7, 8], []),
    "cenario4": ("Entregas com obstaculos e pessoa/animal no caminho", [2, 6],
                 [{"x": -14.0, "y": 19.0, "lado": 0.8}, {"x": -16.8, "y": 23.5, "lado": 0.6}]),
}
for nome, (desc, ped, obs) in CEN.items():
    d = {"descricao": desc,
         "portaria": c["portaria"],
         "casas": c["casas"],          # ponto de entrega na calcada, em frente a cada casa
         "pedidos": ped,               # <- EDITE AQUI: numeros das casas que tem entrega
         "obstaculos_extras": obs}     # caixas colocadas no caminho no inicio (cenario 4)
    txt = f"# {desc}\n# Coordenadas no frame 'map' (= mundo). Gerado por ferramentas/gerar_cenarios.py\n" + yaml.safe_dump(d, sort_keys=False)
    open(f"{destino}/{nome}.yaml", "w").write(txt)
    if nome == "cenario2":
        open(f"{destino}/pedidos.yaml", "w").write(txt)
print("cenarios gerados")
