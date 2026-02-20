import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import StatCard from "@/components/StatCard";
import { Activity, Download, Play, Square } from "lucide-react";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer,
  ComposedChart, CartesianGrid, Legend, Line,
} from "recharts";
import { baselineData, computeStats } from "@/lib/mock-data";
import { useApp } from "@/contexts/AppContext";

export default function PerformanceAnalysisPage() {
  const { t } = useApp();
  const [captureMode, setCaptureMode] = useState<"count" | "time">("count");
  const [captureCount, setCaptureCount] = useState("500");
  const [captureDuration, setCaptureDuration] = useState("24");
  const [recordContent, setRecordContent] = useState(true);
  const [isCapturing, setIsCapturing] = useState(false);
  const [showResults, setShowResults] = useState(true);

  const stats = computeStats(baselineData);

  const tokenChartData = baselineData.map((d) => ({ seq: d.seq, input: d.prompt_tokens, output: d.completion_tokens }));
  const latencyChartData = baselineData.map((d) => ({ seq: d.seq, prefill: d.ttft, decode: d.tpot * d.completion_tokens }));
  const cacheChartData = baselineData.map((d) => ({ seq: d.seq, cached: d.cached_tokens, hitRate: d.prompt_tokens > 0 ? Math.round((d.cached_tokens / d.prompt_tokens) * 100) : 0 }));

  const tooltipStyle = {
    contentStyle: { background: "hsl(222 41% 10%)", border: "1px solid hsl(222 30% 18%)", borderRadius: "6px", fontSize: "12px" },
    labelStyle: { color: "hsl(210 40% 92%)" },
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
        <div className="grid grid-cols-2 gap-4 mb-4">
          <div>
            <Label className="text-xs text-muted-foreground">{t("analysis.captureMode")}</Label>
            <div className="flex gap-2 mt-1">
              <Button size="sm" variant={captureMode === "count" ? "default" : "outline"} onClick={() => setCaptureMode("count")}>{t("analysis.byCount")}</Button>
              <Button size="sm" variant={captureMode === "time" ? "default" : "outline"} onClick={() => setCaptureMode("time")}>{t("analysis.byTime")}</Button>
            </div>
          </div>
          <div>
            {captureMode === "count" ? (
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
        <div className="flex gap-2">
          <Button onClick={() => { setIsCapturing(!isCapturing); setShowResults(true); }}>
            {isCapturing ? <><Square className="h-4 w-4 mr-1" />{t("analysis.stopCapture")}</> : <><Play className="h-4 w-4 mr-1" />{t("analysis.startCapture")}</>}
          </Button>
          {showResults && <Button variant="outline"><Download className="h-4 w-4 mr-1" />{t("analysis.exportData")}</Button>}
        </div>
      </div>

      {showResults && (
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
