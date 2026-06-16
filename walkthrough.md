# Resumo

Sistema completo de monitoramento de SpO2 e BPM em tempo real via BLE com oxímetro BerryMed BM1000B. Back-end FastAPI com SQLite e front-end vanilla HTML/JS/CSS premium servido diretamente pela API.

## Arquitetura Implementada

```mermaid
graph LR
    BLE["BleManager<br/>(Singleton)"] -->|bytes| DP["DataParser"]
    DP -->|RawReading| EB["EventBus<br/>(PubSub)"]
    EB --> DF["DataFilter<br/>(Média Móvel)"]
    DF -->|FilteredReading| EB
    EB --> DB["DatabaseRepository<br/>(Singleton)"]
    EB --> AE["AlertEngine"]
    EB --> WS["WebSocketManager"]
    AE --> TN["TelegramNotifier<br/>(Cooldown)"]
    WS <-->|WebSocket| FE["Dashboard"]
```

## Design Patterns Aplicados

| Pattern | Onde | Por quê |
|---------|------|---------|
| **Singleton** | `BleManager`, `DatabaseRepository` | Uma única instância gerencia hardware BLE e conexão SQLite |
| **Observer/PubSub** | `EventBus` | Desacopla produtor (BLE) dos consumidores (filtro, banco, alertas, WS) |
| **Repository** | `DatabaseRepository` | Isola SQL da lógica de negócio |
| **Strategy** | `DataFilter` | Algoritmo de filtragem pode ser trocado sem impactar pipeline |
| **Facade** | `main.py` | Ponto único de orquestração de todos os subsistemas |

## Como Executar

```bash
cd /mnt/dados/projetos/prototipagem
./venv/bin/python main.py
```

Ou com uvicorn diretamente:

```bash
./venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
```

Acesse `http://localhost:8000` no navegador.

## Bateria de Testes

O projeto conta com testes automatizados para garantir a estabilidade das regras de negócio no back-end e dos fluxos e componentes no front-end:

### Back-end (Pytest)
Testes focados na decodificação de bytes (`DataParser`), no cálculo da média móvel (`DataFilter`), nas regras de notificação do Telegram (`TelegramNotifier`), e no mecanismo de disparo de thresholds (`AlertEngine`).

**Como executar os testes do back-end:**
```bash
# Na pasta raiz do projeto
./venv/bin/pytest
```

### Front-end (Vitest + JSDOM)
Testes focados na renderização correta do painel, manipulação e atualização de campos de formulário, submissão de novas configurações de alerta, e mockagem do WebSocket em tempo real.

**Como executar os testes do front-end:**
```bash
# Entre na pasta do front-end
cd frontend

# Executa todos os testes unitários e de integração
npm run test
```

## API REST

| Método | Rota | Descrição |
|--------|------|-----------|
| `GET` | `/` | Dashboard HTML |
| `GET` | `/api/leituras` | Últimas leituras (query: `limit`, `offset`) |
| `GET` | `/api/config` | Configuração atual |
| `PUT` | `/api/config` | Atualiza configuração |
| `GET` | `/api/status` | Estado da conexão BLE |
| `WS`  | `/ws` | Stream em tempo real |

