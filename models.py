"""
models.py — Modelos de domínio do sistema de monitoramento BLE.

Contém as dataclasses que representam leituras brutas, filtradas
e a configuração de alertas do sistema.
"""

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class RawReading:
    """Leitura bruta extraída de um pacote BCI de 5 bytes."""
    spo2: int
    bpm: int
    pleth: int
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class FilteredReading:
    """Leitura filtrada após média móvel (10 amostras)."""
    spo2: float
    bpm: float
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class AlertConfig:
    """Configuração de alertas e integração Telegram."""
    telegram_token: str = ""
    chat_id: str = ""
    spo2_min: int = 92
    bpm_min: int = 50
    bpm_max: int = 120
    cooldown_seconds: int = 300
