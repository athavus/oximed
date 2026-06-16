"""
telegram_notifier.py — Notificador Telegram com cooldown.

Envia alertas via API HTTP do Telegram, respeitando intervalo
mínimo entre envios para evitar spam.
"""

import logging
from datetime import datetime, timedelta
from typing import Optional

import httpx

from database_repository import DatabaseRepository

logger = logging.getLogger(__name__)

TELEGRAM_API_URL = "https://api.telegram.org/bot{token}/sendMessage"


class TelegramNotifier:
    """
    Notificador assíncrono via Telegram com mecanismo de cooldown.

    Armazena o timestamp do último alerta enviado. Só dispara um novo
    se o tempo decorrido for maior que o cooldown configurado.
    """

    def __init__(self, db_repo: DatabaseRepository) -> None:
        self._db_repo = db_repo
        self._last_alert_time: Optional[datetime] = None
        self._client = httpx.AsyncClient(timeout=10.0)

    async def send_alert(self, message: str) -> bool:
        """
        Envia alerta ao Telegram se o cooldown permitir.

        Args:
            message: Texto do alerta a ser enviado.

        Returns:
            True se enviado com sucesso, False se bloqueado ou erro.
        """
        config = await self._db_repo.get_config()

        # Sem token ou chat_id configurados — ignora silenciosamente
        if not config.telegram_token or not config.chat_id:
            logger.debug("Telegram não configurado — alerta ignorado.")
            return False

        # Verifica cooldown
        now = datetime.now()
        if self._last_alert_time:
            elapsed = (now - self._last_alert_time).total_seconds()
            if elapsed < config.cooldown_seconds:
                logger.debug(
                    "Cooldown ativo (restam %ds) — alerta suprimido.",
                    config.cooldown_seconds - elapsed,
                )
                return False

        # Envia mensagem
        url = TELEGRAM_API_URL.format(token=config.telegram_token)
        payload = {"chat_id": config.chat_id, "text": message, "parse_mode": "HTML"}

        try:
            response = await self._client.post(url, json=payload)
            if response.status_code == 200:
                self._last_alert_time = now
                await self._db_repo.save_alert(message)
                logger.info("Alerta Telegram enviado: %s", message[:80])
                return True
            else:
                logger.error("Erro Telegram HTTP %d: %s", response.status_code, response.text[:200])
                return False
        except httpx.HTTPError as e:
            logger.error("Erro de rede ao enviar alerta Telegram: %s", e)
            return False

    async def close(self) -> None:
        """Fecha o cliente HTTP."""
        await self._client.aclose()
