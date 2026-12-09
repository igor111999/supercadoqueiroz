import os
import sys
import subprocess
import time
from pathlib import Path

BASE = Path("/home/opc/igeducacao")
SCRIPT = BASE / "catalogo/baixar_imagens.py"

os.chdir(BASE)
sys.path.insert(0, str(BASE))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ecomerce.settings")

import django
django.setup()

from catalogo.models import ProdutoGlobal

def contar_restantes():
    return (
        ProdutoGlobal.objects.using("catalogo")
        .filter(imagem_local="")
        .filter(imagem_url_origem__startswith="https://images.openfoodfacts.org/")
        .count()
    )

sem_progresso = 0

while True:
    antes = contar_restantes()
    print(f"Imagens restantes: {antes}", flush=True)

    if antes == 0:
        print("TODAS AS IMAGENS FORAM PROCESSADAS!", flush=True)
        break

    resultado = subprocess.run(
        [sys.executable, "-u", str(SCRIPT)],
        cwd=BASE
    )

    depois = contar_restantes()
    baixadas = antes - depois

    print(f"Processadas neste lote: {baixadas}", flush=True)
    print(f"Restantes: {depois}", flush=True)

    if baixadas <= 0:
        sem_progresso += 1
        print(f"Sem progresso: {sem_progresso}/3", flush=True)

        if sem_progresso >= 3:
            print("Processo pausado para análise.", flush=True)
            break

        time.sleep(60)
    else:
        sem_progresso = 0

print("Controlador finalizado.", flush=True)