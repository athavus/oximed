"""
database_repository.py — Repositório de persistência SQLite (Singleton).

Isola todas as queries SQL da lógica de negócio. Cria tabelas e popula
configurações padrão automaticamente na primeira execução.
"""

import asyncio
import logging
from datetime import datetime
from typing import Optional

import aiosqlite

from config import DATABASE_PATH, TOPIC_FILTERED_READING
from event_bus import EventBus
from models import FilteredReading, AlertConfig

logger = logging.getLogger(__name__)


class DatabaseRepository:
    """
    Repositório SQLite com padrão Singleton.

    Gerencia tabelas: readings, config, alerts.
    Consome leituras filtradas do EventBus para persistência automática.
    """

    _instance: Optional["DatabaseRepository"] = None

    def __new__(cls, *args, **kwargs) -> "DatabaseRepository":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, event_bus: Optional[EventBus] = None) -> None:
        # Evita reinicialização do Singleton
        if hasattr(self, "_initialized"):
            return
        self._initialized = True
        self._event_bus = event_bus
        self._db: Optional[aiosqlite.Connection] = None
        self._queue: Optional[asyncio.Queue] = None
        self._running = False

    async def initialize(self) -> None:
        """Abre conexão, cria tabelas e popula configurações padrão."""
        self._db = await aiosqlite.connect(DATABASE_PATH)
        self._db.row_factory = aiosqlite.Row
        await self._create_tables()
        await self._seed_defaults()

        if self._event_bus:
            self._queue = self._event_bus.subscribe(TOPIC_FILTERED_READING)

        logger.info("Banco de dados inicializado: %s", DATABASE_PATH)

    async def _create_tables(self) -> None:
        """Cria as tabelas caso não existam."""
        await self._db.executescript("""
            CREATE TABLE IF NOT EXISTS readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                spo2 REAL NOT NULL,
                bpm REAL NOT NULL,
                timestamp TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS config (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message TEXT NOT NULL,
                timestamp TEXT NOT NULL
            );
        """)
        await self._db.commit()

    async def _seed_defaults(self) -> None:
        """Popula configurações padrão na primeira execução."""
        defaults = {
            "telegram_token": "",
            "chat_id": "",
            "spo2_min": "92",
            "bpm_min": "50",
            "bpm_max": "120",
            "cooldown_seconds": "300",
        }
        for key, value in defaults.items():
            await self._db.execute(
                "INSERT OR IGNORE INTO config (key, value) VALUES (?, ?)",
                (key, value),
            )
        await self._db.commit()
        logger.info("Configurações padrão verificadas/populadas.")

    # === CRUD: Leituras ===

    async def save_reading(self, reading: FilteredReading) -> None:
        """Persiste uma leitura filtrada."""
        await self._db.execute(
            "INSERT INTO readings (spo2, bpm, timestamp) VALUES (?, ?, ?)",
            (reading.spo2, reading.bpm, reading.timestamp.isoformat()),
        )
        await self._db.commit()

    async def get_readings(self, limit: int = 50, offset: int = 0) -> list[dict]:
        """Retorna as últimas N leituras ordenadas por timestamp desc."""
        cursor = await self._db.execute(
            "SELECT id, spo2, bpm, timestamp FROM readings ORDER BY id DESC LIMIT ? OFFSET ?",
            (limit, offset),
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    # === CRUD: Configuração ===

    async def get_config(self) -> AlertConfig:
        """Retorna a configuração atual como AlertConfig."""
        cursor = await self._db.execute("SELECT key, value FROM config")
        rows = await cursor.fetchall()
        data = {row["key"]: row["value"] for row in rows}
        return AlertConfig(
            telegram_token=data.get("telegram_token", ""),
            chat_id=data.get("chat_id", ""),
            spo2_min=int(data.get("spo2_min", "92")),
            bpm_min=int(data.get("bpm_min", "50")),
            bpm_max=int(data.get("bpm_max", "120")),
            cooldown_seconds=int(data.get("cooldown_seconds", "300")),
        )

    async def update_config(self, config: AlertConfig) -> None:
        """Atualiza a configuração no banco."""
        pairs = {
            "telegram_token": config.telegram_token,
            "chat_id": config.chat_id,
            "spo2_min": str(config.spo2_min),
            "bpm_min": str(config.bpm_min),
            "bpm_max": str(config.bpm_max),
            "cooldown_seconds": str(config.cooldown_seconds),
        }
        for key, value in pairs.items():
            await self._db.execute(
                "INSERT OR REPLACE INTO config (key, value) VALUES (?, ?)",
                (key, value),
            )
        await self._db.commit()
        logger.info("Configuração atualizada.")

    # === CRUD: Alertas ===

    async def save_alert(self, message: str) -> None:
        """Registra um alerta disparado."""
        await self._db.execute(
            "INSERT INTO alerts (message, timestamp) VALUES (?, ?)",
            (message, datetime.now().isoformat()),
        )
        await self._db.commit()

    # === Task de persistência ===

    async def run(self) -> None:
        """Loop que consome leituras filtradas e persiste no banco."""
        if not self._queue:
            logger.warning("Repositório sem EventBus — persistência automática desativada.")
            return

        self._running = True
        logger.info("Persistência automática de leituras iniciada.")

        while self._running:
            try:
                reading: FilteredReading = await asyncio.wait_for(self._queue.get(), timeout=2.0)
                await self.save_reading(reading)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error("Erro ao persistir leitura: %s", e)

    def stop(self) -> None:
        """Para o loop de persistência."""
        self._running = False

    async def close(self) -> None:
        """Fecha a conexão com o banco."""
        self.stop()
        if self._db:
            await self._db.close()
            logger.info("Conexão com banco de dados encerrada.")
