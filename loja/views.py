from decimal import Decimal
from urllib.parse import quote

from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.db.models import Prefetch
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .models import (
    Banner, Produto, ItemEstoque, Categoria, Cliente,
    Endereco, Pedido, ItensPedido, ConfiguracaoLoja
)


def _cart_data(request):
    cart = request.session.get("carrinho", {})
    linhas = []
    total = Decimal("0.00")

    for item_id, quantidade in cart.items():
        try:
            item = ItemEstoque.objects.select_related(
                "produto", "cor"
            ).get(pk=int(item_id), produto__ativo=True)

            quantidade = max(1, int(quantidade))
        except (ItemEstoque.DoesNotExist, ValueError, TypeError):
            continue

        if not item.produto:
            continue

        subtotal = item.produto.preco * quantidade

        linhas.append({
            "item": item,
            "produto": item.produto,
            "quantidade": quantidade,
            "subtotal": subtotal,
        })

        total += subtotal

    return linhas, total


def _contexto_carrinho(request):
    linhas, total = _cart_data(request)

    return {
        "linhas_carrinho": linhas,
        "total_carrinho": total,
        "quantidade_carrinho": sum(
            linha["quantidade"] for linha in linhas
        ),
        "whatsapp_number": getattr(settings, "WHATSAPP_NUMBER", ""),
    }


def _preparar_opcoes_produtos(produtos):
    produtos = list(produtos)

    for produto in produtos:
        opcoes = []
        vistos = set()

        for item in produto.estoques_disponiveis:
            chave = (
                item.cor_id,
                (item.tamanho or "").strip().casefold()
            )

            if chave not in vistos:
                vistos.add(chave)
                opcoes.append(item)

        produto.opcoes_estoque = opcoes
        produto.tem_varias_opcoes = len(opcoes) > 1
        produto.item_estoque_unico = opcoes[0] if len(opcoes) == 1 else None

    return produtos


def homepage(request):
    banners = Banner.objects.filter(ativo=True)
    produtos = Produto.objects.filter(
        ativo=True
    ).prefetch_related(Prefetch(
        "itemestoque_set",
        queryset=ItemEstoque.objects.filter(quantidade__gt=0).select_related("cor"),
        to_attr="estoques_disponiveis"
    )).order_by("-id")[:8]

    produtos = _preparar_opcoes_produtos(produtos)

    context = {
        "banners": banners,
        "produtos": produtos,
        **_contexto_carrinho(request),
    }

    return render(request, "homepage.html", context)


def loja(request, nome_categoria=None):
    produtos = Produto.objects.filter(
        ativo=True
    ).select_related("categoria", "tipo").prefetch_related(Prefetch(
        "itemestoque_set",
        queryset=ItemEstoque.objects.filter(quantidade__gt=0).select_related("cor"),
        to_attr="estoques_disponiveis"
    )).order_by("nome")

    if nome_categoria:
        produtos = produtos.filter(categoria__nome=nome_categoria)

    produtos = _preparar_opcoes_produtos(produtos)

    context = {
        "produtos": produtos,
        "categorias": Categoria.objects.all().order_by("nome"),
        "categoria_atual": nome_categoria,
        **_contexto_carrinho(request),
    }

    return render(request, "loja.html", context)


def ver_produto(request, id_produto):
    produto = get_object_or_404(
        Produto, id=id_produto, ativo=True
    )

    itens_estoque = ItemEstoque.objects.filter(
        produto=produto,
        quantidade__gt=0
    ).select_related("cor")

    context = {
        "produto": produto,
        "itens_estoque": itens_estoque,
        "tem_estoque": itens_estoque.exists(),
        **_contexto_carrinho(request),
    }

    return render(request, "ver_produto.html", context)


@require_POST
def adicionar_carrinho(request):
    item_id = request.POST.get("item_estoque")
    quantidade = request.POST.get("quantidade", "1")

    item = get_object_or_404(
        ItemEstoque,
        pk=item_id,
        produto__ativo=True,
        quantidade__gt=0
    )

    try:
        quantidade = max(1, int(quantidade))
    except (ValueError, TypeError):
        quantidade = 1

    cart = request.session.get("carrinho", {})
    key = str(item.pk)
    atual = int(cart.get(key, 0))

    cart[key] = min(atual + quantidade, item.quantidade)

    request.session["carrinho"] = cart
    request.session.modified = True

    messages.success(
        request,
        f"{item.produto.nome} foi adicionado ao carrinho."
    )

    pagina_anterior = request.META.get("HTTP_REFERER")

    if pagina_anterior and url_has_allowed_host_and_scheme(
        pagina_anterior,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure()
    ):
        return redirect(pagina_anterior)

    return redirect("loja")


@require_POST
def atualizar_carrinho(request, item_id):
    cart = request.session.get("carrinho", {})
    key = str(item_id)

    item = get_object_or_404(
        ItemEstoque,
        pk=item_id,
        produto__ativo=True
    )

    try:
        quantidade = int(request.POST.get("quantidade", "1"))
    except (ValueError, TypeError):
        quantidade = 1

    if quantidade <= 0:
        cart.pop(key, None)
    else:
        cart[key] = min(quantidade, max(item.quantidade, 1))

    request.session["carrinho"] = cart
    request.session.modified = True

    return redirect("carrinho")


@require_POST
def remover_do_carrinho(request, item_id):
    cart = request.session.get("carrinho", {})
    cart.pop(str(item_id), None)

    request.session["carrinho"] = cart
    request.session.modified = True

    messages.info(request, "Produto removido do carrinho.")

    return redirect("carrinho")


def carrinho(request):
    return render(
        request,
        "carrinho.html",
        _contexto_carrinho(request)
    )


def checkout(request):
    configuracao = ConfiguracaoLoja.objects.first()
    linhas, total = _cart_data(request)

    contexto = {
        **_contexto_carrinho(request),
        "configuracao_loja": configuracao,
        "form_data": request.POST if request.method == "POST" else {},
    }

    # Recupera a confirmação do pedido criado nesta sessão.
    pedido_id = request.GET.get("pedido")

    if request.method == "GET" and pedido_id:
        ultimo = request.session.get("ultimo_pedido_checkout")

        if str(ultimo) == str(pedido_id):
            pedido = Pedido.objects.filter(pk=pedido_id).first()

            if pedido:
                itens = pedido.itenspedido_set.all()

                numero = (
                    configuracao.whatsapp_number
                    if configuracao else ""
                ) or getattr(settings, "WHATSAPP_NUMBER", "")

                numero = "".join(
                    caractere for caractere in str(numero)
                    if caractere.isdigit()
                )

                mensagem = [
                    f"Pedido #{pedido.pk} - {pedido.cliente.nome}",
                    f"Telefone: {pedido.cliente.telefone}",
                    *([f"CPF: {pedido.cliente.cpf}"] if pedido.cliente.cpf else []),
                    *([f"E-mail: {pedido.cliente.email}"] if pedido.cliente.email else []),
                    "",
                    "Produtos:",
                ]

                for item in itens:
                    variacao = (
                        f" ({item.variacao})"
                        if item.variacao else ""
                    )

                    mensagem.append(
                        f"- {item.produto_nome}{variacao} | "
                        f"Qtd: {item.quantidade} | "
                        f"Subtotal: R$ {item.subtotal:.2f}"
                    )

                mensagem.extend([
                    "",
                    f"Total: R$ {pedido.valor_total:.2f}",
                    f"Pagamento: {pedido.get_forma_pagamento_display()}",
                    "",
                    "Gostaria de confirmar a disponibilidade, "
                    "entrega e pagamento deste pedido."
                ])

                endereco = pedido.endereco

                if endereco:
                    mensagem.insert(
                        2,
                        "Entrega: " + ", ".join(filter(None, [
                            f"{endereco.rua}, {endereco.numero}",
                            endereco.complemento,
                            endereco.bairro,
                            endereco.cidade,
                            endereco.estado,
                            endereco.cep,
                        ]))
                    )

                contexto.update({
                    "pedido_confirmacao": pedido,
                    "itens_pedido": itens,
                    "whatsapp_url": (
                        f"https://wa.me/{numero}?text="
                        f"{quote(chr(10).join(mensagem))}"
                        if len(numero) >= 12 else ""
                    ),
                })

                if pedido.forma_pagamento == Pedido.FormaPagamento.PIX:
                    contexto["dados_pix"] = configuracao

                elif pedido.forma_pagamento == Pedido.FormaPagamento.CARTAO:
                    contexto["link_cartao"] = (
                        configuracao.link_cartao
                        if configuracao else ""
                    )

                return render(
                    request,
                    "carrinho.html",
                    contexto
                )

    erro = ""

    if request.method == "POST":

        if not linhas:
            erro = "Seu carrinho está vazio."

        else:
            nome = request.POST.get("nome", "").strip()
            telefone = request.POST.get("telefone", "").strip()

            cpf = "".join(
                c for c in request.POST.get("cpf", "")
                if c.isdigit()
            )

            email = request.POST.get("email", "").strip()

            rua = request.POST.get("rua", "").strip()
            numero_endereco = request.POST.get("numero", "").strip()
            complemento = request.POST.get("complemento", "").strip()
            bairro = request.POST.get("bairro", "").strip()
            cep = request.POST.get("cep", "").strip()
            cidade = request.POST.get("cidade", "").strip()
            estado = request.POST.get("estado", "").strip()

            forma_pagamento = request.POST.get(
                "forma_pagamento", ""
            ).strip()

            observacoes = request.POST.get(
                "observacoes", ""
            ).strip()

            obrigatorios = [
                nome, telefone, rua, numero_endereco
            ]

            if not all(obrigatorios):
                erro = "Preencha todos os campos obrigatórios."

            elif cpf and len(cpf) != 11:
                erro = "Informe um CPF com 11 números."

            elif len("".join(
                c for c in telefone if c.isdigit()
            )) < 10:
                erro = "Informe um telefone com DDD."

            elif forma_pagamento not in Pedido.FormaPagamento.values:
                erro = "Escolha uma forma de pagamento."

            elif (
                forma_pagamento == Pedido.FormaPagamento.PIX
                and not (configuracao and configuracao.chave_pix)
            ):
                erro = "O PIX ainda não foi configurado pela loja."

            elif (
                forma_pagamento == Pedido.FormaPagamento.CARTAO
                and not (configuracao and configuracao.link_cartao)
            ):
                erro = "O link do cartão ainda não foi configurado."

            else:
                numero_whatsapp = (
                    configuracao.whatsapp_number
                    if configuracao else ""
                ) or getattr(settings, "WHATSAPP_NUMBER", "")

                numero_whatsapp = "".join(
                    c for c in str(numero_whatsapp)
                    if c.isdigit()
                )

                if len(numero_whatsapp) < 12:
                    erro = "O WhatsApp da loja não está configurado."

                # Confere o estoque novamente antes de salvar.
                if not erro:
                    for linha in linhas:
                        item_atual = ItemEstoque.objects.filter(
                            pk=linha["item"].pk
                        ).first()

                        if (
                            not item_atual
                            or item_atual.quantidade < linha["quantidade"]
                        ):
                            erro = (
                                f"Estoque insuficiente para "
                                f"{linha['produto'].nome}."
                            )
                            break

                if not erro:

                    with transaction.atomic():

                        # Sem confirmação por SMS, não reutiliza
                        # cadastro antigo somente pelo telefone.
                        cliente = Cliente.objects.create(
                            nome=nome,
                            telefone=telefone,
                            cpf=cpf,
                            email=email or None,
                        )

                        endereco = Endereco.objects.create(
                            rua=rua,
                            numero=numero_endereco,
                            complemento=complemento,
                            bairro=bairro,
                            cep=cep,
                            cidade=cidade,
                            estado=estado,
                            cliente=cliente,
                        )

                        pedido = Pedido.objects.create(
                            cliente=cliente,
                            endereco=endereco,
                            valor_total=total,
                            forma_pagamento=forma_pagamento,
                            observacoes=observacoes,
                            status=Pedido.Status.AGUARDANDO,
                        )

                        for linha in linhas:
                            item = linha["item"]

                            variacao = " / ".join(filter(None, [
                                item.cor.nome if item.cor else "",
                                item.tamanho or "",
                            ]))

                            ItensPedido.objects.create(
                                pedido=pedido,
                                itemestoque=item,
                                quantidade=linha["quantidade"],
                                produto_nome=(
                                    linha["produto"].nome or "Produto"
                                ),
                                variacao=variacao,
                                preco_unitario=linha["produto"].preco,
                                subtotal=linha["subtotal"],
                            )

                    # O pedido já está registrado no banco.
                    request.session["carrinho"] = {}
                    request.session["ultimo_pedido_checkout"] = pedido.pk
                    request.session.modified = True

                    return redirect(
                        f"{reverse('checkout')}?pedido={pedido.pk}"
                    )

    contexto["erro_checkout"] = erro

    return render(
        request,
        "carrinho.html",
        contexto
    )


def minhaconta(request):
    return render(
        request,
        "usuario/minhaconta.html",
        _contexto_carrinho(request)
    )


def login(request):
    return render(
        request,
        "usuario/login.html",
        _contexto_carrinho(request)
    )
