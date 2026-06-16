import React, { useState, useEffect, useRef } from "react";
import {
  Activity,
  Heart,
  Settings2,
  History,
  Bell,
  Wifi,
  WifiOff,
  Save,
  Moon,
  Sun,
  ShieldAlert,
  CheckCircle2,
  AlertTriangle
} from "lucide-react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid
} from "recharts";

// === Componentes Customizados (Estilo shadcn/ui) ===
const Card = ({ children, className = "" }) => (
  <div className={`bg-card text-card-foreground rounded-xl border border-border shadow-sm backdrop-blur-md transition-all duration-300 ${className}`}>
    {children}
  </div>
);

const CardHeader = ({ children, className = "" }) => (
  <div className={`flex flex-col space-y-1.5 p-6 border-b border-border/50 ${className}`}>
    {children}
  </div>
);

const CardTitle = ({ children, className = "" }) => (
  <h3 className={`text-lg font-semibold leading-none tracking-tight flex items-center gap-2 ${className}`}>
    {children}
  </h3>
);

const CardContent = ({ children, className = "" }) => (
  <div className={`p-6 ${className}`}>
    {children}
  </div>
);

const Badge = ({ children, variant = "default", className = "" }) => {
  const baseStyle = "inline-flex items-center gap-1.5 rounded-md px-2.5 py-0.5 text-xs font-semibold border transition-all focus:outline-none";
  const variants = {
    default: "bg-primary border-primary/20 text-primary-foreground",
    secondary: "bg-secondary border-border text-secondary-foreground",
    success: "bg-secondary/60 border-border text-foreground",
    warning: "bg-secondary/60 border-border text-foreground",
    danger: "bg-secondary/60 border-border text-foreground",
    muted: "bg-muted border-border text-muted-foreground",
  };

  const dotColor = {
    success: "bg-emerald-500",
    warning: "bg-amber-500",
    danger: "bg-rose-500 animate-pulse",
  }[variant];

  return (
    <span className={`${baseStyle} ${variants[variant]} ${className}`}>
      {dotColor && <span className={`h-1.5 w-1.5 rounded-full ${dotColor}`} />}
      {children}
    </span>
  );
};

const Button = ({ children, className = "", disabled, type = "button", onClick, icon: Icon }) => (
  <button
    type={type}
    disabled={disabled}
    onClick={onClick}
    className={`inline-flex items-center justify-center gap-2 rounded-md text-sm font-medium transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-50 bg-primary text-primary-foreground shadow hover:bg-primary/90 h-9 px-4 py-2 cursor-pointer ${className}`}
  >
    {Icon && <Icon className="h-4 w-4" />}
    {children}
  </button>
);

const InputGroup = ({ label, id, ...props }) => (
  <div className="flex flex-col space-y-1.5 w-full">
    <label htmlFor={id} className="text-xs font-medium text-muted-foreground uppercase tracking-wider">
      {label}
    </label>
    <input
      id={id}
      className="flex h-9 w-full rounded-md border border-input bg-transparent px-3 py-1 text-sm shadow-sm transition-colors file:border-0 file:bg-transparent file:text-sm file:font-medium placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50"
      {...props}
    />
  </div>
);

export default function App() {
  // Estados de dados
  const [readings, setReadings] = useState([]);
  const [currentReading, setCurrentReading] = useState(null);
  const [bleConnected, setBleConnected] = useState(false);
  const [bleMessage, setBleMessage] = useState("Aguardando conexão...");
  const [darkMode, setDarkMode] = useState(true);

  // Estado da configuração (Carregado do backend)
  const [config, setConfig] = useState({
    telegram_token: "",
    chat_id: "",
    spo2_min: 92,
    bpm_min: 50,
    bpm_max: 120,
    cooldown_seconds: 300,
  });

  // Estado UI
  const [isSaving, setIsSaving] = useState(false);
  const [toast, setToast] = useState(null);

  // Referência para reconexão do WebSocket
  const wsRef = useRef(null);
  const reconnectTimeoutRef = useRef(null);
  const wsReconnectDelayRef = useRef(1000);

  // Gerenciador de Toast
  const showToast = (message, isError = false) => {
    setToast({ message, isError });
    setTimeout(() => setToast(null), 4000);
  };

  // Carrega configuração inicial e histórico do backend
  const fetchData = async () => {
    try {
      // 1. Configurações
      const configRes = await fetch("/api/config");
      if (configRes.ok) {
        const configData = await configRes.json();
        setConfig(configData);
      }

      // 2. Histórico inicial (últimas 50 leituras)
      const readingsRes = await fetch("/api/leituras?limit=50");
      if (readingsRes.ok) {
        const readingsData = await readingsRes.json();
        // O backend retorna as mais novas primeiro, revertemos para exibir em ordem cronológica no gráfico
        const chronological = [...readingsData.leituras].reverse();
        setReadings(chronological);
        if (chronological.length > 0) {
          setCurrentReading(chronological[chronological.length - 1]);
        }
      }
    } catch (err) {
      console.error("Erro ao carregar dados iniciais:", err);
      showToast("Erro ao conectar com o servidor.", true);
    }
  };

  // Polling para o status da conexão BLE
  const checkBleStatus = async () => {
    try {
      const res = await fetch("/api/status");
      if (res.ok) {
        const data = await res.json();
        setBleConnected(data.ble_conectado);
        setBleMessage(data.mensagem);
      }
    } catch {
      // Falha silenciosa
    }
  };

  // Conexão WebSocket
  const connectWebSocket = () => {
    if (wsRef.current) wsRef.current.close();

    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const host = window.location.host || "localhost:8000";
    const wsUrl = `${protocol}//${host}/ws`;

    console.log(`[WS] Conectando a: ${wsUrl}`);
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      console.log("[WS] Conectado!");
      wsReconnectDelayRef.current = 1000;
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        setCurrentReading(data);
        setReadings((prev) => {
          const updated = [...prev, data];
          // Mantém as últimas 50 amostras no gráfico
          if (updated.length > 50) {
            updated.shift();
          }
          return updated;
        });
      } catch (err) {
        console.error("Erro ao processar dados WS:", err);
      }
    };

    ws.onclose = () => {
      console.log(`[WS] Desconectado. Tentando reconectar em ${wsReconnectDelayRef.current}ms...`);
      reconnectTimeoutRef.current = setTimeout(() => {
        connectWebSocket();
        // Backoff exponencial para reconexão (máx 15 segundos)
        wsReconnectDelayRef.current = Math.min(wsReconnectDelayRef.current * 2, 15000);
      }, wsReconnectDelayRef.current);
    };

    ws.onerror = () => {
      ws.close();
    };
  };

  // Manipulador de salvar configurações
  const handleSaveConfig = async (e) => {
    e.preventDefault();
    setIsSaving(true);
    try {
      const res = await fetch("/api/config", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(config),
      });

      if (res.ok) {
        showToast("Configuração salva com sucesso!");
      } else {
        showToast("Falha ao salvar configuração.", true);
      }
    } catch {
      showToast("Erro de conexão ao salvar.", true);
    } finally {
      setIsSaving(false);
    }
  };

  // Alterna o Dark Mode
  useEffect(() => {
    if (darkMode) {
      document.documentElement.classList.add("dark");
    } else {
      document.documentElement.classList.remove("dark");
    }
  }, [darkMode]);

  // Ciclo de vida principal
  useEffect(() => {
    fetchData();
    connectWebSocket();

    // Polling do status BLE a cada 3 segundos
    checkBleStatus();
    const bleInterval = setInterval(checkBleStatus, 3000);

    return () => {
      clearInterval(bleInterval);
      if (wsRef.current) wsRef.current.close();
      if (reconnectTimeoutRef.current) clearTimeout(reconnectTimeoutRef.current);
    };
  }, []);

  // Helpers para Badges e Estados de Alerta
  const getSpo2State = (spo2) => {
    if (!spo2) return { text: "Sem dados", variant: "muted" };
    if (spo2 < config.spo2_min) return { text: "Crítico (Baixo)", variant: "danger" };
    return { text: "Saudável", variant: "success" };
  };

  const getBpmState = (bpm) => {
    if (!bpm) return { text: "Sem dados", variant: "muted" };
    if (bpm < config.bpm_min) return { text: "BPM Baixo", variant: "danger" };
    if (bpm > config.bpm_max) return { text: "BPM Alto", variant: "warning" };
    return { text: "Normal", variant: "success" };
  };

  const formatTime = (isoString) => {
    try {
      const date = new Date(isoString);
      return date.toLocaleTimeString("pt-BR", {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      });
    } catch {
      return "--:--:--";
    }
  };

  return (
    <div className="min-height-screen w-full bg-background text-foreground transition-colors duration-300 p-4 md:p-8 flex flex-col items-center">
      {/* Toast Notification */}
      {toast && (
        <div className={`fixed top-5 right-5 z-50 flex items-center gap-2 px-4 py-3 rounded-lg shadow-lg border text-sm transition-all duration-300 animate-slide-in ${toast.isError
            ? "bg-rose-500/20 border-rose-500/50 text-rose-700 dark:text-rose-300"
            : "bg-emerald-500/20 border-emerald-500/50 text-emerald-700 dark:text-emerald-300"
          }`}>
          {toast.isError ? <AlertTriangle className="h-4 w-4" /> : <CheckCircle2 className="h-4 w-4" />}
          <span>{toast.message}</span>
        </div>
      )}

      {/* Container Principal */}
      <div className="w-full max-w-6xl space-y-6">
        {/* Header */}
        <header className="flex flex-col sm:flex-row items-center justify-between gap-4 pb-6 border-b border-border/60">
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-primary/10 rounded-xl text-primary">
              <Activity className="h-7 w-7" />
            </div>
            <div>
              <h1 className="text-2xl font-bold tracking-tight">Monitor de Saúde BLE</h1>
              <p className="text-xs text-muted-foreground mt-0.5">Acompanhamento e alertas de SpO2/BPM em tempo real</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {/* Status do BLE */}
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg border border-border bg-secondary/50 text-foreground text-xs font-semibold transition-all">
              {bleConnected ? (
                <>
                  <span className="relative flex h-2 w-2">
                    <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                    <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
                  </span>
                  <span>{bleMessage || "Oxímetro Conectado"}</span>
                </>
              ) : (
                <>
                  <span className="relative flex h-2 w-2">
                    <span className="relative inline-flex rounded-full h-2 w-2 bg-amber-500"></span>
                  </span>
                  <span className="text-muted-foreground">{bleMessage || "Buscando oxímetro..."}</span>
                </>
              )}
            </div>

            {/* Dark Mode Toggle */}
            <button
              onClick={() => setDarkMode(!darkMode)}
              className="p-2 rounded-lg border border-border hover:bg-accent hover:text-accent-foreground transition-colors cursor-pointer"
              aria-label="Alternar tema"
            >
              {darkMode ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4 text-violet-600" />}
            </button>
          </div>
        </header>

        {/* Leituras em Tempo Real */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {/* Card: SpO2 */}
          <Card className="relative overflow-hidden group">
            <div className="absolute top-0 left-0 w-full h-[3px] bg-gradient-to-r from-violet-500 to-indigo-500" />
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle>Saturação de Oxigênio (SpO2)</CardTitle>
              <Activity className="h-5 w-5 text-indigo-500" />
            </CardHeader>
            <CardContent className="flex flex-col items-center py-6">
              <div className="flex items-baseline gap-1">
                <span className="text-7xl font-extrabold tracking-tighter">
                  {currentReading ? currentReading.spo2.toFixed(1) : "--"}
                </span>
                <span className="text-2xl font-bold text-muted-foreground">%</span>
              </div>

              <div className="mt-4 flex items-center gap-2">
                <Badge variant={getSpo2State(currentReading?.spo2).variant}>
                  {getSpo2State(currentReading?.spo2).text}
                </Badge>
                <span className="text-xs text-muted-foreground">
                  (Mínimo: {config.spo2_min}%)
                </span>
              </div>

              {/* Barra de Progresso Simples */}
              <div className="w-full bg-secondary h-2.5 rounded-full mt-6 overflow-hidden">
                <div
                  className={`h-full transition-all duration-1000 rounded-full ${currentReading?.spo2 < config.spo2_min ? "bg-rose-500" : "bg-indigo-500"
                    }`}
                  style={{ width: `${currentReading ? Math.min(100, Math.max(0, currentReading.spo2)) : 0}%` }}
                />
              </div>
            </CardContent>
          </Card>

          {/* Card: BPM */}
          <Card className="relative overflow-hidden group">
            <div className="absolute top-0 left-0 w-full h-[3px] bg-gradient-to-r from-pink-500 to-rose-500" />
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle>Frequência Cardíaca (BPM)</CardTitle>
              <Heart className={`h-5 w-5 text-rose-500 ${bleConnected ? "animate-pulse" : ""}`} />
            </CardHeader>
            <CardContent className="flex flex-col items-center py-6">
              <div className="flex items-baseline gap-1">
                <span className="text-7xl font-extrabold tracking-tighter">
                  {currentReading ? currentReading.bpm.toFixed(1) : "--"}
                </span>
                <span className="text-2xl font-bold text-muted-foreground">BPM</span>
              </div>

              <div className="mt-4 flex items-center gap-2">
                <Badge variant={getBpmState(currentReading?.bpm).variant}>
                  {getBpmState(currentReading?.bpm).text}
                </Badge>
                <span className="text-xs text-muted-foreground">
                  (Faixa: {config.bpm_min} - {config.bpm_max} BPM)
                </span>
              </div>

              {/* Ilustração Simples de Batimento */}
              <div className="w-full flex items-center justify-center gap-1.5 mt-8 h-10">
                {[...Array(10)].map((_, i) => (
                  <div
                    key={i}
                    className={`w-1 bg-rose-500 rounded-full transition-all duration-300 ${bleConnected ? "animate-bounce" : "h-2 bg-muted"
                      }`}
                    style={{
                      height: bleConnected ? `${Math.random() * 32 + 8}px` : "8px",
                      animationDelay: `${i * 100}ms`,
                      animationDuration: "0.8s"
                    }}
                  />
                ))}
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Gráfico de Tendência Temporal */}
        <Card>
          <CardHeader>
            <CardTitle>Gráfico de Linha do Tempo</CardTitle>
          </CardHeader>
          <CardContent className="h-80 w-full">
            {readings.length === 0 ? (
              <div className="h-full w-full flex flex-col items-center justify-center text-muted-foreground text-sm">
                <Activity className="h-10 w-10 text-muted/30 mb-2 animate-pulse" />
                <span>Nenhum dado recebido até o momento.</span>
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={readings} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                  <defs>
                    <linearGradient id="colorSpo2" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#6366f1" stopOpacity={0.2} />
                      <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
                    </linearGradient>
                    <linearGradient id="colorBpm" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#f43f5e" stopOpacity={0.2} />
                      <stop offset="95%" stopColor="#f43f5e" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="hsl(var(--border) / 0.4)" />
                  <XAxis
                    dataKey="timestamp"
                    tickFormatter={formatTime}
                    stroke="hsl(var(--muted-foreground))"
                    fontSize={10}
                    tick={{ fontFamily: "Space Grotesk, sans-serif" }}
                  />
                  <YAxis
                    yAxisId="left"
                    domain={[70, 100]}
                    stroke="#6366f1"
                    fontSize={10}
                    tick={{ fontFamily: "Space Grotesk, sans-serif" }}
                  />
                  <YAxis
                    yAxisId="right"
                    orientation="right"
                    domain={[40, 180]}
                    stroke="#f43f5e"
                    fontSize={10}
                    tick={{ fontFamily: "Space Grotesk, sans-serif" }}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "hsl(var(--card))",
                      borderColor: "hsl(var(--border))",
                      borderRadius: "8px",
                      color: "hsl(var(--foreground))",
                      fontFamily: "Space Grotesk, sans-serif"
                    }}
                    labelFormatter={(label) => `Hora: ${formatTime(label)}`}
                  />
                  <Area
                    yAxisId="left"
                    type="monotone"
                    dataKey="spo2"
                    name="SpO2 (%)"
                    stroke="#6366f1"
                    strokeWidth={2}
                    fillOpacity={1}
                    fill="url(#colorSpo2)"
                  />
                  <Area
                    yAxisId="right"
                    type="monotone"
                    dataKey="bpm"
                    name="BPM"
                    stroke="#f43f5e"
                    strokeWidth={2}
                    fillOpacity={1}
                    fill="url(#colorBpm)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        {/* Configurações & Logs */}
        <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
          {/* Card: Configurações */}
          <Card className="lg:col-span-2">
            <CardHeader>
              <CardTitle>
                <Settings2 className="h-5 w-5 text-primary" />
                Configurações de Alerta
              </CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSaveConfig} className="space-y-4">
                <div className="flex items-center gap-2 p-3 bg-primary/5 border border-primary/20 rounded-lg text-xs text-primary mb-2">
                  <Bell className="h-4 w-4" />
                  <span>Notificações via Telegram são enviadas imediatamente ao detectar parâmetros anormais.</span>
                </div>

                <InputGroup
                  label="Token do Telegram Bot"
                  id="telegram_token"
                  type="password"
                  placeholder="Seu token do Telegram"
                  value={config.telegram_token}
                  onChange={(e) => setConfig({ ...config, telegram_token: e.target.value })}
                />

                <InputGroup
                  label="ID do Chat"
                  id="chat_id"
                  type="text"
                  placeholder="ID do chat para envio"
                  value={config.chat_id}
                  onChange={(e) => setConfig({ ...config, chat_id: e.target.value })}
                />

                <div className="grid grid-cols-2 gap-4">
                  <InputGroup
                    label="SpO2 Mínimo (%)"
                    id="spo2_min"
                    type="number"
                    min="50"
                    max="150"
                    value={config.spo2_min}
                    onChange={(e) => setConfig({ ...config, spo2_min: parseInt(e.target.value) || 0 })}
                  />
                  <InputGroup
                    label="Intervalo de Alertas (s)"
                    id="cooldown_seconds"
                    type="number"
                    min="0"
                    value={config.cooldown_seconds}
                    onChange={(e) => setConfig({ ...config, cooldown_seconds: parseInt(e.target.value) || 0 })}
                  />
                </div>

                <div className="grid grid-cols-2 gap-4">
                  <InputGroup
                    label="BPM Mínimo"
                    id="bpm_min"
                    type="number"
                    min="30"
                    value={config.bpm_min}
                    onChange={(e) => setConfig({ ...config, bpm_min: parseInt(e.target.value) || 0 })}
                  />
                  <InputGroup
                    label="BPM Máximo"
                    id="bpm_max"
                    type="number"
                    min="100"
                    value={config.bpm_max}
                    onChange={(e) => setConfig({ ...config, bpm_max: parseInt(e.target.value) || 0 })}
                  />
                </div>

                <Button
                  type="submit"
                  disabled={isSaving}
                  icon={Save}
                  className="w-full mt-2"
                >
                  {isSaving ? "Salvando..." : "Salvar Configurações"}
                </Button>
              </form>
            </CardContent>
          </Card>

          {/* Card: Histórico recente */}
          <Card className="lg:col-span-3">
            <CardHeader>
              <CardTitle>
                <History className="h-5 w-5 text-primary" />
                Histórico Recente
              </CardTitle>
            </CardHeader>
            <CardContent className="p-0">
              <div className="overflow-x-auto max-h-[420px] overflow-y-auto">
                <table className="w-full text-sm text-left">
                  <thead className="text-xs text-muted-foreground uppercase bg-secondary/35 border-b border-border/50 sticky top-0 backdrop-blur-md">
                    <tr>
                      <th scope="col" className="px-6 py-3">Hora</th>
                      <th scope="col" className="px-6 py-3">SpO2</th>
                      <th scope="col" className="px-6 py-3">BPM</th>
                      <th scope="col" className="px-6 py-3">Estado</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border/40">
                    {readings.length === 0 ? (
                      <tr>
                        <td colSpan="4" className="px-6 py-8 text-center text-muted-foreground">
                          Aguardando leituras...
                        </td>
                      </tr>
                    ) : (
                      // Exibe na ordem inversa (mais recente primeiro) para a tabela
                      [...readings].reverse().slice(0, 15).map((r, i) => {
                        const isCritical = r.spo2 < config.spo2_min || r.bpm < config.bpm_min || r.bpm > config.bpm_max;
                        return (
                          <tr key={i} className="hover:bg-secondary/20 transition-colors">
                            <td className="px-6 py-3 font-mono">{formatTime(r.timestamp)}</td>
                            <td className="px-6 py-3 font-semibold">{r.spo2.toFixed(1)}%</td>
                            <td className="px-6 py-3">{r.bpm.toFixed(1)}</td>
                            <td className="px-6 py-3">
                              {isCritical ? (
                                <span className="inline-flex items-center gap-1.5 text-xs text-foreground font-semibold bg-secondary/60 px-2.5 py-1 rounded-md border border-border">
                                  <span className="w-1.5 h-1.5 rounded-full bg-rose-500 animate-pulse" /> Alerta
                                </span>
                              ) : (
                                <span className="inline-flex items-center gap-1.5 text-xs text-foreground font-semibold bg-secondary/60 px-2.5 py-1 rounded-md border border-border">
                                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" /> Normal
                                </span>
                              )}
                            </td>
                          </tr>
                        );
                      })
                    )}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
