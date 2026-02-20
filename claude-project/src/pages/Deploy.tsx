import { useState, useEffect, useRef, useCallback } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Rocket, CheckCircle2, Loader2, Server, AlertCircle, FileText, Trash2 } from "lucide-react";
import { useApp } from "@/contexts/AppContext";
import { toast } from "sonner";

// ---------------------------------------------------------------------------
// Types matching backend models
// ---------------------------------------------------------------------------

interface DeployFormData {
  namespace: string;
  image: string;
  model_name: string;
  model_path: string;
  gpu_count: number;
  port: number;
  replicas: number;
  image_pull_secret: string;
  pvc_name: string;
  gpu_resource_key: string;
  cpu_request: string;
  memory_request: string;
}

interface DeployResult {
  name: string;
  namespace: string;
  status: string;
  service_address: string;
}

interface DeployStatusResp {
  name: string;
  namespace: string;
  ready_replicas: number;
  replicas: number;
  status: string; // "deploying" | "ready" | "error" | "not_found"
  service_address: string;
  message: string;
}

type UIStatus = "idle" | "submitting" | "deploying" | "ready" | "error";

// ---------------------------------------------------------------------------
// API helpers
// ---------------------------------------------------------------------------

const API_BASE = "/api";

async function apiDeploy(data: DeployFormData): Promise<DeployResult> {
  const body: Record<string, unknown> = {
    namespace: data.namespace,
    image: data.image,
    model_name: data.model_name,
    model_path: data.model_path,
    gpu_count: data.gpu_count,
    port: data.port,
    replicas: data.replicas,
    gpu_resource_key: data.gpu_resource_key,
    cpu_request: data.cpu_request,
    memory_request: data.memory_request,
  };
  if (data.image_pull_secret) body.image_pull_secret = data.image_pull_secret;
  if (data.pvc_name) body.pvc_name = data.pvc_name;

  const res = await fetch(`${API_BASE}/deploy`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Deploy request failed");
  }
  return res.json();
}

async function apiGetStatus(name: string, namespace: string): Promise<DeployStatusResp> {
  const res = await fetch(`${API_BASE}/deploy/${name}/status?namespace=${namespace}`);
  if (!res.ok) throw new Error("Failed to get status");
  return res.json();
}

async function apiGetLogs(name: string, namespace: string, tail = 200): Promise<string> {
  const res = await fetch(`${API_BASE}/deploy/${name}/logs?namespace=${namespace}&tail=${tail}`);
  if (!res.ok) throw new Error("Failed to get logs");
  const data = await res.json();
  return data.logs;
}

async function apiRestart(name: string, namespace: string): Promise<void> {
  const res = await fetch(`${API_BASE}/deploy/${name}/restart?namespace=${namespace}`, { method: "POST" });
  if (!res.ok) throw new Error("Restart failed");
}

async function apiDelete(name: string, namespace: string): Promise<void> {
  const res = await fetch(`${API_BASE}/deploy/${name}?namespace=${namespace}`, { method: "DELETE" });
  if (!res.ok) throw new Error("Delete failed");
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

const DEFAULTS: DeployFormData = {
  namespace: "default",
  image: "",
  model_name: "",
  model_path: "",
  gpu_count: 1,
  port: 10001,
  replicas: 1,
  image_pull_secret: "",
  pvc_name: "",
  gpu_resource_key: "nvidia.com/gpu",
  cpu_request: "4",
  memory_request: "8Gi",
};

export default function DeployPage() {
  const { t } = useApp();

  // Form state
  const [form, setForm] = useState<DeployFormData>({ ...DEFAULTS });
  const set = <K extends keyof DeployFormData>(key: K, value: DeployFormData[K]) =>
    setForm((prev) => ({ ...prev, [key]: value }));

  // Deploy state
  const [uiStatus, setUiStatus] = useState<UIStatus>("idle");
  const [deployedName, setDeployedName] = useState("");
  const [deployedNs, setDeployedNs] = useState("");
  const [serviceAddr, setServiceAddr] = useState("");
  const [statusMsg, setStatusMsg] = useState("");
  const [readyReplicas, setReadyReplicas] = useState(0);
  const [totalReplicas, setTotalReplicas] = useState(0);

  // Log viewer
  const [logOpen, setLogOpen] = useState(false);
  const [logContent, setLogContent] = useState("");

  // Status polling
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const stopPolling = useCallback(() => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }, []);

  const startPolling = useCallback(
    (name: string, ns: string) => {
      stopPolling();
      pollRef.current = setInterval(async () => {
        try {
          const st = await apiGetStatus(name, ns);
          setReadyReplicas(st.ready_replicas);
          setTotalReplicas(st.replicas);
          setServiceAddr(st.service_address);
          setStatusMsg(st.message);
          if (st.status === "ready") {
            setUiStatus("ready");
            stopPolling();
          } else if (st.status === "error") {
            setUiStatus("error");
            setStatusMsg(st.message);
            stopPolling();
          }
        } catch {
          // ignore transient errors, keep polling
        }
      }, 5000);
    },
    [stopPolling],
  );

  useEffect(() => () => stopPolling(), [stopPolling]);

  // ---------------------------------------------------------------------------
  // Actions
  // ---------------------------------------------------------------------------

  const handleDeploy = async () => {
    if (!form.namespace || !form.image || !form.model_name || !form.model_path) {
      toast.error(t("deploy.missingFields"));
      return;
    }
    setUiStatus("submitting");
    try {
      const result = await apiDeploy(form);
      setDeployedName(result.name);
      setDeployedNs(form.namespace);
      setServiceAddr(result.service_address);
      setUiStatus("deploying");
      toast.success(t("deploy.submitted"));
      startPolling(result.name, form.namespace);
    } catch (err: unknown) {
      setUiStatus("error");
      const msg = err instanceof Error ? err.message : String(err);
      setStatusMsg(msg);
      toast.error(msg);
    }
  };

  const handleRestart = async () => {
    try {
      toast(t("deploy.restarting"));
      await apiRestart(deployedName, deployedNs);
      setUiStatus("deploying");
      startPolling(deployedName, deployedNs);
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Restart failed");
    }
  };

  const handleStop = async () => {
    try {
      toast(t("deploy.stopping"));
      await apiDelete(deployedName, deployedNs);
      stopPolling();
      setUiStatus("idle");
      setDeployedName("");
      setServiceAddr("");
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Stop failed");
    }
  };

  const handleViewLogs = async () => {
    setLogOpen(true);
    setLogContent("Loading...");
    try {
      const logs = await apiGetLogs(deployedName, deployedNs);
      setLogContent(logs);
    } catch {
      setLogContent("(failed to load logs)");
    }
  };

  // ---------------------------------------------------------------------------
  // Status display helpers
  // ---------------------------------------------------------------------------

  const statusLabels: Record<UIStatus, string> = {
    idle: t("deploy.idle"),
    submitting: t("deploy.validating"),
    deploying: t("deploy.deploying"),
    ready: t("deploy.ready"),
    error: t("deploy.error"),
  };

  const statusColors: Record<UIStatus, string> = {
    idle: "bg-muted-foreground",
    submitting: "bg-warning",
    deploying: "bg-primary",
    ready: "bg-success",
    error: "bg-destructive",
  };

  const isDeploying = uiStatus === "submitting" || uiStatus === "deploying";
  const canDeploy = uiStatus === "idle" || uiStatus === "ready" || uiStatus === "error";

  // ---------------------------------------------------------------------------
  // Render
  // ---------------------------------------------------------------------------

  return (
    <div>
      <div className="mb-6">
        <div className="flex items-center gap-2 mb-1">
          <Rocket className="h-5 w-5 text-primary" />
          <h1 className="text-xl font-bold text-foreground">{t("deploy.title")}</h1>
        </div>
        <p className="text-sm text-muted-foreground">{t("deploy.desc")}</p>
      </div>

      {/* Status bar */}
      {uiStatus !== "idle" && (
        <div
          className={`mb-6 rounded-lg border px-4 py-3 flex items-center gap-3 ${
            uiStatus === "ready"
              ? "border-success/30 bg-success/5"
              : uiStatus === "error"
                ? "border-destructive/30 bg-destructive/5"
                : "border-primary/30 bg-primary/5"
          }`}
        >
          <div
            className={`h-2 w-2 rounded-full ${statusColors[uiStatus]} ${isDeploying ? "animate-pulse-glow" : ""}`}
          />
          <div className="flex items-center gap-1.5">
            {isDeploying && <Loader2 className="h-3 w-3 animate-spin" />}
            {uiStatus === "ready" && <CheckCircle2 className="h-3 w-3" />}
            {uiStatus === "error" && <AlertCircle className="h-3 w-3" />}
            <span className="text-sm font-medium text-foreground">{statusLabels[uiStatus]}</span>
          </div>
          {uiStatus === "deploying" && totalReplicas > 0 && (
            <span className="text-xs text-muted-foreground ml-auto">
              {readyReplicas}/{totalReplicas} replicas
            </span>
          )}
          {uiStatus === "ready" && serviceAddr && (
            <span className="text-xs text-muted-foreground ml-auto">
              {t("deploy.serviceAddr")} {serviceAddr}
            </span>
          )}
          {uiStatus === "error" && statusMsg && (
            <span className="text-xs text-destructive ml-auto">{statusMsg}</span>
          )}
        </div>
      )}

      {/* Running service card */}
      {uiStatus === "ready" && (
        <div className="rounded-lg border border-border bg-card p-5 mb-6">
          <h2 className="text-sm font-semibold text-foreground mb-3 flex items-center gap-2">
            <Server className="h-4 w-4 text-success" />
            {t("deploy.runningService")}
          </h2>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
            <div>
              <p className="text-[10px] text-muted-foreground">{t("deploy.modelName")}</p>
              <p className="text-foreground font-medium">{form.model_name}</p>
            </div>
            <div>
              <p className="text-[10px] text-muted-foreground">{t("deploy.gpuCount")}</p>
              <p className="text-foreground font-mono">{form.gpu_count}x {form.gpu_resource_key.split("/").pop()}</p>
            </div>
            <div>
              <p className="text-[10px] text-muted-foreground">{t("deploy.replicas")}</p>
              <p className="text-foreground font-mono">{readyReplicas}/{totalReplicas}</p>
            </div>
            <div>
              <p className="text-[10px] text-muted-foreground">{t("deploy.serviceAddr")}</p>
              <p className="text-foreground font-mono text-xs">{serviceAddr}</p>
            </div>
          </div>
          <div className="flex gap-2 mt-4">
            <Button size="sm" variant="outline" onClick={handleRestart}>
              {t("deploy.restart")}
            </Button>
            <Button size="sm" variant="outline" onClick={handleViewLogs}>
              <FileText className="h-3 w-3 mr-1" />
              {t("deploy.viewLogs")}
            </Button>
            <Button
              size="sm"
              variant="outline"
              className="text-destructive hover:text-destructive"
              onClick={handleStop}
            >
              <Trash2 className="h-3 w-3 mr-1" />
              {t("deploy.stopService")}
            </Button>
          </div>
        </div>
      )}

      {/* Log viewer dialog */}
      <Dialog open={logOpen} onOpenChange={setLogOpen}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>{t("deploy.logTitle")}</DialogTitle>
            <DialogDescription>
              {deployedName} @ {deployedNs}
            </DialogDescription>
          </DialogHeader>
          <ScrollArea className="h-80 rounded-md border border-border bg-secondary p-3">
            <pre className="text-xs font-mono text-foreground whitespace-pre-wrap">{logContent}</pre>
          </ScrollArea>
        </DialogContent>
      </Dialog>

      <div className={`grid gap-6 max-w-2xl ${isDeploying ? "opacity-60 pointer-events-none" : ""}`}>
        {/* Required: Namespace + Image */}
        <div className="rounded-lg border border-border bg-card p-5">
          <h2 className="text-sm font-semibold text-foreground mb-4">{t("deploy.basicConfig")}</h2>
          <div className="space-y-4">
            <div>
              <Label className="text-xs text-muted-foreground">{t("deploy.namespace")} *</Label>
              <Input
                value={form.namespace}
                onChange={(e) => set("namespace", e.target.value)}
                className="mt-1 bg-secondary border-border"
                placeholder="default"
              />
              <p className="text-[10px] text-muted-foreground mt-1">{t("deploy.namespaceDesc")}</p>
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">{t("deploy.image")} *</Label>
              <Input
                value={form.image}
                onChange={(e) => set("image", e.target.value)}
                className="mt-1 bg-secondary border-border"
                placeholder="registry.local/vllm:v0.4"
              />
              <p className="text-[10px] text-muted-foreground mt-1">{t("deploy.imageDesc")}</p>
            </div>
          </div>
        </div>

        {/* Required: Model */}
        <div className="rounded-lg border border-border bg-card p-5">
          <h2 className="text-sm font-semibold text-foreground mb-4">{t("deploy.modelConfig")}</h2>
          <div className="space-y-4">
            <div>
              <Label className="text-xs text-muted-foreground">{t("deploy.modelNameLabel")} *</Label>
              <Input
                value={form.model_name}
                onChange={(e) => set("model_name", e.target.value)}
                className="mt-1 bg-secondary border-border"
                placeholder="Qwen2.5-72B-Instruct"
              />
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">{t("deploy.modelWeightPath")} *</Label>
              <Input
                value={form.model_path}
                onChange={(e) => set("model_path", e.target.value)}
                className="mt-1 bg-secondary border-border"
                placeholder="/data/models/Qwen2.5-72B-Instruct/"
              />
              <p className="text-[10px] text-muted-foreground mt-1">{t("deploy.modelPathDesc")}</p>
            </div>
          </div>
        </div>

        {/* Compute resources */}
        <div className="rounded-lg border border-border bg-card p-5">
          <h2 className="text-sm font-semibold text-foreground mb-4">{t("deploy.computeResources")}</h2>
          <div className="grid grid-cols-3 gap-4">
            <div>
              <Label className="text-xs text-muted-foreground">{t("deploy.gpuCount")}</Label>
              <Input
                type="number"
                min={0}
                max={64}
                value={form.gpu_count}
                onChange={(e) => set("gpu_count", parseInt(e.target.value) || 0)}
                className="mt-1 bg-secondary border-border"
              />
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">{t("deploy.gpuResourceKey")}</Label>
              <Select value={form.gpu_resource_key} onValueChange={(v) => set("gpu_resource_key", v)}>
                <SelectTrigger className="mt-1 bg-secondary border-border">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="nvidia.com/gpu">NVIDIA GPU</SelectItem>
                  <SelectItem value="huawei.com/Ascend910">Ascend NPU</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">{t("deploy.servicePort")}</Label>
              <Input
                type="number"
                min={1024}
                max={65535}
                value={form.port}
                onChange={(e) => set("port", parseInt(e.target.value) || 10001)}
                className="mt-1 bg-secondary border-border"
              />
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">{t("deploy.replicas")}</Label>
              <Input
                type="number"
                min={1}
                max={16}
                value={form.replicas}
                onChange={(e) => set("replicas", parseInt(e.target.value) || 1)}
                className="mt-1 bg-secondary border-border"
              />
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">{t("deploy.cpuRequest")}</Label>
              <Input
                value={form.cpu_request}
                onChange={(e) => set("cpu_request", e.target.value)}
                className="mt-1 bg-secondary border-border"
                placeholder="4"
              />
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">{t("deploy.memoryRequest")}</Label>
              <Input
                value={form.memory_request}
                onChange={(e) => set("memory_request", e.target.value)}
                className="mt-1 bg-secondary border-border"
                placeholder="8Gi"
              />
            </div>
          </div>
        </div>

        {/* Advanced (optional) */}
        <div className="rounded-lg border border-dashed border-border bg-card p-5">
          <h2 className="text-sm font-semibold text-foreground mb-4">{t("deploy.advancedConfig")}</h2>
          <div className="space-y-4">
            <div>
              <Label className="text-xs text-muted-foreground">{t("deploy.imagePullSecret")}</Label>
              <Input
                value={form.image_pull_secret}
                onChange={(e) => set("image_pull_secret", e.target.value)}
                className="mt-1 bg-secondary border-border"
                placeholder="docker-registry-secret"
              />
              <p className="text-[10px] text-muted-foreground mt-1">{t("deploy.imagePullSecretDesc")}</p>
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">{t("deploy.pvcName")}</Label>
              <Input
                value={form.pvc_name}
                onChange={(e) => set("pvc_name", e.target.value)}
                className="mt-1 bg-secondary border-border"
                placeholder="model-weights-pvc"
              />
              <p className="text-[10px] text-muted-foreground mt-1">{t("deploy.pvcNameDesc")}</p>
            </div>
          </div>
        </div>

        {/* Resource summary */}
        <div className="rounded-lg border border-dashed border-primary/30 bg-primary/5 p-5 font-mono text-xs">
          <p className="text-primary font-semibold mb-2">{t("deploy.resourceSummary")}</p>
          <div className="space-y-1 text-foreground">
            <p>{t("deploy.modelName")}　{form.model_name || "—"}</p>
            <p>{t("deploy.image")}　{form.image || "—"}</p>
            <p>{t("deploy.gpuCount")}　{form.gpu_count}x {form.gpu_resource_key.split("/").pop()}</p>
            <p>CPU　{form.cpu_request} cores</p>
            <p>{t("deploy.memoryRequest")}　{form.memory_request}</p>
            <p>{t("deploy.replicas")}　{form.replicas}</p>
            <p>{t("deploy.portLabel")}　{form.port}</p>
            {form.pvc_name && <p>PVC　{form.pvc_name}</p>}
          </div>
        </div>

        <Button onClick={handleDeploy} disabled={!canDeploy}>
          {isDeploying && <Loader2 className="h-4 w-4 mr-1 animate-spin" />}
          <Rocket className="h-4 w-4 mr-1" />
          {uiStatus === "ready" ? t("deploy.redeploy") : t("deploy.confirmDeploy")}
        </Button>
      </div>
    </div>
  );
}
