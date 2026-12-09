from django.contrib import admin, messages
from django.urls import path, reverse
from django.shortcuts import render, redirect
from django.db.models import Q
from django.db import transaction
from decimal import Decimal
from catalogo.models import ProdutoGlobal
from .models import (
    Produto, ItemEstoque, Cliente, Categoria, Tipo,
    Endereco, Pedido, ItensPedido, Banner, Cor,
    ConfiguracaoLoja
)


class ItemEstoqueInline(admin.TabularInline):
    model = ItemEstoque
    extra = 1



@admin.register(Produto)
class ProdutoAdmin(admin.ModelAdmin):
    list_display = (
        'nome', 'preco', 'categoria', 'tipo', 'ativo',
        'produto_global_id'
    )
    list_filter = ('ativo', 'categoria', 'tipo')
    search_fields = ('nome',)
    inlines = [ItemEstoqueInline]
    change_list_template = "admin/loja/produto/change_list.html"

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                "buscar-catalogo/",
                self.admin_site.admin_view(self.buscar_catalogo),
                name="loja_produto_buscar_catalogo",
            ),
            path(
                "importar-todos-catalogo/",
                self.admin_site.admin_view(self.importar_todos_catalogo),
                name="loja_produto_importar_todos_catalogo",
            ),
        ]
        return custom_urls + urls


    def importar_todos_catalogo(self, request):
        existentes = set(
            Produto.objects.exclude(produto_global_id=None)
            .values_list("produto_global_id", flat=True)
        )

        lote = []
        importados = 0

        with transaction.atomic():
            catalogo = (
                ProdutoGlobal.objects.using("catalogo")
                .all()
                .values("id", "nome")
                .iterator(chunk_size=1000)
            )

            for item in catalogo:
                if item["id"] in existentes:
                    continue

                lote.append(
                    Produto(
                        produto_global_id=item["id"],
                        nome=(item["nome"] or "")[:200],
                        preco=Decimal("0.00"),
                        ativo=False,
                    )
                )

                if len(lote) >= 500:
                    Produto.objects.bulk_create(lote, batch_size=500)
                    ids = [p.produto_global_id for p in lote]
                    criados = Produto.objects.filter(
                        produto_global_id__in=ids
                    ).only("id")

                    ItemEstoque.objects.bulk_create(
                        [
                            ItemEstoque(produto_id=p.id, quantidade=10)
                            for p in criados
                        ],
                        batch_size=500,
                    )
                    importados += len(lote)
                    lote = []

            if lote:
                Produto.objects.bulk_create(lote, batch_size=500)
                ids = [p.produto_global_id for p in lote]
                criados = Produto.objects.filter(
                    produto_global_id__in=ids
                ).only("id")

                ItemEstoque.objects.bulk_create(
                    [
                        ItemEstoque(produto_id=p.id, quantidade=10)
                        for p in criados
                    ],
                    batch_size=500,
                )
                importados += len(lote)

        self.message_user(
            request,
            f"{importados} produtos importados como inativos, com estoque inicial de 10 unidades."
        )
        return redirect("admin:loja_produto_changelist")

    def buscar_catalogo(self, request):
        if request.method == "POST":
            produto_id = request.POST.get("produto_id")

            try:
                global_produto = ProdutoGlobal.objects.using(
                    "catalogo"
                ).get(pk=produto_id)
            except (ProdutoGlobal.DoesNotExist, ValueError, TypeError):
                self.message_user(
                    request, "Produto do catálogo não encontrado.",
                    level=messages.ERROR
                )
                return redirect("admin:loja_produto_buscar_catalogo")

            produto = Produto.objects.filter(
                produto_global_id=global_produto.pk
            ).first()

            if produto is None:
                produto = Produto.objects.create(
                    produto_global_id=global_produto.pk,
                    nome=global_produto.nome[:200],
                    preco=Decimal("0.00"),
                    ativo=False,
                )
                self.message_user(
                    request,
                    "Produto vinculado! Informe o preço e o estoque antes de ativá-lo."
                )
            else:
                self.message_user(
                    request, "Esse produto já está cadastrado na loja."
                )

            return redirect(
                reverse("admin:loja_produto_change", args=[produto.pk])
            )

        termo = request.GET.get("q", "").strip()
        resultados = []

        if termo:
            resultados = (
                ProdutoGlobal.objects.using("catalogo")
                .filter(
                    Q(nome__icontains=termo) |
                    Q(ean__icontains=termo) |
                    Q(marca__icontains=termo)
                )
                .order_by("nome")[:50]
            )

        contexto = {
            **self.admin_site.each_context(request),
            "title": "Buscar produtos no catálogo central",
            "termo": termo,
            "resultados": resultados,
            "opts": self.model._meta,
        }
        return render(
            request,
            "admin/loja/produto/buscar_catalogo.html",
            contexto
        )


@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = ('nome', 'telefone', 'email', 'cpf')
    search_fields = ('nome', 'telefone', 'email', 'cpf')


@admin.register(Endereco)
class EnderecoAdmin(admin.ModelAdmin):
    list_display = ('rua', 'numero', 'bairro', 'cidade', 'estado', 'cliente')
    search_fields = ('rua', 'bairro', 'cidade', 'cep', 'cliente__nome')


class ItensPedidoInline(admin.TabularInline):
    model = ItensPedido
    extra = 0
    fields = (
        'produto_nome', 'variacao', 'quantidade',
        'preco_unitario', 'subtotal'
    )


@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'cliente', 'valor_total',
        'forma_pagamento', 'status', 'data_criacao'
    )
    list_filter = ('status', 'forma_pagamento', 'data_criacao')
    search_fields = ('id', 'cliente__nome', 'cliente__telefone')
    readonly_fields = ('data_criacao',)
    inlines = [ItensPedidoInline]


@admin.register(ConfiguracaoLoja)
class ConfiguracaoLojaAdmin(admin.ModelAdmin):
    list_display = (
        'titular_pix', 'chave_pix', 'cnpj',
        'link_cartao', 'whatsapp_number'
    )

    fields = (
        'chave_pix',
        'titular_pix',
        'cnpj',
        'link_cartao',
        'whatsapp_number',
    )

    def has_add_permission(self, request):
        return (
            not ConfiguracaoLoja.objects.exists()
            and super().has_add_permission(request)
        )


admin.site.register(Categoria)
admin.site.register(Tipo)
admin.site.register(Banner)
admin.site.register(Cor)
