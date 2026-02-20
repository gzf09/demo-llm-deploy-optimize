import { useState, useEffect, useRef, useCallback } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Progress } from "@/components/ui/progress";
import { TestTube2, Play, Square, Upload } from "lucide-react";
import { useApp } from "@/contexts/AppContext";
import { toast } from "sonner";

// ---------------------------------------------------------------------------
// Types matching backend schemas
// ---------------------------------------------------------------------------

interface RecordItem {
  id: string;
  name: string;
  type: string;
  status: string;
  total_requests: number;
}

interface BenchmarkStatus {
  is_running: boolean;
  record_id: string | null;
  completed_requests: number;
  total_requests: number;
  current_ttft: number;
  current_tps: number;
}

// ---------------------------------------------------------------------------
// API helpers
// ---------------------------------------------------------------------------

const API = "/api";

async function apiListCaptureRecords(): Promise<RecordItem[]> {
  const res = await fetch(`${API}/records?type=capture&status=completed&page_size=100`);
  if (!res.ok) throw new Error("Failed to load records");
  const data = await res.json();
  return data.items;
}

async function apiBenchmarkStart(body: {
  target_address: string;
  api_key: string;
  model_name: string;
  dataset_source: string;
  dataset_record_id?: string;
  mode: string;
  rpm: number;
  record_name: string;
}): Promise<BenchmarkStatus> {
  const res = await fetch(`${API}/benchmark/start`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to start benchmark");
  }
  return res.json();
}

async function apiBenchmarkStop(): Promise<BenchmarkStatus> {
  const res = await fetch(`${API}/benchmark/stop`, { method: "POST" });
  if (!res.ok) throw new Error("Failed to stop benchmark");
  return res.json();
}

async function apiBenchmarkStatus(): Promise<BenchmarkStatus> {
  const res = await fetch(`${API}/benchmark/status`);
  if (!res.ok) throw new Error("Failed to get status");
  return res.json();
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function BenchmarkPage() {
  const { t } = useApp();
  const [datasetSource, setDatasetSource] = useState("captured");
  const [selectedRecord, setSelectedRecord] = useState("");
  const [targetAddress, setTargetAddress] = useState("https://dashscope.aliyuncs.com/compatible-mode/v1");
  const [apiKey, setApiKey] = useState("");
  const [modelName, setModelName] = useState("");
  const [benchmarkMode, setBenchmarkMode] = useState("rpm");
  const [rpm, setRpm] = useState("60");
  const [recordName, setRecordName] = useState("");
  const [uploadedFile, setUploadedFile] = useState<string | null>(null);

  // Records for dataset selector
  const [capturedRecords, setCapturedRecords] = useState<RecordItem[]>([]);

  // Live status from API
  const [isRunning, setIsRunning] = useState(false);
  const [completedReqs, setCompletedReqs] = useState(0);
  const [totalReqs, setTotalReqs] = useState(0);
  const [liveTtft, setLiveTtft] = useState(0);
  const [liveTps, setLiveTps] = useState(0);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Load capture records on mount
  useEffect(() => {
    apiListCaptureRecords()
      .then(setCapturedRecords)
      .catch(() => toast.error(t("bench.loadRecordsFailed")));
  }, [t]);

  // Check if a benchmark is already running on mount
  useEffect(() => {
    apiBenchmarkStatus().then((st) => {
      if (st.is_running) {
        setIsRunning(true);
        setCompletedReqs(st.completed_requests);
        setTotalReqs(st.total_requests);
        setLiveTtft(st.current_ttft);
        setLiveTps(st.current_tps);
        startPolling();
      }
    }).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const stopPolling = useCallback(() => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }, []);

  const startPolling = useCallback(() => {
    stopPolling();
    pollRef.current = setInterval(async () => {
      try {
        const st = await apiBenchmarkStatus();
        setCompletedReqs(st.completed_requests);
        setTotalReqs(st.total_requests);
        setLiveTtft(st.current_ttft);
        setLiveTps(st.current_tps);
        if (!st.is_running) {
          setIsRunning(false);
          stopPolling();
        }
      } catch {
        // ignore transient errors
      }
    }, 1000);
  }, [stopPolling]);

  useEffect(() => () => stopPolling(), [stopPolling]);

  const progress = totalReqs > 0 ? Math.round((completedReqs / totalReqs) * 100) : 0;

  const startBenchmark = async () => {
    if (!targetAddress.trim()) {
      toast.error(t("bench.targetAddr"));
      return;
    }
    try {
      const st = await apiBenchmarkStart({
        target_address: targetAddress,
        api_key: apiKey,
        model_name: modelName,
        dataset_source: datasetSource,
        dataset_record_id: datasetSource === "captured" && selectedRecord ? selectedRecord : undefined,
        mode: benchmarkMode,
        rpm: parseInt(rpm, 10) || 60,
        record_name: recordName,
      });
      setIsRunning(st.is_running);
      setCompletedReqs(st.completed_requests);
      setTotalReqs(st.total_requests);
      setLiveTtft(st.current_ttft);
      setLiveTps(st.current_tps);
      startPolling();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : t("bench.startFailed"));
    }
  };

  const stopBenchmark = async () => {
    try {
      const st = await apiBenchmarkStop();
      setIsRunning(st.is_running);
      stopPolling();
    } catch {
      toast.error(t("bench.stopFailed"));
    }
  };

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      setUploadedFile(file.name);
      toast.success(`${t("bench.uploadSuccess")}: ${file.name}`);
    }
  };

  const handleUploadClick = () => {
    fileInputRef.current?.click();
  };

  return (
    <div>
      <div className="mb-6">
        <div className="flex items-center gap-2 mb-1">
          <TestTube2 className="h-5 w-5 text-primary" />
          <h1 className="text-xl font-bold text-foreground">{t("bench.title")}</h1>
        </div>
        <p className="text-sm text-muted-foreground">{t("bench.desc")}</p>
      </div>

      <div className={`grid gap-6 max-w-2xl ${isRunning ? "opacity-60 pointer-events-none" : ""}`}>
        <div className="rounded-lg border border-border bg-card p-5">
          <h2 className="text-sm font-semibold text-foreground mb-4">{t("bench.dataset")}</h2>
          <div className="space-y-4">
            <div>
              <Label className="text-xs text-muted-foreground">{t("bench.datasetSource")}</Label>
              <div className="flex gap-2 mt-1">
                <Button size="sm" variant={datasetSource === "captured" ? "default" : "outline"} onClick={() => setDatasetSource("captured")}>{t("bench.capturedDataset")}</Button>
                <Button size="sm" variant={datasetSource === "upload" ? "default" : "outline"} onClick={() => setDatasetSource("upload")}><Upload className="h-3 w-3 mr-1" />{t("bench.uploadDataset")}</Button>
              </div>
            </div>
            {datasetSource === "captured" && (
              <div>
                <Label className="text-xs text-muted-foreground">{t("bench.selectRecord")}</Label>
                <Select value={selectedRecord} onValueChange={setSelectedRecord}>
                  <SelectTrigger className="mt-1 bg-secondary border-border"><SelectValue placeholder={t("bench.selectPlaceholder")} /></SelectTrigger>
                  <SelectContent>
                    {capturedRecords.map((r) => (
                      <SelectItem key={r.id} value={r.id}>{r.name} ({r.total_requests} req)</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            )}
            {datasetSource === "upload" && (
              <div className="border-2 border-dashed border-border rounded-lg p-6 text-center cursor-pointer hover:border-primary/50 transition-colors" onClick={handleUploadClick}>
                <input ref={fileInputRef} type="file" accept=".json,.csv" className="hidden" onChange={handleFileUpload} />
                <Upload className="h-8 w-8 mx-auto text-muted-foreground mb-2" />
                {uploadedFile ? (
                  <p className="text-sm text-primary font-medium">{uploadedFile}</p>
                ) : (
                  <>
                    <p className="text-sm text-muted-foreground">{t("bench.dragUpload")}</p>
                    <p className="text-xs text-muted-foreground mt-1">{t("bench.uploadFormat")}</p>
                  </>
                )}
              </div>
            )}
          </div>
        </div>

        <div className="rounded-lg border border-border bg-card p-5">
          <h2 className="text-sm font-semibold text-foreground mb-4">{t("bench.config")}</h2>
          <div className="space-y-4">
            <div>
              <Label className="text-xs text-muted-foreground">{t("bench.targetAddr")}</Label>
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
            <div>
              <Label className="text-xs text-muted-foreground">{t("bench.mode")}</Label>
              <div className="flex gap-2 mt-1">
                <Button size="sm" variant={benchmarkMode === "replay" ? "default" : "outline"} onClick={() => setBenchmarkMode("replay")}>{t("bench.replayMode")}</Button>
                <Button size="sm" variant={benchmarkMode === "rpm" ? "default" : "outline"} onClick={() => setBenchmarkMode("rpm")}>{t("bench.rpmMode")}</Button>
              </div>
            </div>
            {benchmarkMode === "rpm" && (
              <div>
                <Label className="text-xs text-muted-foreground">{t("bench.rpmLabel")}</Label>
                <Input value={rpm} onChange={(e) => setRpm(e.target.value)} className="mt-1 bg-secondary border-border w-32" />
                <p className="text-[10px] text-muted-foreground mt-1">{t("bench.rpmRange")}</p>
              </div>
            )}
            <div>
              <Label className="text-xs text-muted-foreground">{t("bench.recordName")}</Label>
              <Input value={recordName} onChange={(e) => setRecordName(e.target.value)} className="mt-1 bg-secondary border-border" placeholder={t("bench.autoGenerate")} />
            </div>
          </div>
        </div>
      </div>

      {isRunning && (
        <div className="rounded-lg border border-primary/30 bg-primary/5 p-5 max-w-2xl mt-6">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-foreground">{t("bench.running")}</span>
            <span className="text-sm text-primary font-mono">{progress}%</span>
          </div>
          <Progress value={progress} className="h-2 mb-3" />
          <div className="grid grid-cols-4 gap-4 text-center">
            <div>
              <p className="text-lg font-bold text-foreground">{completedReqs}</p>
              <p className="text-[10px] text-muted-foreground">{t("bench.completedReqs")}</p>
            </div>
            <div>
              <p className="text-lg font-bold text-muted-foreground">{totalReqs}</p>
              <p className="text-[10px] text-muted-foreground">{t("bench.totalReqs")}</p>
            </div>
            <div>
              <p className="text-lg font-bold text-primary">{liveTtft.toFixed(1)}</p>
              <p className="text-[10px] text-muted-foreground">{t("bench.currentTtft")}</p>
            </div>
            <div>
              <p className="text-lg font-bold text-primary">{liveTps.toFixed(1)}</p>
              <p className="text-[10px] text-muted-foreground">{t("bench.currentTps")}</p>
            </div>
          </div>
        </div>
      )}

      <div className="flex gap-3 max-w-2xl mt-6">
        {isRunning ? (
          <Button variant="destructive" onClick={stopBenchmark}><Square className="h-4 w-4 mr-1" />{t("bench.stopTest")}</Button>
        ) : (
          <Button onClick={startBenchmark}><Play className="h-4 w-4 mr-1" />{t("bench.startTest")}</Button>
        )}
      </div>
    </div>
  );
}
