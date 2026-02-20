import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Rocket, CheckCircle2, Loader2, Server, AlertCircle } from "lucide-react";
import { useApp } from "@/contexts/AppContext";

type DeployStatus = "idle" | "validating" | "deploying" | "health-check" | "ready" | "error";

export default function DeployPage() {
  const { t } = useApp();
  const [namespace, setNamespace] = useState("");
  const [modelName, setModelName] = useState("");
  const [modelPath, setModelPath] = useState("");
  const [deviceIds, setDeviceIds] = useState("0,1,2,3");
  const [cpuMem, setCpuMem] = useState("5");
  const [gpuMem, setGpuMem] = useState("-1");
  const [port, setPort] = useState("10001");
  const [status, setStatus] = useState<DeployStatus>("idle");

  const deploy = () => {
    setStatus("validating");
    window.setTimeout(() => setStatus("deploying"), 1500);
    window.setTimeout(() => setStatus("health-check"), 4000);
    window.setTimeout(() => setStatus("ready"), 7000);
  };

  const statusLabels: Record<DeployStatus, string> = {
    idle: t("deploy.idle"),
    validating: t("deploy.validating"),
    deploying: t("deploy.deploying"),
    "health-check": t("deploy.healthCheck"),
    ready: t("deploy.ready"),
    error: t("deploy.error"),
  };

  const statusColors: Record<DeployStatus, string> = {
    idle: "bg-muted-foreground",
    validating: "bg-warning",
    deploying: "bg-primary",
    "health-check": "bg-primary",
    ready: "bg-success",
    error: "bg-destructive",
  };

  return (
    <div>
      <div className="mb-6">
        <div className="flex items-center gap-2 mb-1">
          <Rocket className="h-5 w-5 text-primary" />
          <h1 className="text-xl font-bold text-foreground">{t("deploy.title")}</h1>
        </div>
        <p className="text-sm text-muted-foreground">{t("deploy.desc")}</p>
      </div>

      {status !== "idle" && (
        <div className={`mb-6 rounded-lg border px-4 py-3 flex items-center gap-3 ${
          status === "ready" ? "border-success/30 bg-success/5" :
          status === "error" ? "border-destructive/30 bg-destructive/5" :
          "border-primary/30 bg-primary/5"
        }`}>
          <div className={`h-2 w-2 rounded-full ${statusColors[status]} ${status !== "ready" && status !== "error" ? "animate-pulse-glow" : ""}`} />
          <div className="flex items-center gap-1.5">
            {(status === "validating" || status === "deploying" || status === "health-check") && <Loader2 className="h-3 w-3 animate-spin" />}
            {status === "ready" && <CheckCircle2 className="h-3 w-3" />}
            {status === "error" && <AlertCircle className="h-3 w-3" />}
            <span className="text-sm font-medium text-foreground">{statusLabels[status]}</span>
          </div>
          {status === "ready" && <span className="text-xs text-muted-foreground ml-auto">{t("deploy.serviceAddr")} 10.0.1.101:{port}</span>}
        </div>
      )}

      {status === "ready" && (
        <div className="rounded-lg border border-border bg-card p-5 mb-6">
          <h2 className="text-sm font-semibold text-foreground mb-3 flex items-center gap-2">
            <Server className="h-4 w-4 text-success" />{t("deploy.runningService")}
          </h2>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
            <div>
              <p className="text-[10px] text-muted-foreground">{t("deploy.modelName")}</p>
              <p className="text-foreground font-medium">{modelName || "Qwen2.5-72B"}</p>
            </div>
            <div>
              <p className="text-[10px] text-muted-foreground">{t("deploy.gpuDevices")}</p>
              <p className="text-foreground font-mono">{deviceIds}</p>
            </div>
            <div>
              <p className="text-[10px] text-muted-foreground">{t("deploy.inferEngine")}</p>
              <Badge variant="outline" className="text-[10px]">MindIE v1.0</Badge>
            </div>
            <div>
              <p className="text-[10px] text-muted-foreground">{t("deploy.optTech")}</p>
              <div className="flex gap-1 flex-wrap">
                <Badge variant="outline" className="text-[10px]">{t("deploy.specDecode")}</Badge>
                <Badge variant="outline" className="text-[10px]">Prefix Cache</Badge>
              </div>
            </div>
          </div>
          <div className="flex gap-2 mt-4">
            <Button size="sm" variant="outline">{t("deploy.restart")}</Button>
            <Button size="sm" variant="outline">{t("deploy.viewLogs")}</Button>
            <Button size="sm" variant="outline" className="text-destructive hover:text-destructive">{t("deploy.stopService")}</Button>
          </div>
        </div>
      )}

      <div className="grid gap-6 max-w-2xl">
        <div className="rounded-lg border border-border bg-card p-5">
          <h2 className="text-sm font-semibold text-foreground mb-4">{t("deploy.k8sConfig")}</h2>
          <div>
            <Label className="text-xs text-muted-foreground">Namespace *</Label>
            <Input value={namespace} onChange={(e) => setNamespace(e.target.value)} className="mt-1 bg-secondary border-border" placeholder="aicp-inference" />
          </div>
        </div>

        <div className="rounded-lg border border-border bg-card p-5">
          <h2 className="text-sm font-semibold text-foreground mb-4">{t("deploy.modelConfig")}</h2>
          <div className="space-y-4">
            <div>
              <Label className="text-xs text-muted-foreground">{t("deploy.modelNameLabel")}</Label>
              <Input value={modelName} onChange={(e) => setModelName(e.target.value)} className="mt-1 bg-secondary border-border" placeholder="Qwen2.5-72B-Instruct" />
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">{t("deploy.modelWeightPath")}</Label>
              <Input value={modelPath} onChange={(e) => setModelPath(e.target.value)} className="mt-1 bg-secondary border-border" placeholder="/data/models/Qwen2.5-72B-Instruct/" />
            </div>
          </div>
        </div>

        <div className="rounded-lg border border-border bg-card p-5">
          <h2 className="text-sm font-semibold text-foreground mb-4">{t("deploy.computeResources")}</h2>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <Label className="text-xs text-muted-foreground">{t("deploy.gpuDeviceId")}</Label>
              <Input value={deviceIds} onChange={(e) => setDeviceIds(e.target.value)} className="mt-1 bg-secondary border-border" placeholder="0,1,2,3" />
              <p className="text-[10px] text-muted-foreground mt-1">{t("deploy.gpuDeviceIdDesc")}</p>
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">{t("deploy.servicePort")}</Label>
              <Input value={port} onChange={(e) => setPort(e.target.value)} className="mt-1 bg-secondary border-border" placeholder="10001" />
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">{t("deploy.cpuMem")}</Label>
              <Input value={cpuMem} onChange={(e) => setCpuMem(e.target.value)} className="mt-1 bg-secondary border-border" />
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">{t("deploy.gpuMem")}</Label>
              <Input value={gpuMem} onChange={(e) => setGpuMem(e.target.value)} className="mt-1 bg-secondary border-border" />
              <p className="text-[10px] text-muted-foreground mt-1">{t("deploy.gpuMemDesc")}</p>
            </div>
          </div>
        </div>

        <div className="rounded-lg border border-dashed border-primary/30 bg-primary/5 p-5 font-mono text-xs">
          <p className="text-primary font-semibold mb-2">{t("deploy.resourceSummary")}</p>
          <div className="space-y-1 text-foreground">
            <p>{t("deploy.inferEngineLabel")}　　MindIE v1.0</p>
            <p>{t("deploy.modelName")}　　{modelName || "—"}</p>
            <p>{t("deploy.gpuCount")}　　{deviceIds ? deviceIds.split(",").length : 0} x NPU</p>
            <p>{t("deploy.gpuDevicesLabel")}　　[{deviceIds}]</p>
            <p>{t("deploy.memReq")}　　{cpuMem} GB</p>
            <p>{t("deploy.portLabel")}　　{port}</p>
            <p>{t("deploy.optTechLabel")}　　{t("deploy.optTechValue")}</p>
          </div>
        </div>

        <Button onClick={deploy} disabled={status !== "idle" && status !== "ready" && status !== "error"}>
          <Rocket className="h-4 w-4 mr-1" />
          {status === "ready" ? t("deploy.redeploy") : t("deploy.confirmDeploy")}
        </Button>
      </div>
    </div>
  );
}
