import os
import sys
import time
import urllib.request
from pathlib import Path

BASE_DIR = "/home/opc/igeducacao"
sys.path.insert(0, BASE_DIR)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ecomerce.settings")

import django
django.setup()

from catalogo.models import ProdutoGlobal

PASTA = Path("/var/www/catalogo_central/images")
PASTA.mkdir(parents=True, exist_ok=True)

produtos = list(
    ProdutoGlobal.objects.using("catalogo")
    .filter(imagem_url_origem__startswith="https://images.openfoodfacts.org/")
    .filter(imagem_local="")
    .order_by("id")[:10000]
)

sucesso = 0
erros = 0
puladas = 0

for produto in produtos:
    nome_arquivo = f"{produto.ean}.jpg"
    destino = PASTA / nome_arquivo

    if destino.exists() and destino.stat().st_size > 0:
        produto.imagem_local = nome_arquivo
        produto.save(using="catalogo", update_fields=["imagem_local"])
        puladas += 1
        continue

    baixou = False

    for tentativa in range(1, 4):
        try:
            requisicao = urllib.request.Request(
                produto.imagem_url_origem,
                headers={"User-Agent": "CatalogoCentral/1.0"}
            )

            with urllib.request.urlopen(requisicao, timeout=60) as resposta:
                tipo = resposta.headers.get("Content-Type", "")

                if not tipo.startswith("image/"):
                    raise ValueError("Resposta não é uma imagem")

                dados = resposta.read(5 * 1024 * 1024 + 1)

                if not dados or len(dados) > 5 * 1024 * 1024:
                    raise ValueError("Imagem vazia ou maior que 5 MB")

            temporario = destino.with_suffix(".tmp")
            temporario.write_bytes(dados)
            temporario.replace(destino)

            produto.imagem_local = nome_arquivo
            produto.save(using="catalogo", update_fields=["imagem_local"])

            sucesso += 1
            baixou = True
            break

        except Exception as erro:
            print(
                f"EAN {produto.ean} - tentativa {tentativa}/3: {erro}",
                flush=True
            )
            time.sleep(3)

    if not baixou:
        erros += 1

    time.sleep(0.2)

print("\nLote concluído!", flush=True)
print(f"Baixadas: {sucesso}", flush=True)
print(f"Já existentes: {puladas}", flush=True)
print(f"Erros: {erros}", flush=True)
