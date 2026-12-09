import csv
import gzip
import os
import sys

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ecomerce.settings")
django.setup()

from django.db import transaction
from catalogo.models import ProdutoGlobal


ARQUIVO = "/home/opc/dados_openfoodfacts/en.openfoodfacts.org.products.csv.gz"
LOTE = 500


def importar():
    total = 0
    ignorados = 0
    lote = []

    print("Iniciando importação dos produtos brasileiros...")

    with gzip.open(ARQUIVO, "rt", encoding="utf-8", newline="") as arquivo:
        leitor = csv.DictReader(arquivo, delimiter="\t")

        for linha in leitor:
            paises = linha.get("countries_tags", "")
            ean = linha.get("code", "").strip()
            nome = linha.get("product_name", "").strip()
            imagem = linha.get("image_url", "").strip()

            if (
                "en:brazil" not in paises.split(",")
                or not ean
                or not nome
                or not imagem
            ):
                ignorados += 1
                continue

            lote.append(
                ProdutoGlobal(
                    ean=ean[:20],
                    nome=nome[:500],
                    nome_generico=linha.get("generic_name", "").strip()[:500],
                    marca=linha.get("brands", "").strip()[:300],
                    categoria=linha.get("categories", "").strip()[:500],
                    quantidade_embalagem=linha.get("quantity", "").strip()[:100],
                    imagem_url_origem=imagem[:1000],
                    ingredientes=linha.get("ingredients_text", "").strip(),
                )
            )

            if len(lote) >= LOTE:
                salvar_lote(lote)
                total += len(lote)
                lote.clear()
                print(f"Importados: {total}", flush=True)

    if lote:
        salvar_lote(lote)
        total += len(lote)

    print("\nImportação concluída!")
    print("Processados:", total)
    print("Ignorados:", ignorados)


def salvar_lote(lote):
    with transaction.atomic(using="catalogo"):
        ProdutoGlobal.objects.using("catalogo").bulk_create(
            lote,
            batch_size=500,
            ignore_conflicts=True,
        )


if __name__ == "__main__":
    importar()
