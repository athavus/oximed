import pytest
import asyncio
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock
from alert_engine import AlertEngine
from event_bus import EventBus
from models import FilteredReading, AlertConfig

@pytest.mark.asyncio
async def test_alert_engine_no_violations():
    event_bus = EventBus()
    db_repo = MagicMock()
    notifier = MagicMock()
    
    # Mock config
    config = AlertConfig(
        telegram_token="dummy",
        chat_id="123456",
        spo2_min=92,
        bpm_min=50,
        bpm_max=120,
        cooldown_seconds=300
    )
    db_repo.get_config = AsyncMock(return_value=config)
    notifier.send_alert = AsyncMock()
    
    engine = AlertEngine(event_bus, db_repo, notifier)
    
    # Healthy reading
    reading = FilteredReading(spo2=98.0, bpm=75.0, timestamp=datetime.now())
    await engine._evaluate(reading)
    
    # No alert should be sent
    notifier.send_alert.assert_not_called()

@pytest.mark.asyncio
async def test_alert_engine_violations():
    event_bus = EventBus()
    db_repo = MagicMock()
    notifier = MagicMock()
    
    config = AlertConfig(
        telegram_token="dummy",
        chat_id="123456",
        spo2_min=92,
        bpm_min=50,
        bpm_max=120,
        cooldown_seconds=300
    )
    db_repo.get_config = AsyncMock(return_value=config)
    notifier.send_alert = AsyncMock()
    
    engine = AlertEngine(event_bus, db_repo, notifier)
    
    # Violating reading
    reading = FilteredReading(spo2=88.0, bpm=135.0, timestamp=datetime(2026, 6, 16, 9, 0, 0))
    await engine._evaluate(reading)
    
    # Alert should be sent
    notifier.send_alert.assert_called_once()
    alert_msg = notifier.send_alert.call_args[0][0]
    assert "SpO2 BAIXO" in alert_msg
    assert "BPM ALTO" in alert_msg
    assert "16/06/2026 09:00:00" in alert_msg
