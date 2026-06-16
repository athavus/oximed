"""
event_bus.py — Barramento de eventos assíncrono (Observer/PubSub).

Desacopla produtores (BLE) de consumidores (filtro, banco, alertas, WebSocket).
Cada subscriber recebe uma asyncio.Queue dedicada para consumo independente.
"""

import asyncio
import logging
from typing import Any

logger = logging.getLogger(__name__)


class EventBus:
    """
    PubSub assíncrono com filas dedicadas por subscriber.

    Uso:
        bus = EventBus()
        fila = bus.subscribe("raw_reading")
        bus.publish("raw_reading", dado)
        dado = await fila.get()
    """

    def __init__(self) -> None:
        # Mapa: tópico -> lista de asyncio.Queue
        self._subscribers: dict[str, list[asyncio.Queue]] = {}

    def subscribe(self, topic: str, maxsize: int = 100) -> asyncio.Queue:
        """
        Registra um subscriber no tópico e retorna sua fila dedicada.

        Args:
            topic: Nome do tópico (ex: "raw_reading").
            maxsize: Tamanho máximo da fila (evita acúmulo sem consumo).

        Returns:
            asyncio.Queue dedicada ao subscriber.
        """
        if topic not in self._subscribers:
            self._subscribers[topic] = []

        queue: asyncio.Queue = asyncio.Queue(maxsize=maxsize)
        self._subscribers[topic].append(queue)
        logger.debug("Novo subscriber no tópico '%s' (total: %d)", topic, len(self._subscribers[topic]))
        return queue

    def publish(self, topic: str, data: Any) -> None:
        """
        Publica dados para todos os subscribers de um tópico.

        Se a fila de algum subscriber estiver cheia, o dado mais antigo
        é descartado para evitar bloqueio do produtor.
        """
        if topic not in self._subscribers:
            return

        for queue in self._subscribers[topic]:
            if queue.full():
                try:
                    queue.get_nowait()  # Descarta o mais antigo
                except asyncio.QueueEmpty:
                    pass
            try:
                queue.put_nowait(data)
            except asyncio.QueueFull:
                logger.warning("Fila cheia no tópico '%s', dado descartado.", topic)

    def unsubscribe(self, topic: str, queue: asyncio.Queue) -> None:
        """Remove um subscriber de um tópico."""
        if topic in self._subscribers:
            self._subscribers[topic] = [q for q in self._subscribers[topic] if q is not queue]
