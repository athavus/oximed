"""
data_filter.py — Filtro de sinais com buffer circular e média móvel.

Consome leituras brutas do EventBus, aplica média móvel das últimas
10 leituras válidas e publica leituras filtradas a cada ~1 segundo.
"""

import asyncio
import logging
from collections import deque
from datetime import datetime

from config import FILTER_BUFFER_SIZE, FILTER_OUTPUT_INTERVAL, TOPIC_RAW_READING, TOPIC_FILTERED_READING
from event_bus import EventBus
from models import RawReading, FilteredReading

logger = logging.getLogger(__name__)


class DataFilter:
    """
    Filtro de média móvel com buffer circular.

    Mantém buffers separados para SpO2 e BPM (deque com maxlen=10).
    Ignora zeros e valores fora do range fisiológico.
    Publica resultado filtrado no EventBus a cada FILTER_OUTPUT_INTERVAL.
    """

    def __init__(self, event_bus: EventBus) -> None:
        self._event_bus = event_bus
        self._spo2_buffer: deque[int] = deque(maxlen=FILTER_BUFFER_SIZE)
        self._bpm_buffer: deque[int] = deque(maxlen=FILTER_BUFFER_SIZE)
        self._queue = self._event_bus.subscribe(TOPIC_RAW_READING)
        self._running = False

    def _is_valid_spo2(self, value: int) -> bool:
        """SpO2 válido: entre 1 e 100."""
        return 1 <= value <= 100

    def _is_valid_bpm(self, value: int) -> bool:
        """BPM válido: entre 20 e 250 (range fisiológico amplo)."""
        return 20 <= value <= 250

    def _calculate_average(self, buffer: deque) -> float:
        """Calcula a média dos valores no buffer."""
        if not buffer:
            return 0.0
        return round(sum(buffer) / len(buffer), 1)

    async def run(self) -> None:
        """
        Loop principal do filtro.

        Drena a fila de leituras brutas continuamente, alimenta os buffers
        e publica a média a cada FILTER_OUTPUT_INTERVAL segundos.
        """
        self._running = True
        logger.info("Filtro de dados iniciado (buffer=%d, intervalo=%.1fs)", FILTER_BUFFER_SIZE, FILTER_OUTPUT_INTERVAL)

        while self._running:
            # Drena todas as leituras disponíveis na fila
            drained = False
            while not self._queue.empty():
                try:
                    reading: RawReading = self._queue.get_nowait()
                    if self._is_valid_spo2(reading.spo2):
                        self._spo2_buffer.append(reading.spo2)
                    if self._is_valid_bpm(reading.bpm):
                        self._bpm_buffer.append(reading.bpm)
                    drained = True
                except asyncio.QueueEmpty:
                    break

            # Publica média se há dados nos buffers
            if self._spo2_buffer or self._bpm_buffer:
                filtered = FilteredReading(
                    spo2=self._calculate_average(self._spo2_buffer),
                    bpm=self._calculate_average(self._bpm_buffer),
                    timestamp=datetime.now(),
                )
                self._event_bus.publish(TOPIC_FILTERED_READING, filtered)

                if drained:
                    logger.debug("Filtrado: SpO2=%.1f%% BPM=%.1f", filtered.spo2, filtered.bpm)

            await asyncio.sleep(FILTER_OUTPUT_INTERVAL)

    def stop(self) -> None:
        """Para o loop do filtro."""
        self._running = False
        logger.info("Filtro de dados parado.")
