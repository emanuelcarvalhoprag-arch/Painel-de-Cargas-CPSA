#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Base de dados SQLite para Painel de Cargas CPSA.
Armazena os dados em chave-valor (JSON). Notifica listeners para atualizações em tempo real.
"""

import json
import os
import sqlite3
import threading

DB_FILE = os.environ.get('DATABASE_URL', 'painel_cargas.db')
# Render pode passar DATABASE_URL para PostgreSQL; aqui usamos SQLite por defeito
if DB_FILE.startswith('postgres://') or DB_FILE.startswith('postgresql://'):
    DB_FILE = 'painel_cargas.db'

_lock = threading.RLock()
_conn = None
_change_condition = threading.Condition(_lock)


def _get_conn():
    global _conn
    with _lock:
        if _conn is None:
            _conn = sqlite3.connect(DB_FILE, check_same_thread=False)
            _conn.row_factory = sqlite3.Row
            _conn.execute(
                'CREATE TABLE IF NOT EXISTS kv_store (key TEXT PRIMARY KEY, value TEXT, updated_at TEXT)'
            )
            _conn.commit()
        return _conn


def init_db():
    """Inicializa a base de dados e cria a tabela."""
    _get_conn()


def get(key, default=None):
    """Obtém valor por chave. Retorna objeto Python (dict/list). default se não existir."""
    conn = _get_conn()
    with _lock:
        row = conn.execute('SELECT value FROM kv_store WHERE key = ?', (key,)).fetchone()
    if row is None:
        return default
    try:
        return json.loads(row[0])
    except (json.JSONDecodeError, TypeError):
        return row[0] if default is None else default


def set(key, value):
    """Guarda valor (dict/list) na chave. Serializa para JSON."""
    from datetime import datetime
    conn = _get_conn()
    text = json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value
    updated = datetime.utcnow().isoformat() + 'Z'
    with _lock:
        conn.execute(
            'INSERT OR REPLACE INTO kv_store (key, value, updated_at) VALUES (?, ?, ?)',
            (key, text, updated)
        )
        conn.commit()


def notify_data_changed():
    """Acorda todos os clientes à espera de atualizações (SSE)."""
    with _lock:
        _change_condition.notify_all()


def wait_for_change(timeout_sec=45):
    """
    Bloqueia até haver uma atualização ou timeout.
    Usado pelo endpoint SSE. Retorna True se houve notificação, False se timeout.
    """
    with _lock:
        return _change_condition.wait(timeout=timeout_sec)


def migrate_from_files(file_keys):
    """
    Se a BD estiver vazia e existirem ficheiros JSON, importa para a BD.
    file_keys: lista de (key, path)
    """
    for key, path in file_keys:
        if get(key) is not None:
            continue
        if not os.path.exists(path):
            continue
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            set(key, data)
            print(f"[DB] Migrado {path} -> key '{key}'")
        except Exception as e:
            print(f"[DB] Aviso: não foi possível migrar {path}: {e}")
