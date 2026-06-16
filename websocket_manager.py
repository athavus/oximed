"""
websocket_manager.py — Gerenciador de conexões WebSocket.

Consome leituras filtradas do EventBus e faz broadcast em tempo
real para todos os clientes WebSocket conectados.
"""

import asyncio
import json
import logging

from fastapi import WebSocket

from config import TOPIC_FILTERED_READING
from event_bus import EventBus
from models import FilteredReading

logger = logging.getLogger(__name__)


class WebSocketManager:
    """
    Gerencia conexões WebSocket e broadcast de dados filtrados.

    Mantém um set de clientes ativos. Remove automaticamente
    clientes que desconectaram ao detectar erro no envio.
    """

    def __init__(self, event_bus: EventBus) -> None:
        self._event_bus = event_bus
        self._clients: set[WebSocket] = set()
        self._queue = self._event_bus.subscribe(TOPIC_FILTERED_READING)
        self._running = False

    async def connect(self, websocket: WebSocket) -> None:
        """Aceita e registra uma nova conexão WebSocket."""
        await websocket.accept()
        self._clients.add(websocket)
        logger.info("Cliente WebSocket conectado (total: %d)", len(self._clients))

    def disconnect(self, websocket: WebSocket) -> None:
        """Remove um cliente WebSocket desconectado."""
        self._clients.discard(websocket)
        logger.info("Cliente WebSocket desconectado (total: %d)", len(self._clients))

    async def _broadcast(self, data: dict) -> None:
        """Envia dados para todos os clientes conectados."""
        if not self._clients:
            return

        payload = json.dumps(data)
        disconnected: list[WebSocket] = []

        for client in self._clients.copy():
            try:
                await client.send_text(payload)
            except Exception:
                disconnected.append(client)

        for client in disconnected:
            self._clients.discard(client)

    async def run(self) -> None:
        """Loop de broadcast: consome leituras filtradas e envia aos clientes."""
        self._running = True
        logger.info("Broadcast WebSocket iniciado.")

        while self._running:
            try:
                reading: FilteredReading = await asyncio.wait_for(self._queue.get(), timeout=2.0)
                await self._broadcast({
                    "spo2": reading.spo2,
                    "bpm": reading.bpm,
                    "timestamp": reading.timestamp.isoformat(),
                })
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error("Erro no broadcast WebSocket: %s", e)

    def stop(self) -> None:
        """Para o loop de broadcast."""
        self._running = False
        logger.info("Broadcast WebSocket parado.")
