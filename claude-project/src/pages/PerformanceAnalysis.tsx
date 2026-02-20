import { useState, useEffect, useRef, useCallback } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import StatCard from "@/components/StatCard";
import { Activity, Download, Play, Square, FileX } from "lucide-react";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer,
  ComposedChart, CartesianGrid, Legend, Line,
} from "recharts";
import { useApp } from "@/contexts/AppContext";
import { toast } from "sonner";

// ---------------------------------------------------------------------------
// Types matching backend schemas
// ---------------------------------------------------------------------------

interface CaptureStatus {
  is_capturing: boolean;
  record_id: string | null;
  captured_count: number;
  target_count: number;
  avg_ttft: number;
  avg_tps: number;
  avg_e2e: number;
  cache_hit_rate: number;
}

interface SampleItem {
  seq: number;
  prompt_tokens: number;
  cached_tokens: number;
  completion_tokens: number;
  ttft: number;
  tpot: number;
  tps: number;
  e2e_latency: number;
}

// ---------------------------------------------------------------------------
// API helpers
// ---------------------------------------------------------------------------

const API = "/api";

async function apiCaptureStart(body: {
  target_address: string;
  api_key: string;
  model_name: string;
  mode: string;
  count: number;
  duration_hours: number;
  record_content: boolean;
  record_name: string;
}): Promise<CaptureStatus> {
  const res = await fetch(`${API}/capture/start`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error("Failed to start capture");
  return res.json();
}

async function apiCaptureStop(): Promise<CaptureStatus> {
  const res = await fetch(`${API}/capture/stop`, { method: "POST" });
  if (!res.ok) throw new Error("Failed to stop capture");
  return res.json();
}

async function apiCaptureStatus(): Promise<CaptureStatus> {
  const res = await fetch(`${API}/capture/status`);
  if (!res.ok) throw new Error("Failed to get status");
  return res.json();
}

async function apiGetSamples(recordId: string): Promise<SampleItem[]> {
  const res = await fetch(`${API}/records/${recordId}/samples`);
  if (!res.ok) throw new Error("Failed to load samples");
  return res.json();
}

async function apiExportRecord(recordId: string, format: string): Promise<void> {
  const res = await fetch(`${API}/records/${recordId}/export?format=${format}`);
  if (!res.ok) throw new Error("Failed to export");
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${recordId}.${format}`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

// ---------------------------------------------------------------------------
// Stats computation from samples
// ---------------------------------------------------------------------------

function computeStats(data: SampleItem[]) {
  if (data.length === 0) return null;
  const sortedTtft = [...data].sort((a, b) => a.ttft - b.ttft);
  const sortedE2e = [...data].sort((a, b) => a.e2e_latency - b.e2e_latency);
  const p = (arr: number[], pct: number) => arr[Math.floor(arr.length * pct / 100)] || 0;
  const ttftArr = sortedTtft.map(d => d.ttft);
  const e2eArr = sortedE2e.map(d => d.e2e_latency);
  const tpsArr = data.map(d => d.tps);
  const cacheHits = data.filter(d => d.cached_tokens > 0).length;

  return {
    avgTtft: Math.round(data.reduce((s, d) => s + d.ttft, 0) / data.length * 10) / 10,
    p50Ttft: Math.round(p(ttftArr, 50) * 10) / 10,
    p95Ttft: Math.round(p(ttftArr, 95) * 10) / 10,
    p99Ttft: Math.round(p(ttftArr, 99) * 10) / 10,
    avgTps: Math.round(data.reduce((s, d) => s + d.tps, 0) / data.length * 10) / 10,
    minTps: Math.round(Math.min(...tpsArr) * 10) / 10,
    maxTps: Math.round(Math.max(...tpsArr) * 10) / 10,
    avgE2e: Math.round(data.reduce((s, d) => s + d.e2e_latency, 0) / data.length * 10) / 10,
    p50E2e: Math.round(p(e2eArr, 50) * 10) / 10,
    p95E2e: Math.round(p(e2eArr, 95) * 10) / 10,
    p99E2e: Math.round(p(e2eArr, 99) * 10) / 10,
    cacheHitRate: Math.round(cacheHits / data.length * 1000) / 10,
    cacheHits,
    totalRequests: data.length,
  };
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function PerformanceAnalysisPage() {
  const { t } = useApp();
  const [captureMode, setCaptureMode] = useState<"by_count" | "by_time">("by_count");
  const [captureCount, setCaptureCount] = useState("500");
  const [captureDuration, setCaptureDuration] = useState("24");
  const [recordContent, setRecordContent] = useState(true);
  const [targetAddress, setTargetAddress] = useState("https://dashscope.aliyuncs.com/compatible-mode/v1");
  const [apiKey, setApiKey] = useState("");
  const [modelName, setModelName] = useState("");
  const [isCapturing, setIsCapturing] = useState(false);
  const [capturedCount, setCapturedCount] = useState(0);
  const [targetCount, setTargetCount] = useState(0);
  const [recordId, setRecordId] = useState<string | null>(null);
  const [exportFormat, setExportFormat] = useState("json");

  // Sample data for charts (loaded after capture completes or on mount if record exists)
  const [samples, setSamples] = useState<SampleItem[]>([]);

  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const stats = computeStats(samples);

  const tokenChartData = samples.map((d) => ({ seq: d.seq, input: d.prompt_tokens, output: d.completion_tokens }));
  const latencyChartData = samples.map((d) => ({ seq: d.seq, prefill: d.ttft, decode: d.tpot * d.completion_tokens }));
  const cacheChartData = samples.map((d) => ({ seq: d.seq, cached: d.cached_tokens, hitRate: d.prompt_tokens > 0 ? Math.round((d.cached_tokens / d.prompt_tokens) * 100) : 0 }));

  const tooltipStyle = {
    contentStyle: { background: "hsl(222 41% 10%)", border: "1px solid hsl(222 30% 18%)", borderRadius: "6px", fontSize: "12px" },
    labelStyle: { color: "hsl(210 40% 92%)" },
  };

  const stopPolling = useCallback(() => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }, []);

  const loadSamples = useCallback(async (rid: string) => {
    try {
      const data = await apiGetSamples(rid);
      setSamples(data);
    } catch {
      // ignore
    }
  }, []);

  const startPolling = useCallback(() => {
    stopPolling();
    pollRef.current = setInterval(async () => {
      try {
        const st = await apiCaptureStatus();
        setCapturedCount(st.captured_count);
        setTargetCount(st.target_count);
        if (st.record_id) setRecordId(st.record_id);
        if (!st.is_capturing) {
          setIsCapturing(false);
          stopPolling();
          // Load samples after capture completes
          if (st.record_id) loadSamples(st.record_id);
        }
      } catch {
        // ignore transient errors
      }
    }, 1000);
  }, [stopPolling, loadSamples]);

  // Check capture status on mount
  useEffect(() => {
    apiCaptureStatus().then((st) => {
      if (st.is_capturing) {
        setIsCapturing(true);
        setCapturedCount(st.captured_count);
        setTargetCount(st.target_count);
        if (st.record_id) setRecordId(st.record_id);
        startPolling();
      } else if (st.record_id) {
        setRecordId(st.record_id);
        setCapturedCount(st.captured_count);
        setTargetCount(st.target_count);
        loadSamples(st.record_id);
      }
    }).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => () => stopPolling(), [stopPolling]);

  const handleStartCapture = async () => {
    try {
      const st = await apiCaptureStart({
        target_address: targetAddress,
        api_key: apiKey,
        model_name: modelName,
        mode: captureMode,
        count: parseInt(captureCount, 10) || 500,
        duration_hours: parseFloat(captureDuration) || 24,
        record_content: recordContent,
        record_name: "",
      });
      setIsCapturing(st.is_capturing);
      setCapturedCount(st.captured_count);
      setTargetCount(st.target_count);
      if (st.record_id) setRecordId(st.record_id);
      setSamples([]);
      startPolling();
    } catch {
      toast.error(t("analysis.startFailed"));
    }
  };

  const handleStopCapture = async () => {
    try {
      const st = await apiCaptureStop();
      setIsCapturing(st.is_capturing);
      stopPolling();
      if (st.record_id) loadSamples(st.record_id);
    } catch {
      toast.error(t("analysis.stopFailed"));
    }
  };

  const handleExport = async () => {
    if (!recordId) return;
    toast(t("analysis.exporting"));
    try {
      await apiExportRecord(recordId, exportFormat);
      toast.success(`${t("analysis.exportSuccess")} (${exportFormat.toUpperCase()})`);
    } catch {
      toast.error(t("analysis.loadFailed"));
    }
  };

  return (
    <div>
      <div className="mb-6">
        <div className="flex items-center gap-2 mb-1">
          <Activity className="h-5 w-5 text-primary" />
          <h1 className="text-xl font-bold text-foreground">{t("analysis.title")}</h1>
        </div>
        <p className="text-sm text-muted-foreground">{t("analysis.desc")}</p>
      </div>

      <div className="rounded-lg border border-border bg-card p-5 mb-6 max-w-2xl">
        <h2 className="text-sm font-semibold text-foreground mb-4">{t("analysis.captureConfig")}</h2>

        {/* Target service connection */}
        <div className="space-y-3 mb-4">
          <div>
            <Label className="text-xs text-muted-foreground">{t("common.targetAddress")}</Label>
            <Input value={targetAddress} onChange={(e) => setTargetAddress(e.target.value)} className="mt-1 bg-secondary border-border" placeholder="https://dashscope.aliyuncs.com/compatible-mode/v1" />
            <p className="text-[10px] text-muted-foreground mt-1">{t("common.targetAddressDesc")}</p>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <Label className="text-xs text-muted-foreground">{t("common.apiKey")}</Label>
              <Input type="password" value={apiKey} onChange={(e) => setApiKey(e.target.value)} className="mt-1 bg-secondary border-border" placeholder="sk-..." />
              <p className="text-[10px] text-muted-foreground mt-1">{t("common.apiKeyDesc")}</p>
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">{t("common.modelName")}</Label>
              <Input value={modelName} onChange={(e) => setModelName(e.target.value)} className="mt-1 bg-secondary border-border" placeholder="qwen-plus-2025-12-01" />
            </div>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-4 mb-4">
          <div>
            <Label className="text-xs text-muted-foreground">{t("analysis.captureMode")}</Label>
            <div className="flex gap-2 mt-1">
              <Button size="sm" variant={captureMode === "by_count" ? "default" : "outline"} onClick={() => setCaptureMode("by_count")}>{t("analysis.byCount")}</Button>
              <Button size="sm" variant={captureMode === "by_time" ? "default" : "outline"} onClick={() => setCaptureMode("by_time")}>{t("analysis.byTime")}</Button>
            </div>
          </div>
          <div>
            {captureMode === "by_count" ? (
              <>
                <Label className="text-xs text-muted-foreground">{t("analysis.captureCount")}</Label>
                <Input value={captureCount} onChange={(e) => setCaptureCount(e.target.value)} className="mt-1 bg-secondary border-border w-32" />
              </>
            ) : (
              <>
                <Label className="text-xs text-muted-foreground">{t("analysis.captureDuration")}</Label>
                <Input value={captureDuration} onChange={(e) => setCaptureDuration(e.target.value)} className="mt-1 bg-secondary border-border w-32" />
              </>
            )}
          </div>
        </div>
        <div className="flex items-center justify-between mb-4">
          <div>
            <p className="text-sm text-foreground">{t("analysis.recordContent")}</p>
            <p className="text-xs text-muted-foreground">{t("analysis.recordContentDesc")}</p>
          </div>
          <Switch checked={recordContent} onCheckedChange={setRecordContent} />
        </div>

        {/* Capture progress counter */}
        {isCapturing && (
          <div className="mb-4 rounded-md border border-primary/30 bg-primary/5 px-4 py-2 flex items-center gap-2">
            <div className="h-2 w-2 rounded-full bg-primary animate-pulse-glow" />
            <span className="text-sm font-mono text-primary">
              {t("analysis.captureProgress")} {capturedCount} / {targetCount} {t("analysis.captureProgressUnit")}
            </span>
          </div>
        )}

        <div className="flex gap-2 flex-wrap">
          <Button onClick={isCapturing ? handleStopCapture : handleStartCapture}>
            {isCapturing ? <><Square className="h-4 w-4 mr-1" />{t("analysis.stopCapture")}</> : <><Play className="h-4 w-4 mr-1" />{t("analysis.startCapture")}</>}
          </Button>
          {recordId && samples.length > 0 && (
            <div className="flex gap-2 items-center">
              <Select value={exportFormat} onValueChange={setExportFormat}>
                <SelectTrigger className="w-24 bg-secondary border-border h-9">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="json">JSON</SelectItem>
                  <SelectItem value="csv">CSV</SelectItem>
                </SelectContent>
              </Select>
              <Button variant="outline" onClick={handleExport}>
                <Download className="h-4 w-4 mr-1" />{t("analysis.exportData")}
              </Button>
            </div>
          )}
        </div>
      </div>

      {samples.length === 0 && !isCapturing ? (
        <div className="flex flex-col items-center justify-center py-16 text-muted-foreground">
          <FileX className="h-10 w-10 mb-3" />
          <p className="text-sm font-medium">{t("analysis.noData")}</p>
          <p className="text-xs mt-1">{t("analysis.noDataDesc")}</p>
        </div>
      ) : stats && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-6">
            <StatCard title={t("analysis.avgTtft")} value={stats.avgTtft} unit="ms" subtitle={`P50: ${stats.p50Ttft} / P95: ${stats.p95Ttft} / P99: ${stats.p99Ttft}`} />
            <StatCard title={t("analysis.avgTps")} value={stats.avgTps} unit="tokens/s" subtitle={`Min: ${stats.minTps} / Max: ${stats.maxTps}`} />
            <StatCard title={t("analysis.avgE2e")} value={stats.avgE2e} unit="ms" subtitle={`P50: ${stats.p50E2e} / P95: ${stats.p95E2e}`} />
            <StatCard title={t("analysis.cacheHitRate")} value={stats.cacheHitRate} unit="%" subtitle={`${stats.cacheHits} / ${stats.totalRequests} ${t("analysis.requests")}`} />
            <StatCard title={t("analysis.totalRequests")} value={stats.totalRequests} subtitle={t("analysis.duringCapture")} />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="rounded-lg border border-border bg-card p-4">
              <h3 className="text-sm font-semibold text-foreground mb-3">{t("analysis.tokenDist")}</h3>
              <ResponsiveContainer width="100%" height={250}>
                <BarChart data={tokenChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(222 30% 18%)" />
                  <XAxis dataKey="seq" tick={{ fontSize: 10, fill: "hsl(215 20% 55%)" }} />
                  <YAxis tick={{ fontSize: 10, fill: "hsl(215 20% 55%)" }} />
                  <Tooltip {...tooltipStyle} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar dataKey="input" name={t("analysis.inputTokens")} fill="hsl(174 72% 50%)" radius={[2, 2, 0, 0]} />
                  <Bar dataKey="output" name={t("analysis.outputTokens")} fill="hsl(210 80% 55%)" radius={[2, 2, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="rounded-lg border border-border bg-card p-4">
              <h3 className="text-sm font-semibold text-foreground mb-3">{t("analysis.latencyDist")}</h3>
              <ResponsiveContainer width="100%" height={250}>
                <BarChart data={latencyChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(222 30% 18%)" />
                  <XAxis dataKey="seq" tick={{ fontSize: 10, fill: "hsl(215 20% 55%)" }} />
                  <YAxis tick={{ fontSize: 10, fill: "hsl(215 20% 55%)" }} />
                  <Tooltip {...tooltipStyle} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar dataKey="prefill" name="Prefill (TTFT)" stackId="a" fill="hsl(38 92% 55%)" />
                  <Bar dataKey="decode" name="Decode" stackId="a" fill="hsl(270 60% 60%)" radius={[2, 2, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="rounded-lg border border-border bg-card p-4 lg:col-span-2">
              <h3 className="text-sm font-semibold text-foreground mb-3">{t("analysis.cacheDist")}</h3>
              <ResponsiveContainer width="100%" height={250}>
                <ComposedChart data={cacheChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(222 30% 18%)" />
                  <XAxis dataKey="seq" tick={{ fontSize: 10, fill: "hsl(215 20% 55%)" }} />
                  <YAxis yAxisId="left" tick={{ fontSize: 10, fill: "hsl(215 20% 55%)" }} />
                  <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 10, fill: "hsl(215 20% 55%)" }} unit="%" />
                  <Tooltip {...tooltipStyle} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar yAxisId="left" dataKey="cached" name="Cached Tokens" fill="hsl(152 60% 45%)" radius={[2, 2, 0, 0]} />
                  <Line yAxisId="right" type="monotone" dataKey="hitRate" name={t("analysis.hitRate")} stroke="hsl(0 72% 55%)" strokeWidth={2} dot={false} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
