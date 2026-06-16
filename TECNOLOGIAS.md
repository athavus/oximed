# Tecnologias & Bateria de Testes

Este documento detalha a pilha tecnológica utilizada no projeto de monitoramento de saúde BLE, bem como a arquitetura e o funcionamento da bateria de testes automatizados implementada para o back-end e o front-end.

---

## 🛠️ Tecnologias Utilizadas

O sistema adota uma arquitetura desacoplada e assíncrona, combinando um servidor ágil em Python e uma interface reativa de alto desempenho em React.

### 1. Back-end & IoT
*   **Python 3.14.5**: Ambiente de execução principal, aproveitando as melhorias mais recentes de performance do interpretador.
*   **FastAPI**: Framework web ASGI de alta velocidade para Python, utilizado na criação das APIs REST e gerenciamento de conexões WebSockets para transmissão de dados de sensores.
*   **Uvicorn**: Servidor web assíncrono que serve a aplicação. Configurado explicitamente para rodar no loop padrão `asyncio` nativo do Python, contornando problemas de instabilidade de bibliotecas de terceiros como `uvloop`.
*   **Bleak**: Biblioteca multiplataforma baseada em `asyncio` usada para se conectar ao oxímetro BerryMed BM1000B via Bluetooth Low Energy (BLE) e ouvir notificações de dados em tempo real.
*   **SQLite & aiosqlite**: Banco de dados relacional leve para persistência local de leituras e configurações de thresholds. O acesso é feito de forma totalmente assíncrona e não-bloqueante por meio da biblioteca `aiosqlite`.
*   **HTTPX**: Cliente HTTP assíncrono que realiza chamadas externas não-bloqueantes para despacho de alertas via API do Telegram.

### 2. Front-end & Visualização
*   **React 19**: Biblioteca modular para construção da interface de usuário reativa, gerindo com eficiência o fluxo de dados em tempo real.
*   **Vite**: Ferramenta de compilação rápida para projetos React, responsável pelo Hot Module Replacement (HMR) em desenvolvimento e empacotamento minificado para produção.
*   **Tailwind CSS (v3)**: Framework de estilização baseado em classes utilitárias, empregado para desenhar componentes inspirados no visual clean do *shadcn/ui*, com suporte a modo escuro/claro nativo.
*   **Recharts**: Biblioteca de gráficos construída sobre SVG e React, responsável por renderizar a série temporal animada e fluida com SpO2 e frequência cardíaca.
*   **Lucide React**: Conjunto de ícones vetoriais leves e consistentes com a identidade visual do painel.

---

## 🧪 Bateria de Testes

O projeto adota testes automatizados para assegurar a confiabilidade na entrega de alertas médicos críticos e no correto tratamento matemático de dados.

### 1. Back-end (Pytest)

A suite de testes utiliza `pytest` e `pytest-asyncio` para rodar verificações assíncronas concorrentes.

*   **Decodificação de Dados (`tests/test_data_parser.py`)**: Valida o parser do protocolo BCI de 5 bytes do oxímetro. Assegura que dados corretos sejam traduzidos a partir de bytes brutos e que pacotes corrompidos, incompletos ou dados biologicamente inválidos (ex: SpO2 fora de 1-100%) sejam devidamente descartados.
*   **Filtro Matemático (`tests/test_data_filter.py`)**: Testa a média móvel. Garante que os buffers circulares registrem e calculem a média correta, mitigando ruídos de leitura rápidos do hardware Bluetooth.
*   **Barramento de Eventos (`tests/test_event_bus.py`)**: Testa a entrega assíncrona de eventos PubSub. Valida que assinantes recebam dados e que filas cheias descartem mensagens antigas (política FIFO) de forma a evitar vazamentos de memória.
*   **Motor de Regras (`tests/test_alert_engine.py`)**: Avalia a inteligência de alertas. Testa se leituras normais passam sem alarmes e se desvios dos thresholds definidos no banco de dados disparam alertas imediatos para o notificador.
*   **Envio de Alertas (`tests/test_telegram_notifier.py`)**: Simula chamadas de rede mockadas à API de bots do Telegram. Garante o comportamento de bloqueio de mensagens repetidas quando sob o intervalo de cooldown ativo.

**Para rodar os testes do Back-end:**
```bash
./venv/bin/pytest
```

---

### 2. Front-end (Vitest & JSDOM)

A suite utiliza `vitest` em conjunto com o `jsdom` para emular a API do navegador em ambiente de teste rápido.

*   **Dashboard e Interações (`frontend/src/App.test.jsx`)**: 
    *   **Carregamento Inicial**: Mocka as rotas REST do back-end para carregar dados de configuração e histórico padrão, garantindo a exibição íntegra dos cards informativos.
    *   **WebSocket**: Simula conexão e recebimento de atualizações de SpO2 e BPM simulando comportamento em tempo real.
    *   **Ações do Usuário**: Altera o ID do chat de destino do Telegram no formulário, clica no botão de salvar e valida a integridade do payload de requisição REST HTTP `PUT` enviada para persistência.

**Para rodar os testes do Front-end:**
```bash
cd frontend
npm run test
```
