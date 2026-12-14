"""
API REST e Servidor Web da aplicação POMBO TECH.
Desenvolvido em Python com Flask, SQLite3 e respostas JSON padronizadas.
"""

import json
import os
import random
import re
import string
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional

import mercadopago
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from werkzeug.security import check_password_hash, generate_password_hash

# Garante importações relativas à raiz do projeto
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.db import DB_PATH, get_connection, row_to_dict, rows_to_dicts
from database.seed import popular_banco

FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")
STATIC_DIR = os.path.join(BASE_DIR, "static")

app = Flask(__name__, static_folder=STATIC_DIR, static_url_path="/static")
CORS(app)

# Garante que o banco esteja criado e populado na primeira execução
if not os.path.exists(DB_PATH):
    popular_banco(forcar_recriacao=True)


# ============================================================================
# FUNÇÕES AUXILIARES E PADRONIZAÇÃO DE RESPOSTA
# ============================================================================

def resposta_sucesso(dados: Any, mensagem: str = "Operação realizada com sucesso.", status: int = 200):
    """Retorna envelope JSON padronizado para respostas de sucesso."""
    return jsonify({"sucesso": True, "mensagem": mensagem, "dados": dados}), status


def resposta_erro(mensagem: str, status: int = 400, detalhes: Any = None):
    """Retorna envelope JSON padronizado para erros de validação ou negócio."""
    payload: Dict[str, Any] = {"sucesso": False, "mensagem": mensagem}
    if detalhes is not None:
        payload["detalhes"] = detalhes
    return jsonify(payload), status


def obter_session_id() -> str:
    """Extrai o identificador de sessão do cabeçalho X-Session-ID ou query param."""
    sid = request.headers.get("X-Session-ID") or request.args.get("session_id") or "visitante-padrao"
    sid_limpo = re.sub(r"[^a-zA-Z0-9_-]", "", sid)[:64]
    return sid_limpo or "visitante-padrao"


def validar_usuario_id(conn, usuario_id: Any) -> Optional[int]:
    """Garante que o usuario_id existe no banco; caso contrário, retorna None."""
    if usuario_id is None or usuario_id == "":
        return None
    try:
        uid = int(usuario_id)
    except (ValueError, TypeError):
        return None
    row = conn.execute("SELECT id FROM usuarios WHERE id = ?", (uid,)).fetchone()
    return int(row["id"]) if row else None


def formatar_produto(produto_dict: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Deserializa o campo especificacoes_json e calcula valores à vista/parcelado."""
    if not produto_dict:
        return {}
    specs = {}
    if produto_dict.get("especificacoes_json"):
        try:
            specs = json.loads(produto_dict["especificacoes_json"])
        except json.JSONDecodeError:
            specs = {}
    produto_dict["especificacoes"] = specs
    produto_dict.pop("especificacoes_json", None)

    preco = float(produto_dict.get("preco", 0))
    produto_dict["preco_pix"] = round(preco * 0.90, 2)  # 10% de desconto no Pix
    produto_dict["parcelas_max"] = 10
    produto_dict["valor_parcela"] = round(preco / 10, 2)
    return produto_dict


def gerar_codigo(prefixo: str) -> str:
    """Gera código legível único para pedidos e trocas (ex.: PED-2026-AB12)."""
    sufixo = "".join(random.choices(string.ascii_uppercase + string.digits, k=4))
    return f"{prefixo}-{datetime.now().year}-{sufixo}"


# ============================================================================
# ROTAS DE ENTREGA DO FRONT-END (HTML, CSS, JS)
# ============================================================================

@app.route("/")
def servir_index():
    """Entrega a página principal da loja Pombo Tech."""
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/css/<path:filename>")
def servir_css(filename: str):
    """Entrega os arquivos CSS puros da aplicação."""
    return send_from_directory(os.path.join(FRONTEND_DIR, "css"), filename)


@app.route("/js/<path:filename>")
def servir_js(filename: str):
    """Entrega os módulos JavaScript Vanilla da aplicação."""
    return send_from_directory(os.path.join(FRONTEND_DIR, "js"), filename)


# ============================================================================
# ENDPOINTS DE CATEGORIAS E FILTROS PROGRESSIVOS ACESSÍVEIS
# ============================================================================

@app.route("/api/categorias", methods=["GET"])
def listar_categorias():
    """Retorna todas as categorias com a contagem de produtos disponíveis em cada uma."""
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT c.id, c.slug, c.nome, c.descricao, c.icone,
            COUNT(p.id) AS total_produtos
        FROM categorias c
        LEFT JOIN produtos p ON p.categoria_slug = c.slug
        GROUP BY c.id
        ORDER BY c.id ASC
        """
    ).fetchall()
    conn.close()
    return resposta_sucesso(rows_to_dicts(rows))


@app.route("/api/filtros/<categoria_slug>", methods=["GET"])
def obter_filtros_por_categoria(categoria_slug: str):
    """
    Retorna APENAS os filtros relevantes para a categoria escolhida,
    reduzindo sobrecarga cognitiva para usuários com baixa visão ou daltonismo.
    """
    conn = get_connection()
    categoria = row_to_dict(
        conn.execute("SELECT * FROM categorias WHERE slug = ?", (categoria_slug,)).fetchone()
    )
    if not categoria:
        conn.close()
        return resposta_erro("Categoria não encontrada.", 404)

    produtos = rows_to_dicts(
        conn.execute(
            "SELECT condicao, preco, especificacoes_json FROM produtos WHERE categoria_slug = ?",
            (categoria_slug,),
        ).fetchall()
    )
    conn.close()

    atributos_disponiveis: Dict[str, List[str]] = {}
    precos = []

    for prod in produtos:
        precos.append(float(prod["preco"]))
        try:
            specs = json.loads(prod["especificacoes_json"])
            for chave, valor in specs.items():
                atributos_disponiveis.setdefault(chave, [])
                if str(valor) not in atributos_disponiveis[chave]:
                    atributos_disponiveis[chave].append(str(valor))
        except (json.JSONDecodeError, TypeError):
            continue

    mapa_labels = {
        "conexao": {"titulo": "Tipo de Conexão", "icone": "🔌"},
        "microfone": {"titulo": "Possui Microfone", "icone": "🎙️"},
        "iluminacao": {"titulo": "Iluminação", "icone": "💡"},
        "switch": {"titulo": "Tipo de Switch", "icone": "⌨️"},
        "formato": {"titulo": "Formato / Tamanho", "icone": "📐"},
        "layout": {"titulo": "Layout de Teclas", "icone": "🇧🇷"},
        "dpi": {"titulo": "Sensibilidade Máxima", "icone": "🎯"},
        "ergonomia": {"titulo": "Ergonomia", "icone": "✋"},
        "painel": {"titulo": "Tecnologia do Painel", "icone": "🖥️"},
        "frequencia": {"titulo": "Taxa / Frequência", "icone": "⚡"},
        "resolucao": {"titulo": "Resolução", "icone": "🔍"},
        "interface": {"titulo": "Interface", "icone": "🔗"},
        "capacidade": {"titulo": "Capacidade", "icone": "💾"},
        "geracao": {"titulo": "Geração", "icone": "🧬"},
        "vram": {"titulo": "Memória de Vídeo (VRAM)", "icone": "🎮"},
        "refrigeracao": {"titulo": "Refrigeração", "icone": "❄️"},
        "potencia": {"titulo": "Potência", "icone": "🔋"},
        "certificacao": {"titulo": "Certificação", "icone": "🏅"},
        "lateral": {"titulo": "Painel Lateral", "icone": "🪟"},
        "frente": {"titulo": "Painel Frontal", "icone": "🌬️"},
        "taxa_quadros": {"titulo": "Taxa de Quadros", "icone": "🎞️"},
        "privacidade": {"titulo": "Privacidade", "icone": "🛡️"},
    }

    grupos_atributos = []
    for chave, opcoes in atributos_disponiveis.items():
        info = mapa_labels.get(chave, {"titulo": chave.replace("_", " ").title(), "icone": "⚙️"})
        grupos_atributos.append(
            {
                "chave": chave,
                "titulo": info["titulo"],
                "icone": info["icone"],
                "opcoes": opcoes,
            }
        )

    estrutura_filtro = {
        "categoria": categoria,
        "condicoes": [
            {"valor": "novo", "rotulo": "Novo (Lacrado)", "icone": "★"},
            {"valor": "usado", "rotulo": "Usado (Revisado)", "icone": "♻"},
        ],
        "faixas_preco": [
            {"id": "ate-200", "rotulo": "Até R$ 200", "min": 0, "max": 200},
            {"id": "200-500", "rotulo": "R$ 200 a R$ 500", "min": 200, "max": 500},
            {"id": "acima-500", "rotulo": "Acima de R$ 500", "min": 500, "max": 99999},
        ],
        "atributos": grupos_atributos[:3],
        "preco_min_disponivel": min(precos) if precos else 0,
        "preco_max_disponivel": max(precos) if precos else 0,
    }
    return resposta_sucesso(estrutura_filtro)


# ============================================================================
# ENDPOINTS DE PRODUTOS
# ============================================================================

@app.route("/api/produtos", methods=["GET"])
def listar_produtos():
    """Lista produtos com suporte a múltiplos filtros via query params."""
    categoria = request.args.get("categoria", "").strip()
    condicao = request.args.get("condicao", "").strip().lower()
    busca = request.args.get("busca", "").strip()
    preco_min = request.args.get("preco_min", "").strip()
    preco_max = request.args.get("preco_max", "").strip()
    atributos_raw = request.args.get("atributos", "").strip()

    query = """
        SELECT p.*, c.nome AS categoria_nome, c.icone AS categoria_icone
        FROM produtos p
        JOIN categorias c ON c.slug = p.categoria_slug
        WHERE 1=1
    """
    params: List[Any] = []

    if categoria and categoria != "todas":
        query += " AND p.categoria_slug = ?"
        params.append(categoria)

    if condicao in ("novo", "usado"):
        query += " AND p.condicao = ?"
        params.append(condicao)

    if busca:
        query += " AND (p.nome LIKE ? OR p.descricao LIKE ? OR c.nome LIKE ?)"
        termo = f"%{busca}%"
        params.extend([termo, termo, termo])

    if preco_min:
        try:
            query += " AND p.preco >= ?"
            params.append(float(preco_min))
        except ValueError:
            return resposta_erro("Parâmetro preco_min inválido.", 400)

    if preco_max:
        try:
            query += " AND p.preco <= ?"
            params.append(float(preco_max))
        except ValueError:
            return resposta_erro("Parâmetro preco_max inválido.", 400)

    query += " ORDER BY p.destaque DESC, p.id ASC"

    conn = get_connection()
    rows = conn.execute(query, tuple(params)).fetchall()
    conn.close()

    produtos = [formatar_produto(r) for r in rows_to_dicts(rows)]

    if atributos_raw:
        filtros_attr: Dict[str, str] = {}
        if atributos_raw.startswith("{"):
            try:
                filtros_attr = json.loads(atributos_raw)
            except json.JSONDecodeError:
                return resposta_erro("Formato JSON inválido em atributos.", 400)
        else:
            for par in atributos_raw.split(","):
                if ":" in par:
                    k, v = par.split(":", 1)
                    filtros_attr[k.strip()] = v.strip()

        if filtros_attr:
            produtos_filtrados = []
            for p in produtos:
                specs = p.get("especificacoes", {})
                corresponde = all(
                    str(specs.get(k, "")).lower() == str(v).lower()
                    for k, v in filtros_attr.items()
                    if v
                )
                if corresponde:
                    produtos_filtrados.append(p)
            produtos = produtos_filtrados

    return resposta_sucesso(produtos)


@app.route("/api/produtos/<int:produto_id>", methods=["GET"])
def detalhar_produto(produto_id: int):
    """Retorna os detalhes completos de um produto específico."""
    conn = get_connection()
    row = conn.execute(
        """
        SELECT p.*, c.nome AS categoria_nome, c.icone AS categoria_icone
        FROM produtos p
        JOIN categorias c ON c.slug = p.categoria_slug
        WHERE p.id = ?
        """,
        (produto_id,),
    ).fetchone()
    conn.close()

    if not row:
        return resposta_erro("Produto não encontrado.", 404)

    return resposta_sucesso(formatar_produto(row_to_dict(row)))


# ============================================================================
# ENDPOINTS DO CARRINHO DE COMPRAS
# ============================================================================

@app.route("/api/carrinho", methods=["GET"])
def obter_carrinho():
    """Lista os itens do carrinho da sessão atual com totais calculados."""
    session_id = obter_session_id()
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT ci.id, ci.produto_id, ci.quantidade,
            p.nome, p.preco, p.condicao, p.estoque, p.imagem_url, p.categoria_slug
        FROM carrinho_itens ci
        JOIN produtos p ON p.id = ci.produto_id
        WHERE ci.session_id = ?
        ORDER BY ci.id DESC
        """,
        (session_id,),
    ).fetchall()
    conn.close()

    itens = rows_to_dicts(rows)
    subtotal = sum(float(item["preco"]) * int(item["quantidade"]) for item in itens)
    total_itens = sum(int(item["quantidade"]) for item in itens)

    return resposta_sucesso(
        {
            "itens": itens,
            "total_itens": total_itens,
            "subtotal": round(subtotal, 2),
            "total_pix": round(subtotal * 0.90, 2),
        }
    )


@app.route("/api/carrinho", methods=["POST"])
def adicionar_ao_carrinho():
    """Adiciona um produto ao carrinho ou incrementa sua quantidade."""
    dados = request.get_json(silent=True) or {}
    produto_id = dados.get("produto_id")
    try:
        quantidade = int(dados.get("quantidade", 1))
    except (ValueError, TypeError):
        quantidade = 1
    usuario_id = dados.get("usuario_id")
    session_id = obter_session_id()

    if not produto_id or quantidade < 1:
        return resposta_erro("Informe um produto válido e quantidade maior que zero.", 400)

    conn = get_connection()
    produto = row_to_dict(
        conn.execute("SELECT id, nome, estoque FROM produtos WHERE id = ?", (produto_id,)).fetchone()
    )
    if not produto:
        conn.close()
        return resposta_erro("Produto não encontrado.", 404)

    if produto["estoque"] < 1:
        conn.close()
        return resposta_erro("Este produto está esgotado no momento.", 409)

    existente = row_to_dict(
        conn.execute(
            "SELECT id, quantidade FROM carrinho_itens WHERE session_id = ? AND produto_id = ?",
            (session_id, produto_id),
        ).fetchone()
    )

    if existente:
        nova_qtd = min(existente["quantidade"] + quantidade, produto["estoque"])
        conn.execute(
            "UPDATE carrinho_itens SET quantidade = ? WHERE id = ?",
            (nova_qtd, existente["id"]),
        )
    else:
        qtd_final = min(quantidade, produto["estoque"])
        usuario_valido = validar_usuario_id(conn, usuario_id)
        conn.execute(
            """
            INSERT INTO carrinho_itens (session_id, usuario_id, produto_id, quantidade)
            VALUES (?, ?, ?, ?)
            """,
            (session_id, usuario_valido, produto_id, qtd_final),
        )

    conn.commit()
    conn.close()
    return resposta_sucesso({"produto_id": produto_id}, f"'{produto['nome']}' adicionado ao carrinho.", 201)


@app.route("/api/carrinho/<int:item_id>", methods=["DELETE"])
def remover_do_carrinho(item_id: int):
    """Remove um item específico do carrinho."""
    session_id = obter_session_id()
    conn = get_connection()
    cursor = conn.execute(
        "DELETE FROM carrinho_itens WHERE id = ? AND session_id = ?",
        (item_id, session_id),
    )
    conn.commit()
    conn.close()

    if cursor.rowcount == 0:
        return resposta_erro("Item do carrinho não encontrado.", 404)

    return resposta_sucesso({"id": item_id}, "Item removido do carrinho.")


# ============================================================================
# ENDPOINTS DE PEDIDOS (CHECKOUT)
# ============================================================================

@app.route("/api/pedidos", methods=["POST"])
def criar_pedido():
    """
    Valida dados do comprador, baixa estoque no SQLite,
    registra pedido e limpa o carrinho.
    """
    dados = request.get_json(silent=True) or {}
    session_id = obter_session_id()

    cliente_nome = str(dados.get("cliente_nome", "")).strip()
    cliente_email = str(dados.get("cliente_email", "")).strip()
    cliente_cpf = str(dados.get("cliente_cpf", "")).strip()
    endereco_entrega = str(dados.get("endereco_entrega", "")).strip()
    forma_pagamento = str(dados.get("forma_pagamento", "pix")).strip().lower()
    parcelas = int(dados.get("parcelas", 1))
    usuario_id = dados.get("usuario_id")
    compra_direta_id = dados.get("produto_direto_id")

    if len(cliente_nome) < 3:
        return resposta_erro("Informe o nome completo do destinatário.", 400)
    if "@" not in cliente_email or "." not in cliente_email:
        return resposta_erro("Informe um e-mail válido.", 400)
    if len(re.sub(r"\D", "", cliente_cpf)) < 11:
        return resposta_erro("Informe um CPF válido com 11 dígitos.", 400)
    if len(endereco_entrega) < 8:
        return resposta_erro("Informe o endereço completo para entrega.", 400)
    if forma_pagamento not in ("pix", "cartao", "boleto"):
        return resposta_erro("Forma de pagamento inválida.", 400)

    conn = get_connection()
    usuario_valido = validar_usuario_id(conn, usuario_id)

    if compra_direta_id:
        prod = row_to_dict(
            conn.execute(
                "SELECT id AS produto_id, nome, preco, estoque FROM produtos WHERE id = ?",
                (compra_direta_id,),
            ).fetchone()
        )
        if not prod or prod["estoque"] < 1:
            conn.close()
            return resposta_erro("Produto indisponível para compra imediata.", 409)
        itens_compra = [{**prod, "quantidade": 1}]
    else:
        itens_compra = rows_to_dicts(
            conn.execute(
                """
                SELECT ci.produto_id, ci.quantidade, p.nome, p.preco, p.estoque
                FROM carrinho_itens ci
                JOIN produtos p ON p.id = ci.produto_id
                WHERE ci.session_id = ?
                """,
                (session_id,),
            ).fetchall()
        )

    if not itens_compra:
        conn.close()
        return resposta_erro("Não há itens para finalizar o pedido.", 400)

    for item in itens_compra:
        if item["estoque"] < item["quantidade"]:
            conn.close()
            return resposta_erro(f"Estoque insuficiente para '{item['nome']}'.", 409)

    subtotal = round(sum(float(i["preco"]) * int(i["quantidade"]) for i in itens_compra), 2)
    desconto = round(subtotal * 0.10, 2) if forma_pagamento == "pix" else 0.0
    total = round(subtotal - desconto, 2)
    codigo_pedido = gerar_codigo("PED")

    cursor = conn.execute(
        """
        INSERT INTO pedidos (
            codigo_pedido, session_id, usuario_id, cliente_nome, cliente_email,
            cliente_cpf, endereco_entrega, forma_pagamento, parcelas,
            subtotal, desconto, total, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'confirmado')
        """,
        (
            codigo_pedido,
            session_id,
            usuario_valido,
            cliente_nome,
            cliente_email,
            cliente_cpf,
            endereco_entrega,
            forma_pagamento,
            parcelas if forma_pagamento == "cartao" else 1,
            subtotal,
            desconto,
            total,
        ),
    )
    pedido_id = cursor.lastrowid

    for item in itens_compra:
        conn.execute(
            """
            INSERT INTO itens_pedido (pedido_id, produto_id, nome_produto, quantidade, preco_unitario)
            VALUES (?, ?, ?, ?, ?)
            """,
            (pedido_id, item["produto_id"], item["nome"], item["quantidade"], item["preco"]),
        )
        conn.execute(
            "UPDATE produtos SET estoque = estoque - ? WHERE id = ?",
            (item["quantidade"], item["produto_id"]),
        )

    if not compra_direta_id:
        conn.execute("DELETE FROM carrinho_itens WHERE session_id = ?", (session_id,))

    conn.commit()
    conn.close()

    return resposta_sucesso(
        {
            "pedido_id": pedido_id,
            "codigo_pedido": codigo_pedido,
            "forma_pagamento": forma_pagamento,
            "parcelas": parcelas if forma_pagamento == "cartao" else 1,
            "subtotal": subtotal,
            "desconto": desconto,
            "total": total,
            "itens": itens_compra,
        },
        "Pedido registrado com sucesso!",
        201,
    )


@app.route("/api/pedidos", methods=["GET"])
def listar_pedidos():
    """Lista os pedidos realizados na sessão atual."""
    session_id = obter_session_id()
    conn = get_connection()
    pedidos = rows_to_dicts(
        conn.execute(
            "SELECT * FROM pedidos WHERE session_id = ? ORDER BY id DESC",
            (session_id,),
        ).fetchall()
    )

    for ped in pedidos:
        ped["itens"] = rows_to_dicts(
            conn.execute(
                "SELECT * FROM itens_pedido WHERE pedido_id = ?",
                (ped["id"],),
            ).fetchall()
        )

    conn.close()
    return resposta_sucesso(pedidos)


# ============================================================================
# ENDPOINTS DE TROCA / ESCAMBO
# ============================================================================

@app.route("/api/trocas", methods=["POST"])
def criar_troca():
    """Registra uma nova solicitação de troca (escambo) no banco de dados."""
    dados = request.get_json(silent=True) or {}
    session_id = obter_session_id()

    solicitante_nome = str(dados.get("solicitante_nome", "")).strip()
    solicitante_contato = str(dados.get("solicitante_contato", "")).strip()
    item_nome = str(dados.get("item_ofertado_nome", "")).strip()
    item_categoria = str(dados.get("item_ofertado_categoria", "")).strip()
    item_estado = str(dados.get("item_ofertado_estado", "")).strip()
    item_descricao = str(dados.get("item_ofertado_descricao", "")).strip()
    item_foto = str(dados.get("item_ofertado_foto", "")).strip()
    produto_desejado_id = dados.get("produto_desejado_id")
    usuario_id = dados.get("usuario_id")

    if len(solicitante_nome) < 2 or len(solicitante_contato) < 5:
        return resposta_erro("Informe seu nome e um telefone ou e-mail para contato.", 400)
    if len(item_nome) < 3 or not item_categoria or not item_estado:
        return resposta_erro("Preencha o nome, categoria e estado de conservação do seu item.", 400)
    if len(item_descricao) < 10:
        return resposta_erro("Descreva brevemente o estado técnico do seu equipamento (mínimo 10 caracteres).", 400)
    if not produto_desejado_id:
        return resposta_erro("Selecione o produto da loja que você deseja receber na troca.", 400)

    conn = get_connection()
    usuario_valido = validar_usuario_id(conn, usuario_id)
    produto_alvo = row_to_dict(
        conn.execute("SELECT id, nome FROM produtos WHERE id = ?", (produto_desejado_id,)).fetchone()
    )
    if not produto_alvo:
        conn.close()
        return resposta_erro("Produto desejado não encontrado na loja.", 404)

    codigo_troca = gerar_codigo("TRC")
    cursor = conn.execute(
        """
        INSERT INTO trocas (
            codigo_troca, session_id, usuario_id, solicitante_nome, solicitante_contato,
            item_ofertado_nome, item_ofertado_categoria, item_ofertado_estado,
            item_ofertado_descricao, item_ofertado_foto, produto_desejado_id, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pendente')
        """,
        (
            codigo_troca,
            session_id,
            usuario_valido,
            solicitante_nome,
            solicitante_contato,
            item_nome,
            item_categoria,
            item_estado,
            item_descricao,
            item_foto,
            produto_desejado_id,
        ),
    )
    troca_id = cursor.lastrowid
    conn.commit()
    conn.close()

    return resposta_sucesso(
        {"id": troca_id, "codigo_troca": codigo_troca, "status": "pendente"},
        "Solicitação de troca registrada! Acompanhe o status em 'Minhas Trocas'.",
        201,
    )


@app.route("/api/trocas", methods=["GET"])
def listar_trocas():
    """
    Lista as solicitações de troca.
    Se modo=admin for informado, retorna todas as trocas da loja para avaliação.
    Caso contrário, retorna as trocas da sessão atual + exemplo demonstrativo.
    """
    modo = request.args.get("modo", "").strip()
    session_id = obter_session_id()

    conn = get_connection()
    if modo == "admin":
        rows = conn.execute(
            """
            SELECT t.*, p.nome AS produto_desejado_nome, p.preco AS produto_desejado_preco,
                p.imagem_url AS produto_desejado_imagem
            FROM trocas t
            JOIN produtos p ON p.id = t.produto_desejado_id
            ORDER BY t.id DESC
            """
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT t.*, p.nome AS produto_desejado_nome, p.preco AS produto_desejado_preco,
                p.imagem_url AS produto_desejado_imagem
            FROM trocas t
            JOIN produtos p ON p.id = t.produto_desejado_id
            WHERE t.session_id = ? OR t.session_id = 'demo-session'
            ORDER BY t.id DESC
            """,
            (session_id,),
        ).fetchall()

    conn.close()
    return resposta_sucesso(rows_to_dicts(rows))


@app.route("/api/trocas/<int:troca_id>", methods=["PATCH"])
def atualizar_status_troca(troca_id: int):
    """Rota administrativa para aprovar, colocar em análise ou recusar uma proposta de escambo."""
    dados = request.get_json(silent=True) or {}
    novo_status = str(dados.get("status", "")).strip().lower()
    observacao = str(dados.get("observacao_loja", "")).strip()

    if novo_status not in ("pendente", "em_analise", "aceita", "recusada"):
        return resposta_erro("Status inválido. Use: pendente, em_analise, aceita ou recusada.", 400)

    mensagens_padrao = {
        "pendente": "Aguardando avaliação técnica da equipe Pombo Tech.",
        "em_analise": "Equipamento em análise de bancada para definição de valor.",
        "aceita": "Proposta aceita! Traga seu equipamento para concluir a troca.",
        "recusada": "Proposta recusada no momento por compatibilidade de estoque.",
    }
    obs_final = observacao or mensagens_padrao[novo_status]

    conn = get_connection()
    cursor = conn.execute(
        "UPDATE trocas SET status = ?, observacao_loja = ? WHERE id = ?",
        (novo_status, obs_final, troca_id),
    )
    conn.commit()
    conn.close()

    if cursor.rowcount == 0:
        return resposta_erro("Solicitação de troca não encontrada.", 404)

    return resposta_sucesso(
        {"id": troca_id, "status": novo_status, "observacao_loja": obs_final},
        f"Status da troca atualizado para '{novo_status}'.",
    )


# ============================================================================
# ENDPOINTS DE AUTENTICAÇÃO (REGISTRO E LOGIN COM HASH DE SENHA)
# ============================================================================

@app.route("/api/auth/registro", methods=["POST"])
def registrar_usuario():
    """Cadastra um novo usuário armazenando a senha com hash seguro."""
    dados = request.get_json(silent=True) or {}
    nome = str(dados.get("nome", "")).strip()
    email = str(dados.get("email", "")).strip().lower()
    senha = str(dados.get("senha", ""))

    if len(nome) < 2:
        return resposta_erro("Informe um nome válido.", 400)
    if "@" not in email or "." not in email:
        return resposta_erro("Informe um endereço de e-mail válido.", 400)
    if len(senha) < 6:
        return resposta_erro("A senha deve ter pelo menos 6 caracteres.", 400)

    conn = get_connection()
    existente = conn.execute("SELECT id FROM usuarios WHERE email = ?", (email,)).fetchone()
    if existente:
        conn.close()
        return resposta_erro("Este e-mail já está cadastrado.", 409)

    senha_hash = generate_password_hash(senha)
    cursor = conn.execute(
        "INSERT INTO usuarios (nome, email, senha_hash, is_admin) VALUES (?, ?, ?, 0)",
        (nome, email, senha_hash),
    )
    usuario_id = cursor.lastrowid
    conn.commit()
    conn.close()

    return resposta_sucesso(
        {"id": usuario_id, "nome": nome, "email": email, "is_admin": 0},
        "Conta criada com sucesso!",
        201,
    )


@app.route("/api/auth/login", methods=["POST"])
def autenticar_usuario():
    """Autentica um usuário verificando o hash da senha armazenada no SQLite."""
    dados = request.get_json(silent=True) or {}
    email = str(dados.get("email", "")).strip().lower()
    senha = str(dados.get("senha", ""))

    if not email or not senha:
        return resposta_erro("Informe e-mail e senha.", 400)

    conn = get_connection()
    usuario = row_to_dict(
        conn.execute("SELECT * FROM usuarios WHERE email = ?", (email,)).fetchone()
    )
    conn.close()

    if not usuario or not check_password_hash(usuario["senha_hash"], senha):
        return resposta_erro("E-mail ou senha incorretos.", 401)

    return resposta_sucesso(
        {
            "id": usuario["id"],
            "nome": usuario["nome"],
            "email": usuario["email"],
            "is_admin": usuario["is_admin"],
        },
        f"Bem-vindo(a) de volta, {usuario['nome']}!",
    )


# ============================================================================
# ENDPOINT DE PAGAMENTO (MERCADO PAGO CHECKOUT PRO)
# ============================================================================


mp_sdk = mercadopago.SDK(os.getenv("MP_ACCESS_TOKEN", "APP_USR-1496607462614263-121223-ab0479aa78669916548e11b026542642-3930154684"))


@app.route("/api/pagamento/preferencia", methods=["POST"])
def criar_preferencia_pagamento():
    """Gera uma sessão real de checkout (Sandbox/Produção) no Mercado Pago."""
    dados = request.get_json(silent=True) or {}
    codigo_pedido = str(dados.get("codigo_pedido", "PED-POMBO")).strip()
    cliente_email = str(dados.get("cliente_email", "")).strip()
    total = float(dados.get("total", 0))

    if total <= 0:
        return resposta_erro("Valor do pedido inválido para pagamento.", 400)

    preferencia = {
        "items": [
            {
                "title": f"Pedido {codigo_pedido} - Pombo Tech",
                "quantity": 1,
                "unit_price": round(total, 2),
                "currency_id": "BRL",
            }
        ],
        "payer": {"email": cliente_email} if cliente_email else {},
        "external_reference": codigo_pedido,
        "back_urls": {
            "success": "http://127.0.0.1:5000/?pagamento=aprovado",
            "failure": "http://127.0.0.1:5000/?pagamento=recusado",
            "pending": "http://127.0.0.1:5000/?pagamento=pendente",
        },
    }

    try:
        resultado = mp_sdk.preference().create(preferencia)
    except Exception as exc:
        return resposta_erro(f"Erro ao conectar com o Mercado Pago: {exc}", 502)

    resposta_mp = resultado.get("response", {})
    checkout_url = resposta_mp.get("sandbox_init_point") or resposta_mp.get("init_point")
    if not checkout_url:
        return resposta_erro("Não foi possível gerar o link de pagamento.", 502, resposta_mp)

    return resposta_sucesso({
        "checkout_url": checkout_url,
        "preference_id": resposta_mp.get("id"),
    })


if __name__ == "__main__":
    print("====================================================")
    print(" POMBO TECH - Servidor rodando em http://127.0.0.1:5000")
    print("====================================================")
    app.run(host="127.0.0.1", port=5000, debug=True)