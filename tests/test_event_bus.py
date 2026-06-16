import pytest
import asyncio
from event_bus import EventBus

@pytest.mark.asyncio
async def test_event_bus_pub_sub():
    bus = EventBus()
    queue = bus.subscribe("test_topic")
    
    bus.publish("test_topic", "hello")
    assert not queue.empty()
    assert queue.get_nowait() == "hello"

@pytest.mark.asyncio
async def test_event_bus_unsubscribe():
    bus = EventBus()
    queue = bus.subscribe("test_topic")
    bus.unsubscribe("test_topic", queue)
    
    bus.publish("test_topic", "hello")
    assert queue.empty()

@pytest.mark.asyncio
async def test_event_bus_overflow_discard():
    bus = EventBus()
    # Subscribe with small maxsize to test overflow
    queue = bus.subscribe("test_topic", maxsize=2)
    
    bus.publish("test_topic", "first")
    bus.publish("test_topic", "second")
    bus.publish("test_topic", "third") # Should trigger discard of "first"
    
    assert queue.full()
    assert queue.get_nowait() == "second"
    assert queue.get_nowait() == "third"
