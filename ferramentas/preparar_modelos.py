"""preparar_modelos.py - copia os modelos baixados do Fuel para o pacote condominio_mundo
e corrige o que o Gazebo Classic 11 nao aceita:
  - model://<nome antigo>/...  ->  model://<nome da pasta>/...   (o Gazebo procura pela PASTA)
  - URIs relativas (meshes/x.obj) -> model://<pasta>/meshes/x.obj
  - sdf version 1.8 -> 1.6 (o Gazebo 11 le ate 1.7)
  - escalas: casas 1.5 -> 1.0 (ficavam mansoes de 16 m), cachorro x2.3 (~0,5 m)
Uso: python preparar_modelos.py <modelos_baixados/fuel> <pacote>/models"""
import os, re, shutil, sys
orig, dest = sys.argv[1], sys.argv[2]
ESCALA = {"house_1": "1.0 1.0 1.0", "house_2": "1.0 1.0 1.0", "house_3": "1.0 1.0 1.0", "dog": "2.3 2.3 2.3"}
for nome in sorted(os.listdir(orig)):
    src = os.path.join(orig, nome)
    if nome.startswith("_") or not os.path.isdir(src):
        continue
    dst = os.path.join(dest, nome)
    if os.path.isdir(dst):
        shutil.rmtree(dst)                       # so dentro de <pacote>/models (gerado por este script)
    shutil.copytree(src, dst)
    p = os.path.join(dst, "model.sdf")
    s = open(p, encoding="utf-8").read()
    s = re.sub(r"model://[^/<]+/", f"model://{nome}/", s)
    s = re.sub(r"<uri>(meshes|materials)/", rf"<uri>model://{nome}/\1/", s)
    s = s.replace('sdf version="1.8"', 'sdf version="1.6"')
    if nome in ESCALA:
        if "<scale>" in s:
            s = re.sub(r"<scale>[^<]*</scale>", f"<scale>{ESCALA[nome]}</scale>", s)
        else:
            s = s.replace("</uri>", f"</uri>\n            <scale>{ESCALA[nome]}</scale>")
    open(p, "w", encoding="utf-8").write(s)
    c = os.path.join(dst, "model.config")
    if os.path.exists(c):
        cs = open(c, encoding="utf-8").read()
        cs = re.sub(r"<name>[^<]*</name>", f"<name>{nome}</name>", cs, count=1)
        open(c, "w", encoding="utf-8").write(cs)
    print("ok", nome)
