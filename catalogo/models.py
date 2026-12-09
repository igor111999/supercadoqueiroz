from django.db import models


class ProdutoGlobal(models.Model):
    ean = models.CharField(
        max_length=20,
        unique=True,
        db_index=True,
        verbose_name="Código de barras (EAN)"
    )

    nome = models.CharField(max_length=500, db_index=True)
    nome_generico = models.CharField(max_length=500, blank=True)
    marca = models.CharField(max_length=300, blank=True, db_index=True)
    categoria = models.CharField(max_length=500, blank=True, db_index=True)
    quantidade_embalagem = models.CharField(max_length=100, blank=True)

    imagem_url_origem = models.URLField(max_length=1000, blank=True)
    imagem_local = models.CharField(max_length=500, blank=True)

    ingredientes = models.TextField(blank=True)

    origem_dados = models.CharField(
        max_length=100,
        default="Open Food Facts"
    )

    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Produto global"
        verbose_name_plural = "Produtos globais"
        ordering = ["nome"]

    def __str__(self):
        return f"{self.nome} ({self.ean})"
