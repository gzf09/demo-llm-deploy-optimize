import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Settings, Wifi, WifiOff, CheckCircle2, Loader2 } from "lucide-react";
import { useApp } from "@/contexts/AppContext";

export default function ServiceConfigPage() {
  const { t } = useApp();
  const [listenPort, setListenPort] = useState("8000");
  const [adminPort, setAdminPort] = useState("8001");
  const [backendAddress, setBackendAddress] = useState("");
  const [tokenizerPath, setTokenizerPath] = useState("");
  const [timeout, setTimeout] = useState("100");
  const [streamForward, setStreamForward] = useState(true);
  const [connectionStatus, setConnectionStatus] = useState<"idle" | "testing" | "success" | "error">("idle");
  const [serviceRunning, setServiceRunning] = useState(false);

  const testConnection = () => {
    setConnectionStatus("testing");
    window.setTimeout(() => {
      setConnectionStatus(backendAddress ? "success" : "error");
    }, 1500);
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
            <span className="text-xs text-muted-foreground ml-auto">{t("config.listenPort")}: {listenPort} → {t("config.backendAddr")} {backendAddress}</span>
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
              <Input value={listenPort} onChange={(e) => setListenPort(e.target.value)} className="mt-1 bg-secondary border-border" placeholder="8000" />
              <p className="text-[10px] text-muted-foreground mt-1">{t("config.range")}</p>
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">{t("config.adminPortLabel")}</Label>
              <Input value={adminPort} onChange={(e) => setAdminPort(e.target.value)} className="mt-1 bg-secondary border-border" placeholder="8001" />
              <p className="text-[10px] text-muted-foreground mt-1">{t("config.range")}</p>
            </div>
          </div>
        </div>

        <div className="rounded-lg border border-border bg-card p-5">
          <h2 className="text-sm font-semibold text-foreground mb-4">{t("config.backendService")}</h2>
          <div className="space-y-4">
            <div>
              <Label className="text-xs text-muted-foreground">{t("config.backendAddrLabel")}</Label>
              <div className="flex gap-2 mt-1">
                <Input value={backendAddress} onChange={(e) => setBackendAddress(e.target.value)} className="bg-secondary border-border" placeholder="10.0.1.100:8000" />
                <Button variant="outline" size="sm" onClick={testConnection} disabled={connectionStatus === "testing"} className="shrink-0">
                  {connectionStatus === "testing" ? <Loader2 className="h-4 w-4 animate-spin" /> :
                   connectionStatus === "success" ? <CheckCircle2 className="h-4 w-4 text-success" /> :
                   connectionStatus === "error" ? <WifiOff className="h-4 w-4 text-destructive" /> :
                   <Wifi className="h-4 w-4" />}
                  <span className="ml-1">{t("config.testConnection")}</span>
                </Button>
              </div>
              {connectionStatus === "success" && <p className="text-xs text-success mt-1">{t("config.connSuccess")}</p>}
              {connectionStatus === "error" && <p className="text-xs text-destructive mt-1">{t("config.connFail")}</p>}
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">{t("config.tokenizerPath")}</Label>
              <Input value={tokenizerPath} onChange={(e) => setTokenizerPath(e.target.value)} className="mt-1 bg-secondary border-border" placeholder="/models/Qwen2.5-72B-Instruct/" />
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">{t("config.timeout")}</Label>
              <Input value={timeout} onChange={(e) => setTimeout(e.target.value)} className="mt-1 bg-secondary border-border w-32" placeholder="100" />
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
          <Button onClick={() => setServiceRunning(!serviceRunning)} className={serviceRunning ? "bg-destructive hover:bg-destructive/90" : ""}>
            {serviceRunning ? t("config.stopService") : t("config.startService")}
          </Button>
          <Button variant="outline">{t("config.saveConfig")}</Button>
        </div>
      </div>
    </div>
  );
}
