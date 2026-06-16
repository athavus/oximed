"""
alert_engine.py — Motor de alertas baseado em thresholds.

Consome leituras filtradas do EventBus, compara contra limites
configuráveis e dispara alertas via TelegramNotifier quando violados.
"""

import asyncio
import logging

from config import TOPIC_FILTERED_READING
from database_repository import DatabaseRepository
from event_bus import EventBus
from models import FilteredReading
from telegram_notifier import TelegramNotifier

logger = logging.getLogger(__name__)


class AlertEngine:
    """
    Avalia leituras filtradas contra thresholds e dispara alertas.

    Carrega configuração do banco a cada avaliação para refletir
    alterações feitas pelo usuário em tempo real.
    """

    def __init__(self, event_bus: EventBus, db_repo: DatabaseRepository, notifier: TelegramNotifier) -> None:
        self._event_bus = event_bus
        self._db_repo = db_repo
        self._notifier = notifier
        self._queue = self._event_bus.subscribe(TOPIC_FILTERED_READING)
        self._running = False

    async def _evaluate(self, reading: FilteredReading) -> None:
        """Avalia uma leitura contra os thresholds configurados."""
        config = await self._db_repo.get_config()
        alerts: list[str] = []

        if reading.spo2 > 0 and reading.spo2 < config.spo2_min:
            alerts.append(
                f"⚠️ <b>SpO2 BAIXO:</b> {reading.spo2:.1f}% (limite: {config.spo2_min}%)"
            )

        if reading.bpm > 0 and reading.bpm < config.bpm_min:
            alerts.append(
                f"⚠️ <b>BPM BAIXO:</b> {reading.bpm:.1f} bpm (limite: {config.bpm_min} bpm)"
            )

        if reading.bpm > 0 and reading.bpm > config.bpm_max:
            alerts.append(
                f"⚠️ <b>BPM ALTO:</b> {reading.bpm:.1f} bpm (limite: {config.bpm_max} bpm)"
            )

        if alerts:
            message = (
                "🏥 <b>Alerta de Saúde — Monitor BLE</b>\n\n"
                + "\n".join(alerts)
                + f"\n\n🕐 {reading.timestamp.strftime('%d/%m/%Y %H:%M:%S')}"
            )
            await self._notifier.send_alert(message)

    async def run(self) -> None:
        """Loop principal: consome leituras filtradas e avalia thresholds."""
        self._running = True
        logger.info("Motor de alertas iniciado.")

        while self._running:
            try:
                reading: FilteredReading = await asyncio.wait_for(self._queue.get(), timeout=2.0)
                await self._evaluate(reading)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error("Erro no motor de alertas: %s", e)

    def stop(self) -> None:
        """Para o motor de alertas."""
        self._running = False
        logger.info("Motor de alertas parado.")
