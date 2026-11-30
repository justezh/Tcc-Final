"""
Script de criação e população inicial (seed) do banco de dados SQLite da Pombo Tech.
Pode ser executado diretamente via: python database/seed.py
"""

import json
import os
import sqlite3
from werkzeug.security import generate_password_hash

# Caminhos absolutos baseados na localização deste script
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "database", "pombo_tech.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "database", "schema.sql")


def popular_banco(forcar_recriacao: bool = True) -> None:
    """Cria as tabelas a partir do schema.sql e insere dados iniciais."""
    if os.path.exists(DB_PATH) and not forcar_recriacao:
        return

    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conexao = sqlite3.connect(DB_PATH)
    cursor = conexao.cursor()

    with open(SCHEMA_PATH, "r", encoding="utf-8") as arquivo_sql:
        cursor.executescript(arquivo_sql.read())

    # 1. Usuários de demonstração (cliente e administrador)
    usuarios = [
        (
            "Estudante Avaliador TCC",
            "cliente@pombotech.com.br",
            generate_password_hash("123456"),
            0,
        ),
        (
            "Equipe Técnica Pombo Tech",
            "admin@pombotech.com.br",
            generate_password_hash("admin123"),
            1,
        ),
    ]
    cursor.executemany(
        "INSERT INTO usuarios (nome, email, senha_hash, is_admin) VALUES (?, ?, ?, ?)",
        usuarios,
    )

    # 2. Categorias de hardware e periféricos
    categorias = [
        ("headset", "Headsets", "Áudio imersivo com e sem fio para jogos e chamadas.", ""),
        ("teclado", "Teclados", "Teclados mecânicos e compactos de alta resposta.", ""),
        ("mouse", "Mouses", "Precisão óptica e ergonomia leve.", ""),
        ("monitor", "Monitores", "Telas de alta taxa de atualização e fidelidade.", ""),
        ("ssd", "Armazenamento SSD", "Velocidade NVMe e SATA para boot instantâneo.", ""),
        ("ram", "Memória RAM", "Módulos DDR4 e DDR5 testados.", ""),
        ("gpu", "Placas de Vídeo", "GPUs dedicadas novas e seminovas revisadas.", ""),
        ("fonte", "Fontes de Alimentação", "Energia estável com certificação de eficiência.", ""),
        ("gabinete", "Gabinetes", "Fluxo de ar otimizado e painel lateral limpo.", ""),
        ("webcam", "Webcams", "Captura em alta definição para aulas e reuniões.", ""),
    ]
    cursor.executemany(
        "INSERT INTO categorias (slug, nome, descricao, icone) VALUES (?, ?, ?, ?)",
        categorias,
    )

    # 3. 10 Produtos genéricos (mistura de novos e usados, sem marcas reais)
    produtos = [
        (
            "Headset Bluetooth Studio Pro 7.1",
            "Headset circumaural sem fio com baixa latência, almofadas em espuma viscoelástica e microfone destacável com cancelamento de ruído.",
            "headset",
            "novo",
            "Lacrado de fábrica • Garantia de 12 meses",
            289.90,
            14,
            "/static/img/produtos/headset.png",
            json.dumps(
                {
                    "conexao": "Bluetooth",
                    "microfone": "Sim",
                    "iluminacao": "Sem RGB",
                    "autonomia": "32 horas",
                },
                ensure_ascii=False,
            ),
            1,
        ),
        (
            "Teclado Mecânico Compacto 75% Switch Tátil",
            "Teclado mecânico layout ABNT2 com switches táteis silenciosos, teclas em PBT duplo e cabo USB-C removível.",
            "teclado",
            "novo",
            "Lacrado de fábrica • Garantia de 12 meses",
            349.00,
            9,
            "/static/img/produtos/teclado.png",
            json.dumps(
                {
                    "switch": "Tátil",
                    "formato": "75% Compacto",
                    "conexao": "USB-C",
                    "layout": "ABNT2",
                },
                ensure_ascii=False,
            ),
            1,
        ),
        (
            "Mouse Gamer Óptico Ultraleve 16000 DPI",
            "Mouse simétrico de 62g com sensor óptico de alta precisão, 6 botões programáveis e cabo paracord flexível.",
            "mouse",
            "novo",
            "Lacrado de fábrica • Garantia de 12 meses",
            179.90,
            18,
            "/static/img/produtos/mouse.png",
            json.dumps(
                {
                    "conexao": "Com Fio USB",
                    "dpi": "16000 DPI",
                    "peso": "62g",
                    "ergonomia": "Ambidestro",
                },
                ensure_ascii=False,
            ),
            1,
        ),
        (
            "Monitor IPS 24\" Full HD 144Hz 1ms",
            "Monitor plano de 23.8 polegadas com painel IPS antirreflexo, bordas ultrafinas, FreeSync e ajuste de inclinação.",
            "monitor",
            "novo",
            "Lacrado de fábrica • Garantia de 12 meses",
            899.00,
            6,
            "/static/img/produtos/monitor.png",
            json.dumps(
                {
                    "painel": "IPS",
                    "frequencia": "144Hz",
                    "resolucao": "Full HD (1080p)",
                    "entradas": "HDMI + DisplayPort",
                },
                ensure_ascii=False,
            ),
            1,
        ),
        (
            "SSD 480GB SATA III Alta Velocidade",
            "Unidade de estado sólido de 2.5 polegadas com leitura de até 540 MB/s e gravação de 490 MB/s. Ideal para revitalizar notebooks e desktops.",
            "ssd",
            "novo",
            "Lacrado de fábrica • Garantia de 36 meses",
            219.90,
            22,
            "/static/img/produtos/ssd.png",
            json.dumps(
                {
                    "interface": "SATA III",
                    "capacidade": "480GB",
                    "leitura": "540 MB/s",
                    "formato": "2.5 polegadas",
                },
                ensure_ascii=False,
            ),
            1,
        ),
        (
            "Memória RAM 8GB DDR4 3200MHz",
            "Módulo UDIMM DDR4 com dissipador de alumínio discreto em preto fosco. Testado em bancada com MemTest86 sem erros.",
            "ram",
            "usado",
            "Seminovo • 100% testado em bancada • 90 dias de garantia",
            129.90,
            11,
            "/static/img/produtos/ram.png",
            json.dumps(
                {
                    "geracao": "DDR4",
                    "capacidade": "8GB",
                    "frequencia": "3200MHz",
                    "latencia": "CL16",
                },
                ensure_ascii=False,
            ),
            1,
        ),
        (
            "Placa de Vídeo Dual Fan 8GB GDDR6 (Usada Revisada)",
            "GPU dedicada para jogos em 1080p e edição de vídeo. Pasta térmica recém-substituída, limpeza interna completa e teste de estresse aprovado.",
            "gpu",
            "usado",
            "Usado Revisado • Pasta térmica nova • 90 dias de garantia",
            1149.00,
            3,
            "/static/img/produtos/gpu.png",
            json.dumps(
                {
                    "vram": "8GB GDDR6",
                    "refrigeracao": "Dual Fan",
                    "saidas": "3x DP + 1x HDMI",
                    "consumo": "130W TDP",
                },
                ensure_ascii=False,
            ),
            1,
        ),
        (
            "Fonte ATX 500W 80 Plus Bronze PFC Ativo",
            "Fonte de alimentação silenciosa com ventoinha de 120mm, cabos flat pretos e proteções contra sobretensão e curto-circuito.",
            "fonte",
            "usado",
            "Seminovo • Testada com load tester • 90 dias de garantia",
            209.00,
            5,
            "/static/img/produtos/fonte.png",
            json.dumps(
                {
                    "potencia": "500W",
                    "certificacao": "80 Plus Bronze",
                    "cabeamento": "Fixo Flat",
                    "pfc": "PFC Ativo",
                },
                ensure_ascii=False,
            ),
            1,
        ),
        (
            "Gabinete Mid-Tower Minimalista Frente Mesh",
            "Gabinete ATX com painel frontal perfurado para máximo fluxo de ar, lateral em vidro temperado e filtro de poeira magnético.",
            "gabinete",
            "novo",
            "Lacrado de fábrica • Acompanha 2 fans 120mm",
            279.00,
            7,
            "/static/img/produtos/gabinete.png",
            json.dumps(
                {
                    "formato": "Mid-Tower ATX",
                    "lateral": "Vidro Temperado",
                    "frente": "Mesh Ventilado",
                    "fans_inclusas": "2x 120mm",
                },
                ensure_ascii=False,
            ),
            1,
        ),
        (
            "Webcam Full HD 1080p 60fps com Tampa de Privacidade",
            "Câmera USB plug-and-play com foco automático, microfone estéreo embutido, clipe universal e tampa física deslizante.",
            "webcam",
            "usado",
            "Seminovo • Lente impecável sem riscos • 90 dias de garantia",
            159.00,
            4,
            "/static/img/produtos/webcam.png",
            json.dumps(
                {
                    "resolucao": "1080p Full HD",
                    "taxa_quadros": "60fps",
                    "microfone": "Sim",
                    "privacidade": "Tampa Física",
                },
                ensure_ascii=False,
            ),
            1,
        ),
    ]

    cursor.executemany(
        """
        INSERT INTO produtos (
            nome, descricao, categoria_slug, condicao, estado_detalhe,
            preco, estoque, imagem_url, especificacoes_json, destaque
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        produtos,
    )

    # 4. Uma solicitação de troca (escambo) de exemplo já registrada para demonstração
    cursor.execute(
        """
        INSERT INTO trocas (
            codigo_troca, session_id, usuario_id, solicitante_nome, solicitante_contato,
            item_ofertado_nome, item_ofertado_categoria, item_ofertado_estado,
            item_ofertado_descricao, item_ofertado_foto, produto_desejado_id,
            status, observacao_loja
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "TRC-2026-001",
            "demo-session",
            1,
            "Estudante Avaliador TCC",
            "(11) 99999-0000",
            "Placa de Vídeo 4GB GDDR5 Antiga",
            "gpu",
            "Bom estado",
            "Funcionando perfeitamente, usada apenas para estudos e jogos leves. Acompanha caixa original.",
            "",
            7,
            "em_analise",
            "Recebemos sua proposta! Nossa bancada está avaliando o abatimento de valor na troca.",
        ),
    )

    conexao.commit()
    conexao.close()
    print(f"[OK] Banco de dados Pombo Tech criado e populado em: {DB_PATH}")


if __name__ == "__main__":
    popular_banco(forcar_recriacao=True)
