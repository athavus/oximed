# Plano e Estrutura de Testes do Sistema

Este documento descreve detalhadamente como os testes automatizados do sistema de monitoramento de saúde BLE foram estruturados, quais fluxos eles cobrem, e quais técnicas/ferramentas foram empregadas em sua construção.

---

## 🛠️ Tecnologias de Teste
*   **Back-end**: 
    *   `pytest`: Framework de testes principal.
    *   `pytest-asyncio`: Suporte nativo para testes de funções assíncronas (`async/await`) e gerenciamento de loops do asyncio.
    *   `unittest.mock` (Standard Library): Utilizado para criar dublês de teste (mocks e stubs) para chamadas de rede externas e acesso a banco de dados.
*   **Front-end**:
    *   `Vitest`: Executor de testes de altíssima performance integrado ao Vite.
    *   `jsdom`: Emulação de ambiente de navegador para execução de componentes React na linha de comando.
    *   `@testing-library/react`: Biblioteca para renderização e interação com componentes baseada no comportamento do usuário (acessibilidade e seletores textuais).
    *   `@testing-library/jest-dom`: Asserções customizadas para elementos do DOM (ex: `.toBeInTheDocument()`).

---

## 📊 Detalhamento dos Testes do Back-end

Os testes do back-end estão localizados no diretório `/tests` na raiz do projeto.

### 1. Decodificação de Protocolo (`tests/test_data_parser.py`)
Valida o decodificador estático `DataParser` responsável por receber arrays de bytes brutos via notificações Bluetooth e convertê-los em estruturas utilizáveis pelo sistema.

*   **`test_parse_valid_packet`**: Simula um bytearray de 5 bytes legítimo do oxímetro BerryMed. Valida se a decodificação reconstrói o valor correto do BPM combinando o bit MSB no byte 0 com o byte 3, se o SpO2 é lido corretamente no byte 4, e se a curva pletismográfica é extraída do byte 1.
*   **`test_parse_invalid_sync_bit`**: Envia um pacote cujo bit 7 do byte 0 (bit de sincronia) está desativado. Garante que o parser ignore e descarte o pacote por falta de sincronia.
*   **`test_parse_invalid_spo2`**: Envia um pacote com valor de SpO2 zerado (fisiologicamente impossível). Garante que a leitura seja descartada da pipeline.
*   **`test_parse_incomplete_packet`**: Envia um pacote menor do que 5 bytes para validar a robustez contra corrupção física de dados na transmissão serial Bluetooth.

---

### 2. Filtro Matemático e Média Móvel (`tests/test_data_filter.py`)
Valida a suavização de dados por meio da classe `DataFilter`, que consome leituras brutas e calcula a média móvel das métricas.

*   **`test_data_filter_calculation`** *(Assíncrono)*: Cria um loop em background, assina o tópico de dados filtrados no `EventBus`, envia 10 leituras brutas estáticas consecutivas de SpO2 e BPM, e valida se o filtro calcula e publica a média aritmética exata em tempo real.
*   **`test_is_valid_methods`**: Testa limites fisiológicos de descarte rápido do filtro (SpO2 de 1 a 100%; BPM de 20 a 250).
*   **`test_calculate_average`**: Garante que o cálculo de média de deques (buffers circulares de tamanho 10) retorne números decimais arredondados de forma adequada e trate buffers vazios retornando 0.0 sem quebrar com divisão por zero.

---

### 3. Barramento Assíncrono (`tests/test_event_bus.py`)
Valida a entrega e fluxo de eventos concorrentes sob o padrão Observer/PubSub implementado pelo `EventBus`.

*   **`test_event_bus_pub_sub`**: Garante que uma mensagem publicada em um tópico chegue na fila assíncrona dedicada do assinante.
*   **`test_event_bus_unsubscribe`**: Valida a remoção de subscrição, assegurando que o assinante pare de consumir dados após o descadastro.
*   **`test_event_bus_overflow_discard`**: Cria uma fila com capacidade máxima estritamente reduzida (tamanho 2). Publica 3 mensagens consecutivas e valida se o barramento descarta a mensagem mais antiga (política FIFO de descarte por overflow) para evitar travamento do fluxo produtor do Bluetooth.

---

### 4. Motor de Thresholds (`tests/test_alert_engine.py`)
Valida a inteligência artificial do sistema em decidir quando notificar o profissional médico ou usuário.

*   **`test_alert_engine_no_violations`**: Mocks de banco de dados e Telegram são injetados. Fornece uma leitura de SpO2 de 98% e BPM de 75 (valores perfeitamente saudáveis). Garante que o método de envio de mensagens do Telegram não seja acionado.
*   **`test_alert_engine_violations`**: Fornece uma leitura em estado crítico (SpO2 em 88% e BPM em 135). Garante que o notificador seja chamado exatamente com uma mensagem contendo alertas de "SpO2 BAIXO" e "BPM ALTO" devidamente formatados em HTML e timestamp.

---

### 5. Notificador Telegram com Cooldown (`tests/test_telegram_notifier.py`)
Valida a integridade do canal externo de notificação por chat.

*   **`test_telegram_notifier_not_configured`**: Testa o comportamento quando o usuário não cadastrou token ou chat ID nas configurações. O sistema deve retornar `False` silenciosamente.
*   **`test_telegram_notifier_cooldown_active`**: Simula o envio de um alerta bem-sucedido. Tenta enviar outro logo em seguida. Garante que o cooldown impeça o segundo disparo para evitar spam.
*   **`test_telegram_notifier_successful_send`**: Mocka a chamada HTTP POST do cliente `httpx.AsyncClient` simulando status HTTP `200` da API do Telegram. Garante que o timestamp do último alerta seja atualizado e que o alerta seja registrado na tabela de histórico do banco de dados local.

---

## 🖥️ Detalhamento dos Testes do Front-end

Os testes do front-end estão concentrados em `frontend/src/App.test.jsx`.

### Emulação e Estratégia de Mocks
Devido à natureza gráfica e assíncrona do painel web React, aplicamos as seguintes técnicas:
1.  **Mock de Elementos Gráficos**: A biblioteca `Recharts` necessita computar dimensões de tela reais para desenhar vetores SVG, o que é indisponível no ambiente de linha de comando `JSDOM`. Mockamos o componente `ResponsiveContainer` para renderizar uma `div` padrão que contorna as asserções de tamanho.
2.  **Mock do Canal de Comunicação em Tempo Real**: A classe global `WebSocket` é mockada por uma classe customizada que emula a abertura de canais assíncronos e envio de dados reativos.
3.  **Mock da API REST**: A função nativa `fetch` é mockada de forma modular no `beforeEach` para responder às requisições do painel para ler histórico de medições, dados cadastrais e status da conexão física com o oxímetro.

### Casos de Teste
*   **`renders dashboard title and main sections`**: Renderiza a aplicação e utiliza seletores textuais assíncronos (`findByPlaceholderText`) para aguardar a resolução dos fetches iniciais e validar a renderização do título da página, cards de SpO2 e BPM, e o formulário de thresholds.
*   **`updates form fields and saves config`**: 
    1.  Apoia-se no valor de chat ID mockado (`8468174419`).
    2.  Simula um evento de digitação do usuário alterando o valor do campo para `"99999999"`.
    3.  Altera o mock de rede para interceptar a próxima chamada HTTP, validando se o método REST invocado é um `PUT` para `/api/config`.
    4.  Simula o clique do usuário no botão "Salvar Configurações" e aguarda a persistência visual do novo dado na tela.
