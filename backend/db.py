"""
Módulo de acesso ao banco de dados SQLite da Pombo Tech.
Fornece conexões seguras com row_factory configurado para dicionários.
"""

import os
import sqlite3
from typing import Any, Dict, List, Optional

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "database", "pombo_tech.db")


def get_connection() -> sqlite3.Connection:
    """Abre conexão com o SQLite habilitando chaves estrangeiras e retorno por nome de coluna."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def rows_to_dicts(rows: List[sqlite3.Row]) -> List[Dict[str, Any]]:
    """Converte uma lista de sqlite3.Row em uma lista de dicionários Python serializáveis."""
    return [dict(row) for row in rows]


def row_to_dict(row: Optional[sqlite3.Row]) -> Optional[Dict[str, Any]]:
    """Converte um único sqlite3.Row em dicionário Python ou None."""
    return dict(row) if row is not None else None
