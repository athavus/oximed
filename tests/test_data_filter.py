import asyncio
import pytest
from datetime import datetime
from collections import deque
from data_filter import DataFilter
from event_bus import EventBus
from models import RawReading, FilteredReading
from config import TOPIC_RAW_READING, TOPIC_FILTERED_READING

@pytest.mark.asyncio
async def test_data_filter_calculation():
    event_bus = EventBus()
    data_filter = DataFilter(event_bus)
    
    # Subscribe to filtered readings to assert them
    filtered_queue = event_bus.subscribe(TOPIC_FILTERED_READING)
    
    # Start the filter task
    filter_task = asyncio.create_task(data_filter.run())
    
    try:
        # Publish some raw readings
        now = datetime.now()
        # 10 readings of SpO2 = 98 and BPM = 80
        for i in range(10):
            event_bus.publish(
                TOPIC_RAW_READING, 
                RawReading(spo2=98, bpm=80, pleth=50, timestamp=now)
            )
            
        # Give filter task a moment to run
        await asyncio.sleep(1.2)
        
        # We should have received filtered reading
        assert not filtered_queue.empty()
        filtered: FilteredReading = filtered_queue.get_nowait()
        assert filtered.spo2 == 98.0
        assert filtered.bpm == 80.0
        
    finally:
        data_filter.stop()
        filter_task.cancel()
        try:
            await filter_task
        except asyncio.CancelledError:
            pass

def test_is_valid_methods():
    event_bus = EventBus()
    data_filter = DataFilter(event_bus)
    
    # SpO2 boundaries: 1 to 100
    assert data_filter._is_valid_spo2(1) is True
    assert data_filter._is_valid_spo2(100) is True
    assert data_filter._is_valid_spo2(0) is False
    assert data_filter._is_valid_spo2(101) is False
    
    # BPM boundaries: 20 to 250
    assert data_filter._is_valid_bpm(20) is True
    assert data_filter._is_valid_bpm(250) is True
    assert data_filter._is_valid_bpm(19) is False
    assert data_filter._is_valid_bpm(251) is False

def test_calculate_average():
    event_bus = EventBus()
    data_filter = DataFilter(event_bus)
    
    buffer = deque([10, 20, 30])
    assert data_filter._calculate_average(buffer) == 20.0
    
    empty_buffer = deque()
    assert data_filter._calculate_average(empty_buffer) == 0.0
