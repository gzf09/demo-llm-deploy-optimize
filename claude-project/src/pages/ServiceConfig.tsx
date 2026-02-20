import { useState, useEffect, useCallback } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Settings, Wifi, WifiOff, CheckCircle2, Loader2, Plus, Minus } from "lucide-react";
import { useApp } from "@/contexts/AppContext";
import { toast } from "sonner";

// ---------------------------------------------------------------------------
// Types matching backend schemas
// ---------------------------------------------------------------------------

interface ProxyConfig {
  listen_port: number;
  admin_port: number;
  backend_addresses: string[];
  api_key: string;
  tokenizer_path: string;
  timeout: number;
  stream_forwarding: boolean;
}

interface ProxyStatus {
  running: boolean;
  config: ProxyConfig;
  uptime_seconds: number;
  connection_ok: boolean | null;
}

// ---------------------------------------------------------------------------
// API helpers
// ---------------------------------------------------------------------------

const API = "/api";

async function apiGetStatus(): Promise<ProxyStatus> {
  const res = await fetch(`${API}/proxy/status`);
  if (!res.ok) throw new Error("Failed to get status");
  return res.json();
}

async function apiGetConfig(): Promise<ProxyConfig> {
  const res = await fetch(`${API}/proxy/config`);
  if (!res.ok) throw new Error("Failed to get config");
  return res.json();
}

async function apiUpdateConfig(cfg: ProxyConfig): Promise<ProxyConfig> {
  const res = await fetch(`${API}/proxy/config`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(cfg),
  });
  if (!res.ok) throw new Error("Failed to update config");
  return res.json();
}

async function apiStart(): Promise<ProxyStatus> {
  const res = await fetch(`${API}/proxy/start`, { method: "POST" });
  if (!res.ok) throw new Error("Failed to start");
  return res.json();
}

async function apiStop(): Promise<ProxyStatus> {
  const res = await fetch(`${API}/proxy/stop`, { method: "POST" });
  if (!res.ok) throw new Error("Failed to stop");
  return res.json();
}

async function apiTestConnection(): Promise<{success: boolean; models: string[]; error: string}> {
  const res = await fetch(`${API}/proxy/test-connection`, { method: "POST" });
  if (!res.ok) throw new Error("Failed to test connection");
  return res.json();
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function ServiceConfigPage() {
  const { t } = useApp();
  const [listenPort, setListenPort] = useState("10080");
  const [adminPort, setAdminPort] = useState("10081");
  const [backendAddresses, setBackendAddresses] = useState(["http://127.0.0.1:8000"]);
  const [apiKey, setApiKey] = useState("");
  const [tokenizerPath, setTokenizerPath] = useState("");
  const [timeout, setTimeout] = useState("30");
  const [streamForward, setStreamForward] = useState(true);
  const [connectionStatus, setConnectionStatus] = useState<"idle" | "testing" | "success" | "error">("idle");
  const [connectionModels, setConnectionModels] = useState<string[]>([]);
  const [connectionError, setConnectionError] = useState("");
  const [serviceRunning, setServiceRunning] = useState(false);

  const isPortInRange = (port: string) => {
    const n = parseInt(port, 10);
    return !isNaN(n) && n >= 1024 && n <= 65535;
  };

  const portConflict = listenPort === adminPort && listenPort !== "";
  const listenPortRangeError = listenPort !== "" && !isPortInRange(listenPort);
  const adminPortRangeError = adminPort !== "" && !isPortInRange(adminPort);

  // Load initial config and status from API
  const loadState = useCallback(async () => {
    try {
      const [cfg, st] = await Promise.all([apiGetConfig(), apiGetStatus()]);
      setListenPort(String(cfg.listen_port));
      setAdminPort(String(cfg.admin_port));
      setBackendAddresses(cfg.backend_addresses.length > 0 ? cfg.backend_addresses : [""]);
      setApiKey(cfg.api_key || "");
      setTokenizerPath(cfg.tokenizer_path);
      setTimeout(String(cfg.timeout));
      setStreamForward(cfg.stream_forwarding);
      setServiceRunning(st.running);
    } catch {
      // Use defaults on first load failure (backend may not have saved config yet)
    }
  }, []);

  useEffect(() => {
    loadState();
  }, [loadState]);

  const buildConfig = (): ProxyConfig => ({
    listen_port: parseInt(listenPort, 10) || 10080,
    admin_port: parseInt(adminPort, 10) || 10081,
    backend_addresses: backendAddresses.filter((a) => a.trim()),
    api_key: apiKey,
    tokenizer_path: tokenizerPath,
    timeout: parseInt(timeout, 10) || 30,
    stream_forwarding: streamForward,
  });

  const testConnection = async () => {
    setConnectionStatus("testing");
    setConnectionError("");
    try {
      // Save config first so backend uses latest api_key
      await apiUpdateConfig(buildConfig());
      const result = await apiTestConnection();
      if (result.success) {
        setConnectionStatus("success");
        setConnectionModels(result.models);
      } else {
        setConnectionStatus("error");
        setConnectionError(result.error || t("config.connFail"));
      }
    } catch (err) {
      setConnectionStatus("error");
      const msg = err instanceof Error ? err.message : String(err);
      setConnectionError(msg.includes("fetch") || msg.includes("Failed") ? t("config.connBackendFail") : msg);
    }
  };

  const handleSaveConfig = async () => {
    try {
      await apiUpdateConfig(buildConfig());
      toast.success(t("config.saved"));
    } catch {
      toast.error(t("config.saveFailed"));
    }
  };

  const handleToggleService = async () => {
    try {
      if (serviceRunning) {
        const st = await apiStop();
        setServiceRunning(st.running);
      } else {
        // Save config first, then start
        await apiUpdateConfig(buildConfig());
        const st = await apiStart();
        setServiceRunning(st.running);
      }
    } catch {
      toast.error(serviceRunning ? t("config.stopFailed") : t("config.startFailed"));
    }
  };

  const updateAddress = (index: number, value: string) => {
    const updated = [...backendAddresses];
    updated[index] = value;
    setBackendAddresses(updated);
  };

  const addAddress = () => {
    setBackendAddresses([...backendAddresses, ""]);
  };

  const removeAddress = (index: number) => {
    setBackendAddresses(backendAddresses.filter((_, i) => i !== index));
  };

  return (
    <div>
      <div className="mb-6">
        <div className="flex items-center gap-2 mb-1">
          <Settings className="h-5 w-5 text-primary" />
          <h1 className="text-xl font-bold text-foreground">{t("config.title")}</h1>
        </div>
        <p className="text-sm text-muted-foreground">{t("config.desc")}</p>
      </div>

      <div className={`mb-6 rounded-lg border px-4 py-3 flex items-center gap-3 ${
        serviceRunning ? "border-success/30 bg-success/5" : "border-border bg-card"
      }`}>
        {serviceRunning ? (
          <>
            <div className="h-2 w-2 rounded-full bg-success animate-pulse-glow" />
            <span className="text-sm font-medium text-success">{t("config.running")}</span>
            <div className="text-xs text-muted-foreground ml-auto">
              <span>{t("config.listenPort")}: {listenPort}</span>
              <span className="mx-1">&rarr;</span>
              <span>{t("config.backendAddr")} {backendAddresses.filter((a) => a.trim()).join(", ")}</span>
            </div>
          </>
        ) : (
          <>
            <div className="h-2 w-2 rounded-full bg-muted-foreground" />
            <span className="text-sm text-muted-foreground">{t("config.stopped")}</span>
          </>
        )}
      </div>

      <div className="grid gap-6 max-w-2xl">
        <div className="rounded-lg border border-border bg-card p-5">
          <h2 className="text-sm font-semibold text-foreground mb-4">{t("config.portConfig")}</h2>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <Label className="text-xs text-muted-foreground">{t("config.listenPortLabel")}</Label>
              <Input value={listenPort} onChange={(e) => setListenPort(e.target.value)} className={`mt-1 bg-secondary border-border ${listenPortRangeError || portConflict ? "border-destructive" : ""}`} placeholder="10080" />
              <p className="text-[10px] text-muted-foreground mt-1">{t("config.range")}</p>
              {listenPortRangeError && <p className="text-[10px] text-destructive mt-1">{t("config.portRangeError")}</p>}
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">{t("config.adminPortLabel")}</Label>
              <Input value={adminPort} onChange={(e) => setAdminPort(e.target.value)} className={`mt-1 bg-secondary border-border ${adminPortRangeError || portConflict ? "border-destructive" : ""}`} placeholder="10081" />
              <p className="text-[10px] text-muted-foreground mt-1">{t("config.range")}</p>
              {adminPortRangeError && <p className="text-[10px] text-destructive mt-1">{t("config.portRangeError")}</p>}
            </div>
          </div>
          {portConflict && (
            <p className="text-xs text-destructive mt-3">{t("config.portConflict")}</p>
          )}
        </div>

        <div className="rounded-lg border border-border bg-card p-5">
          <h2 className="text-sm font-semibold text-foreground mb-4">{t("config.backendService")}</h2>
          <div className="space-y-4">
            <div>
              <Label className="text-xs text-muted-foreground">{t("config.backendAddrLabel")}</Label>
              <div className="space-y-2 mt-1">
                {backendAddresses.map((addr, idx) => (
                  <div key={idx} className="flex gap-2">
                    <Input
                      value={addr}
                      onChange={(e) => updateAddress(idx, e.target.value)}
                      className="bg-secondary border-border"
                      placeholder="http://10.0.1.100:8000"
                    />
                    {backendAddresses.length > 1 && (
                      <Button variant="ghost" size="sm" className="text-destructive h-9 px-2 shrink-0" onClick={() => removeAddress(idx)}>
                        <Minus className="h-3 w-3 mr-1" />{t("config.removeAddress")}
                      </Button>
                    )}
                  </div>
                ))}
                <div className="flex gap-2">
                  <Button variant="outline" size="sm" onClick={addAddress}>
                    <Plus className="h-3 w-3 mr-1" />{t("config.addAddress")}
                  </Button>
                  <Button variant="outline" size="sm" onClick={testConnection} disabled={connectionStatus === "testing"} className="shrink-0">
                    {connectionStatus === "testing" ? <Loader2 className="h-4 w-4 animate-spin" /> :
                     connectionStatus === "success" ? <CheckCircle2 className="h-4 w-4 text-success" /> :
                     connectionStatus === "error" ? <WifiOff className="h-4 w-4 text-destructive" /> :
                     <Wifi className="h-4 w-4" />}
                    <span className="ml-1">{t("config.testConnection")}</span>
                  </Button>
                </div>
              </div>
              {connectionStatus === "success" && <p className="text-xs text-success mt-1">{t("config.connModels")}{connectionModels.join(", ") || "N/A"}</p>}
              {connectionStatus === "error" && <p className="text-xs text-destructive mt-1">✗ {connectionError || t("config.connFail")}</p>}
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">{t("common.apiKey")}</Label>
              <Input type="password" value={apiKey} onChange={(e) => setApiKey(e.target.value)} className="mt-1 bg-secondary border-border" placeholder="sk-..." />
              <p className="text-[10px] text-muted-foreground mt-1">{t("common.apiKeyDesc")}</p>
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">{t("config.tokenizerPath")}</Label>
              <Input value={tokenizerPath} onChange={(e) => setTokenizerPath(e.target.value)} className="mt-1 bg-secondary border-border" placeholder="/models/Qwen2.5-72B-Instruct/" />
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">{t("config.timeout")}</Label>
              <Input value={timeout} onChange={(e) => setTimeout(e.target.value)} className="mt-1 bg-secondary border-border w-32" placeholder="30" />
            </div>
          </div>
        </div>

        <div className="rounded-lg border border-border bg-card p-5">
          <h2 className="text-sm font-semibold text-foreground mb-4">{t("config.advanced")}</h2>
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-foreground">{t("config.streamForward")}</p>
              <p className="text-xs text-muted-foreground">{t("config.streamForwardDesc")}</p>
            </div>
            <Switch checked={streamForward} onCheckedChange={setStreamForward} />
          </div>
        </div>

        <div className="flex gap-3">
          <Button
            onClick={handleToggleService}
            className={serviceRunning ? "bg-destructive hover:bg-destructive/90" : ""}
            disabled={portConflict || listenPortRangeError || adminPortRangeError}
          >
            {serviceRunning ? t("config.stopService") : t("config.startService")}
          </Button>
          <Button variant="outline" onClick={handleSaveConfig}>{t("config.saveConfig")}</Button>
        </div>
      </div>
    </div>
  );
}
