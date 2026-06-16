from datetime import datetime
from data_parser import DataParser
from models import RawReading

def test_parse_valid_packet():
    # Byte 0: sync bit set (0x80) + BPM MSB set (0x40) -> 0x80 | 0x40 = 0xC0
    # Byte 1: pleth (e.g. 50) -> 0x32
    # Byte 2: flags (e.g. 0) -> 0x00
    # Byte 3: BPM lower 7 bits (e.g. 2) -> 0x02. Total BPM = (1 << 7) | 2 = 130
    # Byte 4: SpO2 (e.g. 98%) -> 0x62
    raw_data = bytearray([0xC0, 0x32, 0x00, 0x02, 0x62])
    
    readings = DataParser.parse(raw_data)
    
    assert len(readings) == 1
    reading = readings[0]
    assert reading.spo2 == 98
    assert reading.bpm == 130
    assert reading.pleth == 50
    assert isinstance(reading.timestamp, datetime)

def test_parse_invalid_sync_bit():
    # Byte 0 has sync bit NOT set (0x40 instead of 0x80)
    raw_data = bytearray([0x40, 0x32, 0x00, 0x02, 0x62])
    readings = DataParser.parse(raw_data)
    assert len(readings) == 0

def test_parse_invalid_spo2():
    # Byte 4 is 0 (invalid SpO2)
    raw_data = bytearray([0x80, 0x32, 0x00, 0x02, 0x00])
    readings = DataParser.parse(raw_data)
    assert len(readings) == 0

def test_parse_incomplete_packet():
    raw_data = bytearray([0x80, 0x32, 0x00, 0x02])
    readings = DataParser.parse(raw_data)
    assert len(readings) == 0
