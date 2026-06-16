# Arquitetura Computacional do Sistema

Este documento descreve a arquitetura lógica e computacional do sistema de monitoramento de saúde BLE, detalhando o fluxo de dados, a concorrência assíncrona e os padrões de projeto aplicados, sem focar em arquivos físicos.

---

## 🏗️ Visão Geral da Arquitetura

O sistema é estruturado em duas camadas principais: um **Back-end de Processamento Reativo Assíncrono** rodando em Python e um **Front-end de Visualização e Controle (Single Page Application)** rodando em React no navegador do usuário.

```mermaid
graph TB
    subgraph Hardware [Camada Física]
        Oximetro[Oxímetro BLE BM1000B]
    end

    subgraph Backend [Servidor Back-end ASGI]
        BLE[Gerenciador BLE]
        Parser[Decodificador de Protocolo BCI]
        Bus[Barramento de Eventos - PubSub]
        Filtro[Filtro de Média Móvel]
        DB[Repositor de Dados - SQLite]
        Alertas[Motor de Thresholds]
        Telegram[Notificador Telegram]
        WS[Servidor WebSocket]
        REST[Servidor REST API]
    end

    subgraph Frontend [Camada do Cliente - SPA]
        Dashboard[React Dashboard]
    end

    %% Fluxo de Dados
    Oximetro -->|Notificações GATT| BLE
    BLE -->|Bytes brutos| Parser
    Parser -->|Leituras Brutas| Bus
    
    Bus -->|Inscrição/Consumo| Filtro
    Filtro -->|Leitura Filtrada| Bus
    
    Bus -->|Leituras Filtradas| DB
    Bus -->|Leituras Filtradas| Alertas
    Bus -->|Leituras Filtradas| WS
    
    Alertas -->|Disparo de Anormalidade| Telegram
    WS <-->|Conexão Duplex WebSocket| Dashboard
    REST <-->|Chamadas REST HTTP| Dashboard
```

---

## 🔄 Pipeline de Fluxo de Dados (Data Flow)

O processamento e a entrega de dados fisiológicos ocorrem em uma pipeline assíncrona de quatro estágios:

1.  **Aquisição (BLE GATT Notifications)**:
    O driver Bluetooth conecta-se ao oxímetro por meio de um loop persistente. O oxímetro transmite pacotes via notificações GATT em rajadas periódicas. As notificações são processadas em uma thread/loop não bloqueante, extraindo arrays de bytes.
2.  **Decodificação (BCI Protocol Decoding)**:
    O decodificador analisa o fluxo de bytes de 5 em 5 posições. Ele realiza a verificação de integridade usando o bit de sincronia (MSB do byte zero), extrai os valores de saturação de oxigênio (SpO2) e frequência cardíaca (BPM), realiza o cálculo do batimento com o bit mais significativo (MSB) e valida se os valores estão dentro da faixa fisiológica realista.
3.  **Filtragem & Amortecimento**:
    Os dados brutos coletados chegam em alta frequência (ruídos do sensor de LED). Para evitar picos momentâneos e falsos alarmes, as leituras são introduzidas em buffers circulares de tamanho fixo. O módulo de filtragem calcula a média móvel desses valores e emite uma leitura suavizada em intervalos regulares (~1 segundo).
4.  **Distribuição & Consumo (PubSub)**:
    O barramento de eventos direciona a leitura filtrada de forma paralela e simultânea para três destinos:
    *   **Persistência**: Grava as leituras consolidadas no banco de dados local.
    *   **Motor de Alertas**: Compara a saturação e os batimentos com os limites mínimos e máximos definidos pelo usuário. Havendo violação, dispara uma chamada HTTP assíncrona ao Telegram (respeitando o temporizador de cooldown para não sobrecarregar o usuário com mensagens repetidas).
    *   **Serviço WebSocket**: Empurra instantaneamente a leitura para todas as interfaces web ativas abertas no navegador.

---

## 🧠 Padrões de Projeto Computacionais Aplicados

Para garantir modularidade e desacoplamento entre hardware (Bluetooth) e rede (HTTP/WebSocket), o sistema implementa os seguintes padrões clássicos de arquitetura de software:

| Padrão | Função no Sistema | Vantagem Computacional |
| :--- | :--- | :--- |
| **Singleton** | Aplicado ao gerenciador Bluetooth (BLE) e ao repositório de banco de dados. | Evita concorrência e conflitos de acesso aos canais físicos de hardware (adaptador Bluetooth do sistema operacional) e conexões concorrentes no SQLite. |
| **Observer (PubSub)** | Implementado por meio de um barramento de eventos interno dotado de filas assíncronas dedicadas (`asyncio.Queue`) para cada assinante. | Desacopla completamente a thread produtora (Bluetooth) das consumidoras (persistência, motor de alertas e WebSockets). Se um módulo demorar para processar, não atrasa nem bloqueia os demais. |
| **Repository** | Abstrai o acesso aos dados em uma camada de serviço de banco relacional. | Isola a lógica operacional do sistema das querys SQL, permitindo que a tecnologia de banco de dados seja substituída sem alterar as regras de negócio. |
| **Strategy** | Empregado no filtro de dados fisiológicos. | A lógica de suavização (média móvel simples) fica encapsulada, permitindo que algoritmos complexos de filtragem (como filtros Kalman ou FIR) sejam plugados futuramente sem afetar a esteira de eventos. |
| **Facade** | O ponto de montagem do servidor ASGI expõe uma interface unificada para os subsistemas. | Simplifica a orquestração do ciclo de vida da aplicação (startup e shutdown coordenados de tarefas em background). |

---

## 📡 Comunicação Cliente-Servidor

A interface React e o servidor Python comunicam-se de forma híbrida:

*   **REST API (Unidirecional / Sob Demanda)**: Utilizada para configurações de inicialização e salvamento de preferências de thresholds (método `PUT`) e recuperação do histórico armazenado no banco de dados para renderizar a linha do tempo inicial do gráfico sem atrasos.
*   **WebSockets (Bidirecional / Tempo Real)**: Mantém uma conexão TCP persistente aberta. Sempre que uma nova leitura filtrada é publicada no barramento de eventos do back-end, ela é serializada em JSON e transmitida aos clientes conectados imediatamente, atualizando dinamicamente a interface gráfica sem a necessidade de requisições periódicas (polling).
