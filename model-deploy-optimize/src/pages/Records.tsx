import { useState } from "react";
import { Database, Trash2, Edit2, Download } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { testRecords, type TestRecord } from "@/lib/mock-data";
import { useApp } from "@/contexts/AppContext";

function formatBytes(bytes: number) {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

function formatDate(iso: string, locale: string) {
  return new Date(iso).toLocaleString(locale === "zh" ? "zh-CN" : "en-US", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
}

export default function RecordsPage() {
  const { t, locale } = useApp();
  const [records] = useState<TestRecord[]>(testRecords);

  return (
    <div>
      <div className="mb-6">
        <div className="flex items-center gap-2 mb-1">
          <Database className="h-5 w-5 text-primary" />
          <h1 className="text-xl font-bold text-foreground">{t("records.title")}</h1>
        </div>
        <p className="text-sm text-muted-foreground">{t("records.desc")}</p>
      </div>

      <div className="rounded-lg border border-border bg-card overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-border bg-secondary/50">
              <th className="text-left p-3 text-xs font-medium text-muted-foreground">{t("records.name")}</th>
              <th className="text-left p-3 text-xs font-medium text-muted-foreground">{t("records.type")}</th>
              <th className="text-left p-3 text-xs font-medium text-muted-foreground">{t("records.status")}</th>
              <th className="text-right p-3 text-xs font-medium text-muted-foreground">{t("records.requests")}</th>
              <th className="text-right p-3 text-xs font-medium text-muted-foreground">Avg TTFT</th>
              <th className="text-right p-3 text-xs font-medium text-muted-foreground">Avg TPS</th>
              <th className="text-left p-3 text-xs font-medium text-muted-foreground">{t("records.time")}</th>
              <th className="text-right p-3 text-xs font-medium text-muted-foreground">{t("records.size")}</th>
              <th className="text-right p-3 text-xs font-medium text-muted-foreground">{t("records.actions")}</th>
            </tr>
          </thead>
          <tbody>
            {records.map((r) => (
              <tr key={r.id} className="border-b border-border hover:bg-secondary/30 transition-colors">
                <td className="p-3">
                  <p className="font-medium text-foreground text-xs">{r.name}</p>
                  <p className="text-[10px] text-muted-foreground">{r.target_address}</p>
                </td>
                <td className="p-3">
                  <Badge variant="outline" className="text-[10px]">
                    {r.type === "capture" ? t("records.capture") : t("records.benchmarkType")}
                  </Badge>
                </td>
                <td className="p-3">
                  <div className="flex items-center gap-1.5">
                    <div className={`h-1.5 w-1.5 rounded-full ${
                      r.status === "running" ? "bg-primary animate-pulse-glow" :
                      r.status === "completed" ? "bg-success" : "bg-muted-foreground"
                    }`} />
                    <span className="text-xs text-muted-foreground">
                      {r.status === "running" ? t("records.running") : r.status === "completed" ? t("records.completed") : t("records.stopped")}
                    </span>
                  </div>
                </td>
                <td className="p-3 text-right font-mono text-xs text-foreground">{r.total_requests}</td>
                <td className="p-3 text-right font-mono text-xs text-foreground">{r.avg_ttft.toFixed(1)} ms</td>
                <td className="p-3 text-right font-mono text-xs text-foreground">{r.avg_tps.toFixed(1)}</td>
                <td className="p-3 text-xs text-muted-foreground">{formatDate(r.created_at, locale)}</td>
                <td className="p-3 text-right text-xs text-muted-foreground">{formatBytes(r.storage_size)}</td>
                <td className="p-3 text-right">
                  <div className="flex justify-end gap-1">
                    <Button variant="ghost" size="icon" className="h-7 w-7"><Edit2 className="h-3 w-3" /></Button>
                    <Button variant="ghost" size="icon" className="h-7 w-7"><Download className="h-3 w-3" /></Button>
                    <Button variant="ghost" size="icon" className="h-7 w-7 text-destructive hover:text-destructive" disabled={r.status === "running"}>
                      <Trash2 className="h-3 w-3" />
                    </Button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
