"""
main.py — Orquestrador principal (Facade) do sistema de monitoramento BLE.

Inicializa todos os subsistemas via lifespan do FastAPI, define rotas
REST e WebSocket, e serve o front-end estático.
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from alert_engine import AlertEngine
from ble_manager import BleManager
from config import SERVER_HOST, SERVER_PORT
from data_filter import DataFilter
from database_repository import DatabaseRepository
from event_bus import EventBus
from models import AlertConfig
from telegram_notifier import TelegramNotifier
from websocket_manager import WebSocketManager

# === Logging em PT-BR ===
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)-25s | %(message)s",
    datefmt="%d/%m/%Y %H:%M:%S",
)
logger = logging.getLogger("monitor_ble")

# === Referências globais para os subsistemas ===
event_bus: EventBus
ble_manager: BleManager
data_filter: DataFilter
db_repo: DatabaseRepository
alert_engine: AlertEngine
telegram_notifier: TelegramNotifier
ws_manager: WebSocketManager
background_tasks: list[asyncio.Task] = []


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Gerencia o ciclo de vida de todos os subsistemas.

    Startup: inicializa componentes e inicia tasks assíncronas.
    Shutdown: cancela tasks e fecha conexões.
    """
    global event_bus, ble_manager, data_filter, db_repo
    global alert_engine, telegram_notifier, ws_manager, background_tasks

    logger.info("═" * 50)
    logger.info("  Monitor de Saúde BLE — Iniciando...")
    logger.info("═" * 50)

    # 1. Barramento de eventos
    event_bus = EventBus()

    # 2. Banco de dados (Singleton + seed)
    db_repo = DatabaseRepository(event_bus)
    await db_repo.initialize()

    # 3. Componentes de processamento e alerta
    data_filter = DataFilter(event_bus)
    telegram_notifier = TelegramNotifier(db_repo)
    alert_engine = AlertEngine(event_bus, db_repo, telegram_notifier)
    ws_manager = WebSocketManager(event_bus)

    # 4. Gerenciador BLE (Singleton)
    ble_manager = BleManager(event_bus)

    # 5. Inicia todas as tasks em background
    background_tasks = [
        asyncio.create_task(ble_manager.run(), name="ble_manager"),
        asyncio.create_task(data_filter.run(), name="data_filter"),
        asyncio.create_task(db_repo.run(), name="db_persistence"),
        asyncio.create_task(alert_engine.run(), name="alert_engine"),
        asyncio.create_task(ws_manager.run(), name="ws_broadcast"),
    ]

    logger.info("Todos os subsistemas iniciados com sucesso.")
    logger.info("Servidor disponível em http://%s:%d", SERVER_HOST, SERVER_PORT)

    yield

    # === Shutdown ===
    logger.info("Encerrando subsistemas...")

    ble_manager.stop()
    data_filter.stop()
    db_repo.stop()
    alert_engine.stop()
    ws_manager.stop()

    for task in background_tasks:
        task.cancel()

    await asyncio.gather(*background_tasks, return_exceptions=True)
    await ble_manager.disconnect()
    await telegram_notifier.close()
    await db_repo.close()

    logger.info("Sistema encerrado com sucesso.")


# === Aplicação FastAPI ===
app = FastAPI(
    title="Monitor de Saúde BLE",
    description="Sistema de monitoramento de SpO2 e BPM via BerryMed BM1000B",
    version="1.0.0",
    lifespan=lifespan,
)

# Cria e monta o diretório de assets estáticos
assets_path = Path(__file__).parent / "static" / "assets"
assets_path.mkdir(parents=True, exist_ok=True)
app.mount("/assets", StaticFiles(directory=assets_path), name="assets")



# === Modelo Pydantic para entrada de configuração ===
class ConfigUpdate(BaseModel):
    telegram_token: str = ""
    chat_id: str = ""
    spo2_min: int = 92
    bpm_min: int = 50
    bpm_max: int = 120
    cooldown_seconds: int = 300


# === Rota: Front-end ===
@app.get("/", response_class=HTMLResponse)
async def serve_dashboard():
    """Serve o dashboard HTML."""
    html_path = Path(__file__).parent / "static" / "index.html"
    return HTMLResponse(content=html_path.read_text(encoding="utf-8"))


# === Rotas REST: Leituras ===
@app.get("/api/leituras")
async def get_readings(limit: int = 50, offset: int = 0):
    """Retorna as últimas leituras filtradas do banco."""
    readings = await db_repo.get_readings(limit=limit, offset=offset)
    return JSONResponse(content={"leituras": readings})


# === Rotas REST: Configuração ===
@app.get("/api/config")
async def get_config():
    """Retorna a configuração atual de alertas."""
    config = await db_repo.get_config()
    return JSONResponse(content={
        "telegram_token": config.telegram_token,
        "chat_id": config.chat_id,
        "spo2_min": config.spo2_min,
        "bpm_min": config.bpm_min,
        "bpm_max": config.bpm_max,
        "cooldown_seconds": config.cooldown_seconds,
    })


@app.put("/api/config")
async def update_config(data: ConfigUpdate):
    """Atualiza a configuração de alertas."""
    config = AlertConfig(
        telegram_token=data.telegram_token,
        chat_id=data.chat_id,
        spo2_min=data.spo2_min,
        bpm_min=data.bpm_min,
        bpm_max=data.bpm_max,
        cooldown_seconds=data.cooldown_seconds,
    )
    await db_repo.update_config(config)
    return JSONResponse(content={"mensagem": "Configuração atualizada com sucesso."})


# === Rota REST: Status BLE ===
@app.get("/api/status")
async def get_status():
    """Retorna o estado atual da conexão BLE."""
    return JSONResponse(content={
        "ble_conectado": ble_manager.is_connected,
        "mensagem": "Conectado ao oxímetro" if ble_manager.is_connected else "Aguardando conexão...",
    })


# === WebSocket: Stream em tempo real ===
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """Endpoint WebSocket para stream de dados em tempo real."""
    await ws_manager.connect(websocket)
    try:
        while True:
            # Mantém conexão aberta — dados são enviados pelo ws_manager
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)


# === Execução direta ===
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=SERVER_HOST, port=SERVER_PORT, reload=False, loop="asyncio")

