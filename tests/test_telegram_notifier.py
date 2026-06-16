import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from telegram_notifier import TelegramNotifier
from models import AlertConfig

@pytest.mark.asyncio
async def test_telegram_notifier_not_configured():
    db_repo = MagicMock()
    # Return empty config
    config = AlertConfig(
        telegram_token="",
        chat_id="",
        spo2_min=92,
        bpm_min=50,
        bpm_max=120,
        cooldown_seconds=300
    )
    db_repo.get_config = AsyncMock(return_value=config)
    
    notifier = TelegramNotifier(db_repo)
    result = await notifier.send_alert("Test message")
    
    assert result is False

@pytest.mark.asyncio
async def test_telegram_notifier_cooldown_active():
    db_repo = MagicMock()
    config = AlertConfig(
        telegram_token="token",
        chat_id="chat_id",
        spo2_min=92,
        bpm_min=50,
        bpm_max=120,
        cooldown_seconds=300
    )
    db_repo.get_config = AsyncMock(return_value=config)
    
    notifier = TelegramNotifier(db_repo)
    
    # Simulate first alert already sent just now
    notifier._last_alert_time = datetime.now()
    
    result = await notifier.send_alert("Test message 2")
    # Should be blocked by cooldown
    assert result is False

@pytest.mark.asyncio
async def test_telegram_notifier_successful_send():
    db_repo = MagicMock()
    config = AlertConfig(
        telegram_token="dummy_token",
        chat_id="dummy_chat_id",
        spo2_min=92,
        bpm_min=50,
        bpm_max=120,
        cooldown_seconds=10
    )
    db_repo.get_config = AsyncMock(return_value=config)
    db_repo.save_alert = AsyncMock()
    
    notifier = TelegramNotifier(db_repo)
    
    # Mock the internal httpx AsyncClient post call
    mock_response = MagicMock()
    mock_response.status_code = 200
    notifier._client.post = AsyncMock(return_value=mock_response)
    
    result = await notifier.send_alert("Test message")
    
    assert result is True
    assert notifier._last_alert_time is not None
    db_repo.save_alert.assert_called_once_with("Test message")
