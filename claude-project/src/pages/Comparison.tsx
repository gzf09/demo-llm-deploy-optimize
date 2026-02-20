import { useState, useEffect, useCallback } from "react";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import ComparisonCard from "@/components/ComparisonCard";
import { GitCompareArrows, Download, AlertTriangle, FileX } from "lucide-react";
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend } from "recharts";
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

interface CompareResult {
  baseline_id: string;
  optimized_id: string;
  baseline_name: string;
  optimized_name: string;
  ttft_improvement: number;
  tps_improvement: number;
  e2e_improvement: number;
  tpot_improvement: number;
  baseline_avg_ttft: number;
  optimized_avg_ttft: number;
  baseline_avg_tps: number;
  optimized_avg_tps: number;
  baseline_avg_e2e: number;
  optimized_avg_e2e: number;
  request_count_mismatch: boolean;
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

async function apiListCompletedRecords(): Promise<RecordItem[]> {
  const res = await fetch(`${API}/records?status=completed&page_size=100`);
  if (!res.ok) throw new Error("Failed to load records");
  const data = await res.json();
  return data.items;
}

async function apiCompare(baselineId: string, optimizedId: string): Promise<CompareResult> {
  const res = await fetch(`${API}/compare`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ baseline_record_id: baselineId, optimized_record_id: optimizedId }),
  });
  if (!res.ok) throw new Error("Comparison failed");
  return res.json();
}

async function apiGetSamples(recordId: string): Promise<SampleItem[]> {
  const res = await fetch(`${API}/records/${recordId}/samples`);
  if (!res.ok) throw new Error("Failed to load samples");
  return res.json();
}

async function apiExportPdf(baselineId: string, optimizedId: string): Promise<void> {
  const res = await fetch(`${API}/compare/export-pdf`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ baseline_record_id: baselineId, optimized_record_id: optimizedId }),
  });
  if (!res.ok) throw new Error("Export failed");
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `compare_${baselineId}_vs_${optimizedId}.pdf`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function ComparisonPage() {
  const { t } = useApp();
  const [records, setRecords] = useState<RecordItem[]>([]);
  const [baselineId, setBaselineId] = useState("");
  const [optimizedId, setOptimizedId] = useState("");
  const [compareResult, setCompareResult] = useState<CompareResult | null>(null);
  const [baselineSamples, setBaselineSamples] = useState<SampleItem[]>([]);
  const [optimizedSamples, setOptimizedSamples] = useState<SampleItem[]>([]);
  const [isExporting, setIsExporting] = useState(false);

  // Load completed records on mount
  useEffect(() => {
    apiListCompletedRecords()
      .then((items) => {
        setRecords(items);
        if (items.length >= 2) {
          setBaselineId(items[0].id);
          setOptimizedId(items[1].id);
        }
      })
      .catch(() => toast.error(t("compare.loadFailed")));
  }, [t]);

  // Run comparison when both IDs are set
  const runCompare = useCallback(async () => {
    if (!baselineId || !optimizedId || baselineId === optimizedId) {
      setCompareResult(null);
      setBaselineSamples([]);
      setOptimizedSamples([]);
      return;
    }
    try {
      const [result, bSamples, oSamples] = await Promise.all([
        apiCompare(baselineId, optimizedId),
        apiGetSamples(baselineId),
        apiGetSamples(optimizedId),
      ]);
      setCompareResult(result);
      setBaselineSamples(bSamples);
      setOptimizedSamples(oSamples);
    } catch {
      toast.error(t("compare.compareFailed"));
    }
  }, [baselineId, optimizedId, t]);

  useEffect(() => {
    runCompare();
  }, [runCompare]);

  // Build chart data from samples
  const minLen = Math.min(baselineSamples.length, optimizedSamples.length);
  const ttftCompareData = Array.from({ length: minLen }, (_, i) => ({
    seq: i + 1,
    baseline: baselineSamples[i]?.ttft || 0,
    optimized: optimizedSamples[i]?.ttft || 0,
  }));
  const tpsCompareData = Array.from({ length: minLen }, (_, i) => ({
    seq: i + 1,
    baseline: baselineSamples[i]?.tps || 0,
    optimized: optimizedSamples[i]?.tps || 0,
  }));

  const tooltipStyle = {
    contentStyle: { background: "hsl(222 41% 10%)", border: "1px solid hsl(222 30% 18%)", borderRadius: "6px", fontSize: "12px" },
    labelStyle: { color: "hsl(210 40% 92%)" },
  };

  const handleExportPdf = async () => {
    if (!baselineId || !optimizedId) return;
    setIsExporting(true);
    toast(t("compare.generating"));
    try {
      await apiExportPdf(baselineId, optimizedId);
      toast.success(t("compare.generated"));
    } catch {
      toast.error(t("compare.exportFailed"));
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <div>
      <div className="mb-6">
        <div className="flex items-center gap-2 mb-1">
          <GitCompareArrows className="h-5 w-5 text-primary" />
          <h1 className="text-xl font-bold text-foreground">{t("compare.title")}</h1>
        </div>
        <p className="text-sm text-muted-foreground">{t("compare.desc")}</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6 max-w-2xl">
        <div>
          <Label className="text-xs text-muted-foreground">{t("compare.baseline")}</Label>
          <Select value={baselineId} onValueChange={setBaselineId}>
            <SelectTrigger className="mt-1 bg-secondary border-border"><SelectValue placeholder={t("compare.selectHint")} /></SelectTrigger>
            <SelectContent>{records.map((r) => <SelectItem key={r.id} value={r.id}>{r.name}</SelectItem>)}</SelectContent>
          </Select>
        </div>
        <div>
          <Label className="text-xs text-muted-foreground">{t("compare.optimized")}</Label>
          <Select value={optimizedId} onValueChange={setOptimizedId}>
            <SelectTrigger className="mt-1 bg-secondary border-border"><SelectValue placeholder={t("compare.selectHint")} /></SelectTrigger>
            <SelectContent>{records.map((r) => <SelectItem key={r.id} value={r.id}>{r.name}</SelectItem>)}</SelectContent>
          </Select>
        </div>
      </div>

      {/* No records hint */}
      {records.length < 2 && (
        <div className="flex flex-col items-center justify-center py-16 text-muted-foreground">
          <FileX className="h-10 w-10 mb-3" />
          <p className="text-sm font-medium">{t("compare.noRecords")}</p>
        </div>
      )}

      {/* Data alignment warning */}
      {compareResult?.request_count_mismatch && (
        <div className="mb-6 max-w-2xl rounded-lg border border-yellow-500/30 bg-yellow-500/5 px-4 py-3 flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 text-yellow-500 shrink-0" />
          <span className="text-xs text-yellow-600 dark:text-yellow-400">{t("compare.dataAlignWarning")}</span>
        </div>
      )}

      {compareResult && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
            <ComparisonCard title={t("compare.ttftOpt")} baselineValue={compareResult.baseline_avg_ttft} optimizedValue={compareResult.optimized_avg_ttft} unit="ms" lowerIsBetter />
            <ComparisonCard title={t("compare.tpsOpt")} baselineValue={compareResult.baseline_avg_tps} optimizedValue={compareResult.optimized_avg_tps} unit="tokens/s" lowerIsBetter={false} />
            <ComparisonCard title={t("compare.e2eOpt")} baselineValue={compareResult.baseline_avg_e2e} optimizedValue={compareResult.optimized_avg_e2e} unit="ms" lowerIsBetter />
            <ComparisonCard
              title={t("compare.tpotOpt")}
              baselineValue={compareResult.baseline_avg_tps > 0 ? 1000 / compareResult.baseline_avg_tps : 0}
              optimizedValue={compareResult.optimized_avg_tps > 0 ? 1000 / compareResult.optimized_avg_tps : 0}
              unit="ms"
              lowerIsBetter
            />
          </div>

          {minLen > 0 && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
              <div className="rounded-lg border border-border bg-card p-4">
                <h3 className="text-sm font-semibold text-foreground mb-3">{t("compare.ttftChart")}</h3>
                <ResponsiveContainer width="100%" height={280}>
                  <LineChart data={ttftCompareData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="hsl(222 30% 18%)" />
                    <XAxis dataKey="seq" tick={{ fontSize: 10, fill: "hsl(215 20% 55%)" }} />
                    <YAxis tick={{ fontSize: 10, fill: "hsl(215 20% 55%)" }} unit=" ms" />
                    <Tooltip {...tooltipStyle} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Line type="monotone" dataKey="baseline" name={t("compare.baselineLegend")} stroke="hsl(0 72% 55%)" strokeWidth={2} dot={false} />
                    <Line type="monotone" dataKey="optimized" name={t("compare.optimizedLegend")} stroke="hsl(152 60% 45%)" strokeWidth={2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
              <div className="rounded-lg border border-border bg-card p-4">
                <h3 className="text-sm font-semibold text-foreground mb-3">{t("compare.tpsChart")}</h3>
                <ResponsiveContainer width="100%" height={280}>
                  <LineChart data={tpsCompareData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="hsl(222 30% 18%)" />
                    <XAxis dataKey="seq" tick={{ fontSize: 10, fill: "hsl(215 20% 55%)" }} />
                    <YAxis tick={{ fontSize: 10, fill: "hsl(215 20% 55%)" }} unit=" t/s" />
                    <Tooltip {...tooltipStyle} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Line type="monotone" dataKey="baseline" name={t("compare.baselineLegend")} stroke="hsl(0 72% 55%)" strokeWidth={2} dot={false} />
                    <Line type="monotone" dataKey="optimized" name={t("compare.optimizedLegend")} stroke="hsl(152 60% 45%)" strokeWidth={2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          <Button variant="outline" onClick={handleExportPdf} disabled={isExporting}>
            <Download className="h-4 w-4 mr-1" />{t("compare.exportPdf")}
          </Button>
        </>
      )}
    </div>
  );
}
