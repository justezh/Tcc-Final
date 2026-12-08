import json
import os
import random
import re
import string
import sys
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime
from typing import Annotated, Any, Dict, List, Optional

from fastapi import Depends, FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict
from starlette.exceptions import HTTPException as StarletteHTTPException
from werkzeug.security import check_password_hash, generate_password_hash

# Garante importações relativas à raiz do projeto
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.db import DB_PATH, get_connection, row_to_dict, rows_to_dicts  # noqa: E402
from database.seed import popular_banco  # noqa: E402

FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")
STATIC_DIR = os.path.join(BASE_DIR, "static")

DESCONTO_PIX = 0.10
FATOR_PIX = 1 - DESCONTO_PIX
PARCELAS_MAX = 10


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Roda uma vez ao iniciar o servidor: cria e popula o banco se ele não existir."""
    if not os.path.exists(DB_PATH):
        popular_banco(forcar_recriacao=True)
    yield


DESCRICAO_API = """
API REST da loja **Pombo Tech** (periféricos e hardware novos e usados, com sistema de troca).

**Formato das respostas.** Toda resposta usa o mesmo envelope:

* sucesso: `{"sucesso": true, "mensagem": "...", "dados": ...}`
* erro: `{"sucesso": false, "mensagem": "...", "detalhes": ...}` (o campo `detalhes` é opcional)

**Sessão.** O carrinho, os pedidos e as trocas pertencem a uma sessão anônima, enviada no
cabeçalho `X-Session-ID`. Qualquer texto de letras, números, `_` e `-` serve para testar aqui.

**Ambiente de demonstração.** O checkout é simulado (sandbox) e não processa pagamentos reais.
"""

TAGS = [
    {"name": "Catálogo", "description": "Categorias, filtros progressivos e produtos."},
    {"name": "Carrinho", "description": "Carrinho de compras da sessão atual."},
    {"name": "Pedidos", "description": "Checkout simulado e histórico de pedidos."},
    {"name": "Trocas", "description": "Solicitações de troca (escambo) e avaliação pela loja."},
    {"name": "Autenticação", "description": "Cadastro e login com senha protegida por hash."},
]

app = FastAPI(
    title="Pombo Tech API",
    version="2.0",
    description=DESCRICAO_API,
    openapi_tags=TAGS,
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# ============================================================================
# RESPOSTAS PADRONIZADAS E TRATAMENTO DE ERROS
# ============================================================================

class ApiError(Exception):
    """Erro de negócio/validação que vira o envelope JSON de erro."""

    def __init__(self, mensagem: str, status: int = 400, detalhes: Any = None):
        self.mensagem = mensagem
        self.status = status
        self.detalhes = detalhes


def resposta_sucesso(dados: Any, mensagem: str = "Operação realizada com sucesso.", status: int = 200):
    return JSONResponse(status_code=status, content={"sucesso": True, "mensagem": mensagem, "dados": dados})


def envelope_erro(mensagem: str, status: int, detalhes: Any = None) -> JSONResponse:
    payload: Dict[str, Any] = {"sucesso": False, "mensagem": mensagem}
    if detalhes is not None:
        payload["detalhes"] = detalhes
    return JSONResponse(status_code=status, content=payload)


class Envelope(BaseModel):
    """Envelope de sucesso devolvido por todas as rotas."""

    sucesso: bool = True
    mensagem: str = "Operação realizada com sucesso."
    dados: Any = None


class ErroEnvelope(BaseModel):
    """Envelope de erro devolvido por todas as rotas."""

    sucesso: bool = False
    mensagem: str
    detalhes: Any = None


DESCRICAO_ERROS = {
    400: "Dados inválidos ou incompletos.",
    401: "E-mail ou senha incorretos.",
    404: "Recurso não encontrado.",
    409: "Conflito (estoque esgotado ou e-mail já cadastrado).",
}


def erros(*codigos: int) -> Dict[int | str, Dict[str, Any]]:
    """Monta o bloco `responses` de uma rota, só para a documentação."""
    return {c: {"model": ErroEnvelope, "description": DESCRICAO_ERROS[c]} for c in codigos}


@app.exception_handler(ApiError)
async def tratar_api_error(request: Request, exc: ApiError):
    return envelope_erro(exc.mensagem, exc.status, exc.detalhes)


@app.exception_handler(RequestValidationError)
async def tratar_validacao(request: Request, exc: RequestValidationError):
    """O FastAPI responderia 422 com {"detail": ...}; o front espera o nosso envelope."""
    detalhes = [{"campo": ".".join(str(p) for p in e["loc"]), "erro": e["msg"]} for e in exc.errors()]
    return envelope_erro("Dados da requisição inválidos.", 400, detalhes)


@app.exception_handler(StarletteHTTPException)
async def tratar_http(request: Request, exc: StarletteHTTPException):
    mensagem = "Recurso não encontrado." if exc.status_code == 404 else str(exc.detail)
    return envelope_erro(mensagem, exc.status_code)


# ============================================================================
# FUNÇÕES AUXILIARES
# ============================================================================

@contextmanager
def conexao():
    """Abre o banco, confirma (commit) ao final, desfaz (rollback) em erro e SEMPRE fecha."""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def obter_session_id(
    x_session_id: Annotated[
        Optional[str],
        Header(alias="X-Session-ID", description="Identificador da sessão do visitante (carrinho, pedidos, trocas)."),
    ] = None,
    session_id: Annotated[
        Optional[str], Query(description="Alternativa ao cabeçalho X-Session-ID.")
    ] = None,
) -> str:
    """Lê a sessão do cabeçalho X-Session-ID ou do parâmetro session_id e limpa caracteres perigosos."""
    sid = x_session_id or session_id or "visitante-padrao"
    sid_limpo = re.sub(r"[^a-zA-Z0-9_-]", "", sid)[:64]
    return sid_limpo or "visitante-padrao"


SessionId = Annotated[str, Depends(obter_session_id)]


def formatar_produto(produto_dict: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not produto_dict:
        return {}
    """Deserializa o campo especificacoes_json e calcula valores à vista/parcelado."""
    specs = {}
    if produto_dict.get("especificacoes_json"):
        try:
            specs = json.loads(produto_dict["especificacoes_json"])
        except json.JSONDecodeError:
            specs = {}
    produto_dict["especificacoes"] = specs
    produto_dict.pop("especificacoes_json", None)

    preco = float(produto_dict.get("preco", 0))
    produto_dict["preco_pix"] = round(preco * FATOR_PIX, 2)
    produto_dict["parcelas_max"] = PARCELAS_MAX
    produto_dict["valor_parcela"] = round(preco / PARCELAS_MAX, 2)
    return produto_dict


def gerar_codigo(prefixo: str) -> str:
    """Gera código legível único para pedidos e trocas (ex.: PED-2026-AB12)."""
    sufixo = "".join(random.choices(string.ascii_uppercase + string.digits, k=4))
    return f"{prefixo}-{datetime.now().year}-{sufixo}"


# ============================================================================
# MODELOS DE ENTRADA (Pydantic): descrevem e validam o corpo JSON das requisições
# ============================================================================

class CarrinhoIn(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"produto_id": 3, "quantidade": 1}]})

    produto_id: Optional[int] = None
    quantidade: int = 1
    usuario_id: Optional[int] = None


class PedidoIn(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"cliente_nome": "Maria da Silva", "cliente_email": "maria@exemplo.com", "cliente_cpf": "123.456.789-09", "endereco_entrega": "Rua das Flores, 100, São Paulo - SP", "forma_pagamento": "pix", "parcelas": 1}]})

    cliente_nome: Optional[str] = None
    cliente_email: Optional[str] = None
    cliente_cpf: Optional[str] = None
    endereco_entrega: Optional[str] = None
    forma_pagamento: Optional[str] = "pix"
    parcelas: int = 1
    usuario_id: Optional[int] = None
    produto_direto_id: Optional[int] = None


class TrocaIn(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"solicitante_nome": "João Souza", "solicitante_contato": "(11) 99999-0000", "item_ofertado_nome": "Placa de Vídeo 4GB GDDR5", "item_ofertado_categoria": "gpu", "item_ofertado_estado": "Bom estado", "item_ofertado_descricao": "Funciona perfeitamente, com caixa original.", "produto_desejado_id": 7}]})

    solicitante_nome: Optional[str] = None
    solicitante_contato: Optional[str] = None
    item_ofertado_nome: Optional[str] = None
    item_ofertado_categoria: Optional[str] = None
    item_ofertado_estado: Optional[str] = None
    item_ofertado_descricao: Optional[str] = None
    item_ofertado_foto: Optional[str] = None
    produto_desejado_id: Optional[int] = None
    usuario_id: Optional[int] = None


class TrocaStatusIn(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"status": "em_analise", "observacao_loja": ""}]})

    status: Optional[str] = None
    observacao_loja: Optional[str] = None


class RegistroIn(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"nome": "Maria da Silva", "email": "maria@exemplo.com", "senha": "minhasenha"}]})

    nome: Optional[str] = None
    email: Optional[str] = None
    senha: Optional[str] = None


class LoginIn(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"email": "cliente@pombotech.com.br", "senha": "123456"}]})

    email: Optional[str] = None
    senha: Optional[str] = None


def txt(valor: Optional[str], padrao: str = "") -> str:
    """Texto sem espaços nas pontas; None vira o valor padrão."""
    return (valor if valor is not None else padrao).strip()


# ============================================================================
# CATEGORIAS E FILTROS PROGRESSIVOS
# ============================================================================

@app.get("/api/categorias", response_model=Envelope, tags=["Catálogo"], summary="Listar categorias")
def listar_categorias():
    """Retorna todas as categorias com a contagem de produtos de cada uma."""
    with conexao() as conn:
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
    return resposta_sucesso(rows_to_dicts(rows))


@app.get("/api/filtros/{categoria_slug}", response_model=Envelope, tags=["Catálogo"], summary="Filtros progressivos da categoria", responses=erros(404))
def obter_filtros_por_categoria(categoria_slug: str):
    """Retorna APENAS os filtros relevantes para a categoria escolhida."""
    with conexao() as conn:
        categoria = row_to_dict(
            conn.execute("SELECT * FROM categorias WHERE slug = ?", (categoria_slug,)).fetchone()
        )
        if not categoria:
            raise ApiError("Categoria não encontrada.", 404)
        produtos = rows_to_dicts(
            conn.execute(
                "SELECT condicao, preco, especificacoes_json FROM produtos WHERE categoria_slug = ?",
                (categoria_slug,),
            ).fetchall()
        )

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
            {"chave": chave, "titulo": info["titulo"], "icone": info["icone"], "opcoes": opcoes}
        )

    return resposta_sucesso(
        {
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
            "atributos": grupos_atributos[:3],  # no máximo 3 grupos, para reduzir carga cognitiva
            "preco_min_disponivel": min(precos) if precos else 0,
            "preco_max_disponivel": max(precos) if precos else 0,
        }
    )


# ============================================================================
# PRODUTOS
# ============================================================================

@app.get("/api/produtos", response_model=Envelope, tags=["Catálogo"], summary="Listar produtos com filtros", responses=erros(400))
def listar_produtos(
    categoria: str = "",
    condicao: str = "",
    busca: str = "",
    preco_min: str = "",
    preco_max: str = "",
    atributos: str = "",
):
    """
    Lista produtos com filtros opcionais na query string:
    categoria, condicao, busca, preco_min, preco_max e atributos
    (JSON ou pares chave:valor, ex.: conexao:Bluetooth,microfone:Sim).
    """
    categoria = categoria.strip()
    condicao = condicao.strip().lower()
    busca = busca.strip()
    preco_min = preco_min.strip()
    preco_max = preco_max.strip()
    atributos_raw = atributos.strip()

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
            params.append(float(preco_min))
            query += " AND p.preco >= ?"
        except ValueError:
            raise ApiError("Parâmetro preco_min inválido.", 400)

    if preco_max:
        try:
            params.append(float(preco_max))
            query += " AND p.preco <= ?"
        except ValueError:
            raise ApiError("Parâmetro preco_max inválido.", 400)

    query += " ORDER BY p.destaque DESC, p.id ASC"

    with conexao() as conn:
        rows = conn.execute(query, tuple(params)).fetchall()

    produtos = [formatar_produto(r) for r in rows_to_dicts(rows)]

    if atributos_raw:
        filtros_attr: Dict[str, str] = {}
        if atributos_raw.startswith("{"):
            try:
                filtros_attr = json.loads(atributos_raw)
            except json.JSONDecodeError:
                raise ApiError("Formato JSON inválido em atributos.", 400)
        else:
            for par in atributos_raw.split(","):
                if ":" in par:
                    k, v = par.split(":", 1)
                    filtros_attr[k.strip()] = v.strip()

        if filtros_attr:
            produtos = [
                p
                for p in produtos
                if all(
                    str(p.get("especificacoes", {}).get(k, "")).lower() == str(v).lower()
                    for k, v in filtros_attr.items()
                    if v
                )
            ]

    return resposta_sucesso(produtos)


@app.get("/api/produtos/{produto_id}", response_model=Envelope, tags=["Catálogo"], summary="Detalhar um produto", responses=erros(404))
def detalhar_produto(produto_id: int):
    """Retorna os detalhes completos de um produto específico."""
    with conexao() as conn:
        row = conn.execute(
            """
            SELECT p.*, c.nome AS categoria_nome, c.icone AS categoria_icone
            FROM produtos p
            JOIN categorias c ON c.slug = p.categoria_slug
            WHERE p.id = ?
            """,
            (produto_id,),
        ).fetchone()
    if not row:
        raise ApiError("Produto não encontrado.", 404)
    return resposta_sucesso(formatar_produto(row_to_dict(row)))


# ============================================================================
# CARRINHO
# ============================================================================

@app.get("/api/carrinho", response_model=Envelope, tags=["Carrinho"], summary="Ver o carrinho da sessão")
def obter_carrinho(session_id: SessionId):
    """Lista os itens do carrinho da sessão atual com totais calculados."""
    with conexao() as conn:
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

    itens = rows_to_dicts(rows)
    subtotal = sum(float(i["preco"]) * int(i["quantidade"]) for i in itens)
    return resposta_sucesso(
        {
            "itens": itens,
            "total_itens": sum(int(i["quantidade"]) for i in itens),
            "subtotal": round(subtotal, 2),
            "total_pix": round(subtotal * FATOR_PIX, 2),
        }
    )


@app.post("/api/carrinho", status_code=201, response_model=Envelope, tags=["Carrinho"], summary="Adicionar produto ao carrinho", responses=erros(400, 404, 409))
def adicionar_ao_carrinho(session_id: SessionId, dados: Optional[CarrinhoIn] = None):
    """Adiciona um produto ao carrinho ou incrementa sua quantidade."""
    dados = dados or CarrinhoIn()
    produto_id, quantidade = dados.produto_id, dados.quantidade

    if not produto_id or quantidade < 1:
        raise ApiError("Informe um produto válido e quantidade maior que zero.", 400)

    with conexao() as conn:
        produto = row_to_dict(
            conn.execute("SELECT id, nome, estoque FROM produtos WHERE id = ?", (produto_id,)).fetchone()
        )
        if not produto:
            raise ApiError("Produto não encontrado.", 404)
        if produto["estoque"] < 1:
            raise ApiError("Este produto está esgotado no momento.", 409)

        existente = row_to_dict(
            conn.execute(
                "SELECT id, quantidade FROM carrinho_itens WHERE session_id = ? AND produto_id = ?",
                (session_id, produto_id),
            ).fetchone()
        )
        if existente:
            nova_qtd = min(existente["quantidade"] + quantidade, produto["estoque"])
            conn.execute("UPDATE carrinho_itens SET quantidade = ? WHERE id = ?", (nova_qtd, existente["id"]))
        else:
            conn.execute(
                "INSERT INTO carrinho_itens (session_id, usuario_id, produto_id, quantidade) VALUES (?, ?, ?, ?)",
                (session_id, dados.usuario_id, produto_id, min(quantidade, produto["estoque"])),
            )

    return resposta_sucesso({"produto_id": produto_id}, f"'{produto['nome']}' adicionado ao carrinho.", 201)


@app.delete("/api/carrinho/{item_id}", response_model=Envelope, tags=["Carrinho"], summary="Remover item do carrinho", responses=erros(404))
def remover_do_carrinho(item_id: int, session_id: SessionId):
    """Remove um item específico do carrinho."""
    with conexao() as conn:
        cursor = conn.execute(
            "DELETE FROM carrinho_itens WHERE id = ? AND session_id = ?", (item_id, session_id)
        )
        if cursor.rowcount == 0:
            raise ApiError("Item do carrinho não encontrado.", 404)
    return resposta_sucesso({"id": item_id}, "Item removido do carrinho.")


# ============================================================================
# PEDIDOS (CHECKOUT SIMULADO / SANDBOX)
# ============================================================================

@app.post("/api/pedidos", status_code=201, response_model=Envelope, tags=["Pedidos"], summary="Finalizar compra (sandbox)", responses=erros(400, 409))
def criar_pedido(session_id: SessionId, dados: Optional[PedidoIn] = None):
    """Valida o comprador, baixa o estoque, registra o pedido e limpa o carrinho."""
    dados = dados or PedidoIn()

    cliente_nome = txt(dados.cliente_nome)
    cliente_email = txt(dados.cliente_email)
    cliente_cpf = txt(dados.cliente_cpf)
    endereco_entrega = txt(dados.endereco_entrega)
    forma_pagamento = txt(dados.forma_pagamento, "pix").lower()
    parcelas = dados.parcelas
    compra_direta_id = dados.produto_direto_id

    if len(cliente_nome) < 3:
        raise ApiError("Informe o nome completo do destinatário.", 400)
    if "@" not in cliente_email or "." not in cliente_email:
        raise ApiError("Informe um e-mail válido.", 400)
    if len(re.sub(r"\D", "", cliente_cpf)) < 11:
        raise ApiError("Informe um CPF válido com 11 dígitos.", 400)
    if len(endereco_entrega) < 8:
        raise ApiError("Informe o endereço completo para entrega.", 400)
    if forma_pagamento not in ("pix", "cartao", "boleto"):
        raise ApiError("Forma de pagamento inválida.", 400)

    with conexao() as conn:
        if compra_direta_id:
            prod = row_to_dict(
                conn.execute(
                    "SELECT id AS produto_id, nome, preco, estoque FROM produtos WHERE id = ?",
                    (compra_direta_id,),
                ).fetchone()
            )
            if not prod or prod["estoque"] < 1:
                raise ApiError("Produto indisponível para compra imediata.", 409)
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
            raise ApiError("Não há itens para finalizar o pedido.", 400)

        for item in itens_compra:
            if item["estoque"] < item["quantidade"]:
                raise ApiError(f"Estoque insuficiente para '{item['nome']}'.", 409)

        subtotal = round(sum(float(i["preco"]) * int(i["quantidade"]) for i in itens_compra), 2)
        desconto = round(subtotal * DESCONTO_PIX, 2) if forma_pagamento == "pix" else 0.0
        total = round(subtotal - desconto, 2)
        codigo_pedido = gerar_codigo("PED")
        parcelas_final = parcelas if forma_pagamento == "cartao" else 1

        cursor = conn.execute(
            """
            INSERT INTO pedidos (
                codigo_pedido, session_id, usuario_id, cliente_nome, cliente_email,
                cliente_cpf, endereco_entrega, forma_pagamento, parcelas,
                subtotal, desconto, total, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'confirmado')
            """,
            (codigo_pedido, session_id, dados.usuario_id, cliente_nome, cliente_email, cliente_cpf,
             endereco_entrega, forma_pagamento, parcelas_final, subtotal, desconto, total),
        )
        pedido_id = cursor.lastrowid

        for item in itens_compra:
            conn.execute(
                "INSERT INTO itens_pedido (pedido_id, produto_id, nome_produto, quantidade, preco_unitario)"
                " VALUES (?, ?, ?, ?, ?)",
                (pedido_id, item["produto_id"], item["nome"], item["quantidade"], item["preco"]),
            )
            conn.execute(
                "UPDATE produtos SET estoque = estoque - ? WHERE id = ?",
                (item["quantidade"], item["produto_id"]),
            )

        if not compra_direta_id:
            conn.execute("DELETE FROM carrinho_itens WHERE session_id = ?", (session_id,))

    return resposta_sucesso(
        {
            "pedido_id": pedido_id,
            "codigo_pedido": codigo_pedido,
            "forma_pagamento": forma_pagamento,
            "parcelas": parcelas_final,
            "subtotal": subtotal,
            "desconto": desconto,
            "total": total,
            "itens": itens_compra,
        },
        "Pedido simulado registrado com sucesso!",
        201,
    )


@app.get("/api/pedidos", response_model=Envelope, tags=["Pedidos"], summary="Listar pedidos da sessão")
def listar_pedidos(session_id: SessionId):
    """Lista os pedidos realizados na sessão atual."""
    with conexao() as conn:
        pedidos = rows_to_dicts(
            conn.execute("SELECT * FROM pedidos WHERE session_id = ? ORDER BY id DESC", (session_id,)).fetchall()
        )
        for ped in pedidos:
            ped["itens"] = rows_to_dicts(
                conn.execute("SELECT * FROM itens_pedido WHERE pedido_id = ?", (ped["id"],)).fetchall()
            )
    return resposta_sucesso(pedidos)


# ============================================================================
# TROCAS (ESCAMBO)
# ============================================================================

@app.post("/api/trocas", status_code=201, response_model=Envelope, tags=["Trocas"], summary="Solicitar uma troca", responses=erros(400, 404))
def criar_troca(session_id: SessionId, dados: Optional[TrocaIn] = None):
    """Registra uma nova solicitação de troca (escambo)."""
    dados = dados or TrocaIn()

    solicitante_nome = txt(dados.solicitante_nome)
    solicitante_contato = txt(dados.solicitante_contato)
    item_nome = txt(dados.item_ofertado_nome)
    item_categoria = txt(dados.item_ofertado_categoria)
    item_estado = txt(dados.item_ofertado_estado)
    item_descricao = txt(dados.item_ofertado_descricao)
    item_foto = txt(dados.item_ofertado_foto)
    produto_desejado_id = dados.produto_desejado_id

    if len(solicitante_nome) < 2 or len(solicitante_contato) < 5:
        raise ApiError("Informe seu nome e um telefone ou e-mail para contato.", 400)
    if len(item_nome) < 3 or not item_categoria or not item_estado:
        raise ApiError("Preencha o nome, categoria e estado de conservação do seu item.", 400)
    if len(item_descricao) < 10:
        raise ApiError("Descreva brevemente o estado técnico do seu equipamento (mínimo 10 caracteres).", 400)
    if not produto_desejado_id:
        raise ApiError("Selecione o produto da loja que você deseja receber na troca.", 400)

    with conexao() as conn:
        alvo = conn.execute("SELECT id FROM produtos WHERE id = ?", (produto_desejado_id,)).fetchone()
        if not alvo:
            raise ApiError("Produto desejado não encontrado na loja.", 404)

        codigo_troca = gerar_codigo("TRC")
        cursor = conn.execute(
            """
            INSERT INTO trocas (
                codigo_troca, session_id, usuario_id, solicitante_nome, solicitante_contato,
                item_ofertado_nome, item_ofertado_categoria, item_ofertado_estado,
                item_ofertado_descricao, item_ofertado_foto, produto_desejado_id, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pendente')
            """,
            (codigo_troca, session_id, dados.usuario_id, solicitante_nome, solicitante_contato,
             item_nome, item_categoria, item_estado, item_descricao, item_foto, produto_desejado_id),
        )
        troca_id = cursor.lastrowid

    return resposta_sucesso(
        {"id": troca_id, "codigo_troca": codigo_troca, "status": "pendente"},
        "Solicitação de troca registrada! Acompanhe o status em 'Minhas Trocas'.",
        201,
    )


@app.get("/api/trocas", response_model=Envelope, tags=["Trocas"], summary="Listar trocas (use modo=admin para ver todas)")
def listar_trocas(session_id: SessionId, modo: str = ""):
    """
    Lista as trocas. Com modo=admin retorna todas as da loja; caso contrário,
    as da sessão atual + o exemplo demonstrativo.
    """
    base = """
        SELECT t.*, p.nome AS produto_desejado_nome, p.preco AS produto_desejado_preco,
        p.imagem_url AS produto_desejado_imagem
        FROM trocas t
        JOIN produtos p ON p.id = t.produto_desejado_id
    """
    with conexao() as conn:
        if modo.strip() == "admin":
            rows = conn.execute(base + " ORDER BY t.id DESC").fetchall()
        else:
            rows = conn.execute(
                base + " WHERE t.session_id = ? OR t.session_id = 'demo-session' ORDER BY t.id DESC",
                (session_id,),
            ).fetchall()
    return resposta_sucesso(rows_to_dicts(rows))


@app.patch("/api/trocas/{troca_id}", response_model=Envelope, tags=["Trocas"], summary="Atualizar o status de uma troca (administrativo)", responses=erros(400, 404))
def atualizar_status_troca(troca_id: int, dados: Optional[TrocaStatusIn] = None):
    """Rota administrativa: aprova, coloca em análise ou recusa uma proposta."""
    dados = dados or TrocaStatusIn()
    novo_status = txt(dados.status).lower()
    observacao = txt(dados.observacao_loja)

    if novo_status not in ("pendente", "em_analise", "aceita", "recusada"):
        raise ApiError("Status inválido. Use: pendente, em_analise, aceita ou recusada.", 400)

    mensagens_padrao = {
        "pendente": "Aguardando avaliação técnica da equipe Pombo Tech.",
        "em_analise": "Equipamento em análise de bancada para definição de valor.",
        "aceita": "Proposta aceita! Traga seu equipamento para concluir a troca.",
        "recusada": "Proposta recusada no momento por compatibilidade de estoque.",
    }
    obs_final = observacao or mensagens_padrao[novo_status]

    with conexao() as conn:
        cursor = conn.execute(
            "UPDATE trocas SET status = ?, observacao_loja = ? WHERE id = ?",
            (novo_status, obs_final, troca_id),
        )
        if cursor.rowcount == 0:
            raise ApiError("Solicitação de troca não encontrada.", 404)

    return resposta_sucesso(
        {"id": troca_id, "status": novo_status, "observacao_loja": obs_final},
        f"Status da troca atualizado para '{novo_status}'.",
    )


# ============================================================================
# AUTENTICAÇÃO (REGISTRO E LOGIN COM HASH DE SENHA)
# ============================================================================

@app.post("/api/auth/registro", status_code=201, response_model=Envelope, tags=["Autenticação"], summary="Criar conta", responses=erros(400, 409))
def registrar_usuario(dados: Optional[RegistroIn] = None):
    """Cadastra um novo usuário guardando a senha com hash."""
    dados = dados or RegistroIn()
    nome = txt(dados.nome)
    email = txt(dados.email).lower()
    senha = dados.senha or ""

    if len(nome) < 2:
        raise ApiError("Informe um nome válido.", 400)
    if "@" not in email or "." not in email:
        raise ApiError("Informe um endereço de e-mail válido.", 400)
    if len(senha) < 6:
        raise ApiError("A senha deve ter pelo menos 6 caracteres.", 400)

    with conexao() as conn:
        if conn.execute("SELECT id FROM usuarios WHERE email = ?", (email,)).fetchone():
            raise ApiError("Este e-mail já está cadastrado.", 409)
        cursor = conn.execute(
            "INSERT INTO usuarios (nome, email, senha_hash, is_admin) VALUES (?, ?, ?, 0)",
            (nome, email, generate_password_hash(senha)),
        )
        usuario_id = cursor.lastrowid

    return resposta_sucesso(
        {"id": usuario_id, "nome": nome, "email": email, "is_admin": 0}, "Conta criada com sucesso!", 201
    )


@app.post("/api/auth/login", response_model=Envelope, tags=["Autenticação"], summary="Entrar", responses=erros(400, 401))
def autenticar_usuario(dados: Optional[LoginIn] = None):
    """Autentica um usuário verificando o hash da senha guardada no SQLite."""
    dados = dados or LoginIn()
    email = txt(dados.email).lower()
    senha = dados.senha or ""

    if not email or not senha:
        raise ApiError("Informe e-mail e senha.", 400)

    with conexao() as conn:
        usuario = row_to_dict(conn.execute("SELECT * FROM usuarios WHERE email = ?", (email,)).fetchone())

    if not usuario or not check_password_hash(usuario["senha_hash"], senha):
        raise ApiError("E-mail ou senha incorretos.", 401)

    return resposta_sucesso(
        {"id": usuario["id"], "nome": usuario["nome"], "email": usuario["email"], "is_admin": usuario["is_admin"]},
        f"Bem-vindo(a) de volta, {usuario['nome']}!",
    )


# ============================================================================
# ENTREGA DO FRONT-END (HTML, CSS, JS e imagens)
# ============================================================================

@app.get("/", include_in_schema=False)
def servir_index():
    """Entrega a página principal da loja."""
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.mount("/css", StaticFiles(directory=os.path.join(FRONTEND_DIR, "css")), name="css")
app.mount("/js", StaticFiles(directory=os.path.join(FRONTEND_DIR, "js")), name="js")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host="127.0.0.1", port=5000, reload=True)

app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")