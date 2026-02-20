import { useState } from "react";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import ComparisonCard from "@/components/ComparisonCard";
import { GitCompareArrows, Download } from "lucide-react";
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend } from "recharts";
import { baselineData, optimizedData, testRecords, computeStats } from "@/lib/mock-data";
import { useApp } from "@/contexts/AppContext";

export default function ComparisonPage() {
  const { t } = useApp();
  const [baselineId, setBaselineId] = useState("rec-001");
  const [optimizedId, setOptimizedId] = useState("rec-002");

  const completedRecords = testRecords.filter((r) => r.status === "completed");
  const baseStats = computeStats(baselineData);
  const optStats = computeStats(optimizedData);

  const ttftCompareData = baselineData.map((d, i) => ({ seq: d.seq, baseline: d.ttft, optimized: optimizedData[i]?.ttft || 0 }));
  const tpsCompareData = baselineData.map((d, i) => ({ seq: d.seq, baseline: d.tps, optimized: optimizedData[i]?.tps || 0 }));

  const tooltipStyle = {
    contentStyle: { background: "hsl(222 41% 10%)", border: "1px solid hsl(222 30% 18%)", borderRadius: "6px", fontSize: "12px" },
    labelStyle: { color: "hsl(210 40% 92%)" },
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
            <SelectTrigger className="mt-1 bg-secondary border-border"><SelectValue /></SelectTrigger>
            <SelectContent>{completedRecords.map((r) => <SelectItem key={r.id} value={r.id}>{r.name}</SelectItem>)}</SelectContent>
          </Select>
        </div>
        <div>
          <Label className="text-xs text-muted-foreground">{t("compare.optimized")}</Label>
          <Select value={optimizedId} onValueChange={setOptimizedId}>
            <SelectTrigger className="mt-1 bg-secondary border-border"><SelectValue /></SelectTrigger>
            <SelectContent>{completedRecords.map((r) => <SelectItem key={r.id} value={r.id}>{r.name}</SelectItem>)}</SelectContent>
          </Select>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <ComparisonCard title={t("compare.ttftOpt")} baselineValue={baseStats.avgTtft} optimizedValue={optStats.avgTtft} unit="ms" lowerIsBetter />
        <ComparisonCard title={t("compare.tpsOpt")} baselineValue={baseStats.avgTps} optimizedValue={optStats.avgTps} unit="tokens/s" lowerIsBetter={false} />
        <ComparisonCard title={t("compare.e2eOpt")} baselineValue={baseStats.avgE2e} optimizedValue={optStats.avgE2e} unit="ms" lowerIsBetter />
        <ComparisonCard title={t("compare.tpotOpt")} baselineValue={1000 / baseStats.avgTps} optimizedValue={1000 / optStats.avgTps} unit="ms" lowerIsBetter />
      </div>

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

      <Button variant="outline"><Download className="h-4 w-4 mr-1" />{t("compare.exportPdf")}</Button>
    </div>
  );
}
