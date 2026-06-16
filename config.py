"""
config.py — Constantes e configurações globais do sistema.

Centraliza endereços BLE, UUIDs, caminhos de banco e parâmetros
de filtragem para facilitar manutenção.
"""

# === BLE — BerryMed BM1000B ===
BLE_MAC_ADDRESS = "00:A0:50:C8:C7:4C"
BLE_SERVICE_UUID = "49535343-fe7d-4ae5-8fa9-9fafd205e455"
BLE_NOTIFY_UUID = "49535343-1e4d-4bd9-ba61-23c647249616"

# === Reconexão BLE ===
BLE_RECONNECT_BASE_DELAY = 1.0   # segundos (backoff: 1, 2, 4, 8... max 30)
BLE_RECONNECT_MAX_DELAY = 30.0

# === Filtro de dados ===
FILTER_BUFFER_SIZE = 10           # tamanho do buffer circular (média móvel)
FILTER_OUTPUT_INTERVAL = 1.0     # intervalo mínimo de saída em segundos

# === Banco de dados ===
DATABASE_PATH = "health_monitor.db"

# === Tópicos do EventBus ===
TOPIC_RAW_READING = "raw_reading"
TOPIC_FILTERED_READING = "filtered_reading"

# === Servidor ===
SERVER_HOST = "0.0.0.0"
SERVER_PORT = 8000
