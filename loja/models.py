from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class Cliente(models.Model):
    nome = models.CharField(max_length=200, null=True, blank=True)
    email = models.CharField(max_length=200, null=True, blank=True)
    telefone = models.CharField(max_length=200, null=True, blank=True)
    cpf = models.CharField(max_length=14, null=True, blank=True)
    id_sessao = models.CharField(max_length=200, null=True, blank=True)
    usuario = models.OneToOneField(
        User, null=True, blank=True, on_delete=models.CASCADE
    )

    def __str__(self):
        return self.nome or self.telefone or f"Cliente {self.pk}"


class Categoria(models.Model):
    nome = models.CharField(max_length=200, null=True, blank=True)

    def __str__(self):
        return str(self.nome)


class Tipo(models.Model):
    nome = models.CharField(max_length=200, null=True, blank=True)

    def __str__(self):
        return str(self.nome)


class Produto(models.Model):
    produto_global_id = models.BigIntegerField(
        null=True,
        blank=True,
        db_index=True,
        verbose_name="ID do produto no catálogo central"
    )
    imagem = models.ImageField(null=True, blank=True)
    nome = models.CharField(max_length=200, null=True, blank=True)
    preco = models.DecimalField(max_digits=10, max_length=10, decimal_places=2)
    ativo = models.BooleanField(default=True)
    categoria = models.ForeignKey(
        Categoria, null=True, blank=True, on_delete=models.SET_NULL
    )
    tipo = models.ForeignKey(
        Tipo, null=True, blank=True, on_delete=models.SET_NULL
    )

    @property
    def imagem_exibicao(self):
        if self.imagem:
            return self.imagem.url

        if self.produto_global_id:
            from catalogo.models import ProdutoGlobal
            item = ProdutoGlobal.objects.using("catalogo").filter(
                pk=self.produto_global_id
            ).only("imagem_local").first()

            if item and item.imagem_local:
                return "/catalogo-images/" + item.imagem_local

        return ""

    def __str__(self):
        return f"Nome:{self.nome}, Categoria:{self.categoria}, Tipo:{self.tipo}, Preço:{self.preco}"


class Cor(models.Model):
    nome = models.CharField(max_length=200, null=True, blank=True)
    codigo = models.CharField(max_length=200, null=True, blank=True)

    def __str__(self):
        return str(self.nome)


class ItemEstoque(models.Model):
    produto = models.ForeignKey(
        Produto, null=True, blank=True, on_delete=models.SET_NULL
    )
    cor = models.ForeignKey(
        Cor, null=True, blank=True, on_delete=models.SET_NULL
    )
    tamanho = models.CharField(max_length=200, null=True, blank=True)
    quantidade = models.IntegerField(default=0)

    def __str__(self):
        produto = self.produto.nome if self.produto else "Sem produto"
        cor = self.cor.nome if self.cor else "Sem cor"
        tamanho = self.tamanho or "Sem tamanho"
        return f"{produto}, Tamanho: {tamanho}, Cor: {cor}"


class Endereco(models.Model):
    rua = models.CharField(max_length=400, null=True, blank=True)
    numero = models.CharField(max_length=30, null=True, blank=True)
    complemento = models.CharField(max_length=200, null=True, blank=True)
    bairro = models.CharField(max_length=200, null=True, blank=True)
    cep = models.CharField(max_length=200, null=True, blank=True)
    cidade = models.CharField(max_length=200, null=True, blank=True)
    estado = models.CharField(max_length=200, null=True, blank=True)
    cliente = models.ForeignKey(
        Cliente, null=True, blank=True, on_delete=models.SET_NULL
    )

    def __str__(self):
        return f"{self.rua or 'Endereço'} - {self.numero or 'S/N'}, {self.cidade or ''}"


class Pedido(models.Model):

    class FormaPagamento(models.TextChoices):
        PIX = "pix", "PIX"
        CARTAO = "cartao", "Cartão"
        CREDIARIO = "crediario", "Crediário"

    class Status(models.TextChoices):
        AGUARDANDO = "aguardando", "Aguardando envio"
        ENVIADO = "enviado", "Enviado pelo WhatsApp"
        EM_ATENDIMENTO = "atendimento", "Em atendimento"
        CONCLUIDO = "concluido", "Concluído"
        CANCELADO = "cancelado", "Cancelado"

    cliente = models.ForeignKey(
        Cliente, null=True, blank=True, on_delete=models.SET_NULL
    )
    finalizado = models.BooleanField(default=False)
    codigo_transacao = models.CharField(max_length=200, null=True, blank=True)
    endereco = models.ForeignKey(
        Endereco, null=True, blank=True, on_delete=models.SET_NULL
    )
    data_finalizacao = models.DateTimeField(null=True, blank=True)

    valor_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    forma_pagamento = models.CharField(
        max_length=20,
        choices=FormaPagamento.choices,
        blank=True,
        default=""
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.AGUARDANDO
    )
    observacoes = models.TextField(blank=True, default="")
    data_criacao = models.DateTimeField(default=timezone.now, editable=False)

    def __str__(self):
        return f"Pedido #{self.pk} - {self.cliente or 'Sem cliente'}"


class ItensPedido(models.Model):
    itemestoque = models.ForeignKey(
        ItemEstoque, null=True, blank=True, on_delete=models.SET_NULL
    )
    quantidade = models.IntegerField(default=0)
    pedido = models.ForeignKey(
        Pedido, null=True, blank=True, on_delete=models.SET_NULL
    )

    # Dados históricos: preservam o pedido mesmo se o produto mudar.
    produto_nome = models.CharField(max_length=200, blank=True, default="")
    variacao = models.CharField(max_length=300, blank=True, default="")
    preco_unitario = models.DecimalField(
        max_digits=12, decimal_places=2, default=0
    )
    subtotal = models.DecimalField(
        max_digits=12, decimal_places=2, default=0
    )

    def __str__(self):
        return f"{self.produto_nome or 'Item'} - Qtd: {self.quantidade}"


class ConfiguracaoLoja(models.Model):
    chave_pix = models.CharField(max_length=300, blank=True, default="")
    titular_pix = models.CharField(max_length=200, blank=True, default="")
    cnpj = models.CharField(max_length=20, blank=True, default="")
    link_cartao = models.URLField(max_length=500, blank=True, default="")
    whatsapp_number = models.CharField(max_length=30, blank=True, default="")
    atualizado_em = models.DateTimeField(auto_now=True)

    def __str__(self):
        return "Configurações de pagamento da loja"


class Banner(models.Model):
    imagem = models.ImageField(null=True, blank=True)
    link_destino = models.CharField(max_length=400, null=True, blank=True)
    ativo = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.link_destino}, Ativo: {self.ativo}"
