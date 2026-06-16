# Sistema de Monitoramento de Saúde BLE — BerryMed BM1000B

## Contexto

Sistema composto por back-end (FastAPI + Bleak + SQLite) e front-end (HTML/JS/CSS puro) para monitoramento de SpO2 e BPM em tempo real via BLE. O protótipo existente em [teste.py](file:///mnt/dados/projetos/prototipagem/teste.py) já valida o parsing do protocolo BCI (pacotes de 5 bytes, byte 0 com bit 7 como sync, SpO2 no byte 4, BPM no byte 3 + MSB do byte 0).

---

## Arquitetura de Módulos e Design Patterns

```mermaid
graph TB
    subgraph "Camada BLE"
        BM[BleManager<br/>Singleton + Auto-reconexão]
    end

    subgraph "Barramento de Eventos"
        EB[EventBus<br/>Observer / PubSub Assíncrono]
    end

    subgraph "Processamento"
        DP[DataParser<br/>Parsing BCI Protocol]
        DF[DataFilter<br/>Buffer Circular + Média Móvel]
    end

    subgraph "Persistência"
        DR[DatabaseRepository<br/>Repository Pattern]
    end

    subgraph "Alertas"
        TN[TelegramNotifier<br/>Cooldown + HTTP Async]
        AE[AlertEngine<br/>Avaliação de Thresholds]
    end

    subgraph "API / Front-end"
        FA[FastAPI App<br/>REST + WebSocket]
        WS[WebSocketManager<br/>Broadcast a Clientes]
        FE[index.html<br/>Dashboard Vanilla]
    end

    BM -->|bytes brutos| DP
    DP -->|SpO2/BPM raw| EB
    EB -->|raw_reading| DF
    DF -->|filtered_reading| EB
    EB -->|filtered_reading| DR
    EB -->|filtered_reading| AE
    EB -->|filtered_reading| WS
    AE -->|alert| TN
    WS <-->|WebSocket| FE
    FA -->|HTTP REST| FE
    FA -->|queries| DR
```

---

## Design Patterns Aplicados

| Pattern | Classe(s) | Justificativa |
|---------|-----------|---------------|
| **Singleton** | `BleManager`, `DatabaseRepository` | Apenas uma instância gerencia o hardware BLE e a conexão SQLite, evitando conflitos de estado |
| **Observer / PubSub** | `EventBus` | Desacopla totalmente o produtor (BLE) dos consumidores (filtro, banco, alertas, WebSocket). Usa `asyncio.Queue` por subscriber |
| **Repository** | `DatabaseRepository` | Isola SQL da lógica de negócio. A camada de serviço nunca vê queries brutas |
| **Strategy** (implícito) | `DataFilter` | O buffer circular e o algoritmo de média móvel podem ser trocados sem impactar o pipeline |
| **Facade** | `FastAPI App (main.py)` | Ponto único de entrada que orquestra todos os subsistemas via lifespan |

---

## Estrutura de Arquivos Proposta

```
prototipagem/
├── main.py                  # FastAPI app, lifespan, rotas REST + WebSocket
├── ble_manager.py           # BleManager: conexão, reconexão, subscrição BLE
├── data_parser.py           # DataParser: parsing de bytes BCI → dataclass
├── data_filter.py           # DataFilter: buffer circular, média móvel
├── event_bus.py             # EventBus: PubSub assíncrono com asyncio.Queue
├── database_repository.py   # DatabaseRepository: SQLite CRUD + migrações
├── alert_engine.py          # AlertEngine: avaliação de thresholds
├── telegram_notifier.py     # TelegramNotifier: envio HTTP + cooldown
├── websocket_manager.py     # WebSocketManager: broadcast para clientes WS
├── models.py                # Dataclasses / modelos de domínio
├── config.py                # Constantes e configurações
├── static/
│   └── index.html           # Dashboard front-end (HTML + JS + CSS inline)
├── requirements.txt         # Dependências Python
└── health_monitor.db        # SQLite (gerado em runtime)
```

---

## Detalhamento por Módulo

### 1. `models.py` — Modelos de Domínio

```python
@dataclass
class RawReading:
    spo2: int
    bpm: int
    pleth: int
    timestamp: datetime

@dataclass
class FilteredReading:
    spo2: float
    bpm: float
    timestamp: datetime

@dataclass
class AlertConfig:
    telegram_token: str
    chat_id: str
    spo2_min: int       # default: 92
    bpm_min: int        # default: 50
    bpm_max: int        # default: 120
    cooldown_seconds: int  # default: 300
```

### 2. `event_bus.py` — Observer/PubSub Assíncrono

- Implementa registro de subscribers por tópico (ex: `"raw_reading"`, `"filtered_reading"`)
- Cada subscriber recebe uma `asyncio.Queue` dedicada
- Método `publish(topic, data)` distribui para todas as filas do tópico
- Método `subscribe(topic) -> Queue` retorna a fila para o consumidor

### 3. `ble_manager.py` — Singleton + Auto-reconexão

- **Singleton** via metaclass ou `__new__`
- Task assíncrona persistente iniciada no lifespan do FastAPI
- Usa `BleakClient` com o MAC `00:A0:50:C8:C7:4C`
- Auto-reconexão com backoff exponencial (1s, 2s, 4s, 8s, max 30s)
- Callback de notificação decodifica pacotes de 5 bytes via `DataParser`
- Publica `RawReading` no `EventBus` sob tópico `"raw_reading"`
- UUIDs:
  - Service: `49535343-fe7d-4ae5-8fa9-9fafd205e455`
  - Notify TX: `49535343-1e4d-4bd9-ba61-23c647249616`

> [!IMPORTANT]
> O parsing segue a lógica já validada em `teste.py`: bit 7 do byte 0 como sync, SpO2 no byte 4, BPM = `(byte0 & 0x40) << 1 | byte3`.

### 4. `data_parser.py` — Parsing BCI Protocol

- Método estático `parse(data: bytearray) -> list[RawReading]`
- Itera de 5 em 5 bytes, valida sync bit (`byte0 & 0x80`)
- Descarta leituras com `spo2 == 0` ou `spo2 > 100`
- Retorna lista de `RawReading` válidos

### 5. `data_filter.py` — Buffer Circular + Média Móvel

- Task assíncrona que consome do `EventBus` (tópico `"raw_reading"`)
- Buffer circular (`collections.deque(maxlen=10)`) para SpO2 e BPM separadamente
- Ignora zeros e valores fora do range fisiológico
- Calcula média móvel das últimas 10 leituras válidas
- Publica `FilteredReading` no `EventBus` (tópico `"filtered_reading"`) a cada ~1 segundo
- Usa `asyncio.sleep(1.0)` como taxa mínima de saída

### 6. `database_repository.py` — Repository Pattern (Singleton)

- **Singleton** — uma única conexão `aiosqlite`
- Cria tabelas automaticamente no init:
  - `readings(id, spo2, bpm, timestamp)`
  - `config(key, value)` — armazena token, chat_id, thresholds
  - `alerts(id, message, timestamp)`
- Métodos:
  - `save_reading(FilteredReading)`
  - `get_readings(limit, offset) -> list`
  - `get_config() -> AlertConfig`
  - `update_config(AlertConfig)`
  - `save_alert(message)`
- Task assíncrona que consome `"filtered_reading"` do `EventBus`

### 7. `alert_engine.py` — Avaliação de Thresholds

- Task assíncrona que consome `"filtered_reading"` do `EventBus`
- Carrega thresholds do `DatabaseRepository`
- Compara cada `FilteredReading` contra limites
- Se violado, chama `TelegramNotifier.send_alert()`

### 8. `telegram_notifier.py` — HTTP Async + Cooldown

- Usa `httpx.AsyncClient` para chamadas à API do Telegram
- Método `send_alert(message)` com lógica de **cooldown** (default 5 min)
- Armazena `last_alert_time` por tipo de alerta
- Só dispara se `now - last_alert_time > cooldown`
- Loga alertas no `DatabaseRepository`

### 9. `websocket_manager.py` — Broadcast para Clientes

- Mantém `set` de conexões WebSocket ativas
- Task assíncrona que consome `"filtered_reading"` do `EventBus`
- Broadcast JSON `{"spo2": float, "bpm": float, "timestamp": str}` para todos
- Remove clientes desconectados automaticamente

### 10. `main.py` — Facade / Orquestrador

```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1. Inicializa EventBus
    # 2. Inicializa DatabaseRepository (cria tabelas)
    # 3. Inicia tasks: BleManager, DataFilter, AlertEngine, WebSocketManager consumer
    # 4. yield
    # 5. Cancela todas as tasks, fecha conexões
```

**Rotas REST:**
| Método | Rota | Descrição |
|--------|------|-----------|
| `GET` | `/` | Serve `index.html` |
| `GET` | `/api/readings` | Últimas N leituras do banco |
| `GET` | `/api/config` | Configuração atual |
| `PUT` | `/api/config` | Atualiza configuração |
| `GET` | `/api/status` | Estado da conexão BLE |
| `WS`  | `/ws` | Stream de leituras em tempo real |

### 11. `static/index.html` — Dashboard Front-end

**Design premium com CSS puro:**
- Dark mode com gradientes sutis e glassmorphism
- Google Font: **Inter**
- Cards animados para SpO2 e BPM com valores grandes e coloridos
- Indicador de status da conexão BLE (pulse animation verde/vermelho)
- Histórico de leituras em mini-tabela scrollável
- Formulário de configuração (Token Telegram, Chat ID, Thresholds)
- WebSocket auto-reconnect com feedback visual
- Micro-animações CSS (transitions, pulse, fade-in)

---

## Open Questions

> [!IMPORTANT]
> **1. Dependências do sistema:** O workspace já possui um `venv`. Devo instalar as dependências (`fastapi`, `uvicorn`, `bleak`, `aiosqlite`, `httpx`) nesse venv existente, ou criar um novo?

> [!IMPORTANT]
> **2. Persistência de configuração padrão:** Deseja valores default para os thresholds (SpO2 < 92, BPM < 50 ou > 120, cooldown 5 min) inseridos automaticamente na primeira execução, ou o usuário deve configurar tudo manualmente pelo painel?

> [!IMPORTANT]
> **3. Idioma da interface:** O front-end deve ser em Português (PT-BR) ou Inglês?

---

## Ordem de Execução

| Fase | Módulos | Dependências |
|------|---------|-------------|
| **1** | `models.py`, `config.py` | Nenhuma — fundação |
| **2** | `event_bus.py` | models |
| **3** | `data_parser.py` | models |
| **4** | `data_filter.py` | models, event_bus |
| **5** | `database_repository.py` | models, event_bus |
| **6** | `telegram_notifier.py`, `alert_engine.py` | models, event_bus, database_repository |
| **7** | `ble_manager.py` | models, event_bus, data_parser |
| **8** | `websocket_manager.py` | models, event_bus |
| **9** | `main.py` | Todos — orquestração |
| **10** | `static/index.html` | API definida |
| **11** | `requirements.txt` + testes manuais | Tudo pronto |

---

## Plano de Verificação

### Testes Automatizados (limitados — protótipo)
- Teste unitário do `DataParser` com payloads conhecidos do `teste.py`
- Teste do `DataFilter` com sequências de valores simulados
- Teste do `EventBus` com publish/subscribe

### Verificação Manual
1. Executar `uvicorn main:app --host 0.0.0.0 --port 8000`
2. Verificar no browser: dashboard carrega, WebSocket conecta
3. Com oxímetro ligado: dados fluem em tempo real no painel
4. Configurar Telegram no painel e simular alerta (SpO2 < 92)
5. Verificar cooldown (segundo alerta não dispara antes de 5 min)
6. Desligar oxímetro → verificar reconexão automática
7. Verificar persistência no SQLite via `/api/readings`
