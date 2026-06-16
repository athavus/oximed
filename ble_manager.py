"""
ble_manager.py — Gerenciador de conexão BLE (Singleton).

Mantém conexão persistente com o oxímetro BerryMed BM1000B,
com auto-reconexão via backoff exponencial e publicação de
leituras brutas no EventBus.
"""

import asyncio
import logging
from typing import Optional

from bleak import BleakClient, BleakError

from config import (
    BLE_MAC_ADDRESS,
    BLE_NOTIFY_UUID,
    BLE_RECONNECT_BASE_DELAY,
    BLE_RECONNECT_MAX_DELAY,
    TOPIC_RAW_READING,
)
from data_parser import DataParser
from event_bus import EventBus

logger = logging.getLogger(__name__)


class BleManager:
    """
    Singleton que gerencia a conexão BLE com o oxímetro.

    Responsabilidades:
    - Conectar ao dispositivo via MAC address
    - Subscrever na característica de notificação
    - Auto-reconectar com backoff exponencial em caso de queda
    - Publicar leituras brutas (RawReading) no EventBus
    """

    _instance: Optional["BleManager"] = None

    def __new__(cls, *args, **kwargs) -> "BleManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, event_bus: Optional[EventBus] = None) -> None:
        if hasattr(self, "_initialized"):
            return
        self._initialized = True
        self._event_bus = event_bus
        self._client: Optional[BleakClient] = None
        self._running = False
        self._connected = False
        self._reconnect_delay = BLE_RECONNECT_BASE_DELAY

    @property
    def is_connected(self) -> bool:
        """Retorna True se o dispositivo BLE está conectado."""
        return self._connected and self._client is not None and self._client.is_connected

    def _on_notification(self, sender: int, data: bytearray) -> None:
        """
        Callback de notificação BLE.

        Decodifica os pacotes recebidos via DataParser e publica
        cada leitura válida no EventBus.
        """
        readings = DataParser.parse(data)
        for reading in readings:
            self._event_bus.publish(TOPIC_RAW_READING, reading)

    def _on_disconnect(self, client: BleakClient) -> None:
        """Callback chamado quando a conexão BLE cai."""
        self._connected = False
        logger.warning("Dispositivo BLE desconectado.")

    async def _connect(self) -> bool:
        """
        Tenta estabelecer conexão com o oxímetro.

        Returns:
            True se conectou com sucesso.
        """
        try:
            logger.info("Conectando ao dispositivo %s...", BLE_MAC_ADDRESS)
            self._client = BleakClient(
                BLE_MAC_ADDRESS,
                disconnected_callback=self._on_disconnect,
            )
            await self._client.connect()

            if self._client.is_connected:
                self._connected = True
                self._reconnect_delay = BLE_RECONNECT_BASE_DELAY  # Reseta backoff

                # Subscreve na característica de notificação
                await self._client.start_notify(BLE_NOTIFY_UUID, self._on_notification)
                logger.info("Conectado e recebendo dados do oxímetro.")
                return True

        except (BleakError, OSError, asyncio.TimeoutError) as e:
            logger.error("Falha na conexão BLE: %s", e)
            self._connected = False

        return False

    async def run(self) -> None:
        """
        Loop principal: mantém conexão ativa com auto-reconexão.

        Usa backoff exponencial: 1s, 2s, 4s, 8s... até 30s máximo.
        """
        self._running = True
        logger.info("Gerenciador BLE iniciado.")

        while self._running:
            if not self.is_connected:
                success = await self._connect()
                if not success:
                    logger.info(
                        "Reagendando reconexão em %.1fs...",
                        self._reconnect_delay,
                    )
                    await asyncio.sleep(self._reconnect_delay)
                    # Backoff exponencial
                    self._reconnect_delay = min(
                        self._reconnect_delay * 2,
                        BLE_RECONNECT_MAX_DELAY,
                    )
                    continue

            # Enquanto conectado, apenas aguarda (os dados chegam via callback)
            await asyncio.sleep(1.0)

    def stop(self) -> None:
        """Para o gerenciador BLE."""
        self._running = False

    async def disconnect(self) -> None:
        """Desconecta do dispositivo BLE."""
        self.stop()
        if self._client and self._client.is_connected:
            try:
                await self._client.stop_notify(BLE_NOTIFY_UUID)
                await self._client.disconnect()
            except (BleakError, OSError) as e:
                logger.error("Erro ao desconectar BLE: %s", e)
        self._connected = False
        logger.info("Gerenciador BLE encerrado.")
