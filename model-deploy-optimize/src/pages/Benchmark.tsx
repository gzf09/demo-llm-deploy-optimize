import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Progress } from "@/components/ui/progress";
import { TestTube2, Play, Square, Upload } from "lucide-react";
import { testRecords } from "@/lib/mock-data";
import { useApp } from "@/contexts/AppContext";

export default function BenchmarkPage() {
  const { t } = useApp();
  const [datasetSource, setDatasetSource] = useState("captured");
  const [selectedRecord, setSelectedRecord] = useState("");
  const [targetAddress, setTargetAddress] = useState("10.0.1.101:10001");
  const [benchmarkMode, setBenchmarkMode] = useState("rpm");
  const [rpm, setRpm] = useState("60");
  const [recordName, setRecordName] = useState("");
  const [isRunning, setIsRunning] = useState(false);
  const [progress, setProgress] = useState(0);

  const capturedRecords = testRecords.filter((r) => r.type === "capture" && r.status === "completed");

  const startBenchmark = () => {
    setIsRunning(true);
    setProgress(0);
    const interval = setInterval(() => {
      setProgress((p) => {
        if (p >= 100) { clearInterval(interval); setIsRunning(false); return 100; }
        return p + 2;
      });
    }, 200);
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

      <div className="grid gap-6 max-w-2xl">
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
              <div className="border-2 border-dashed border-border rounded-lg p-6 text-center">
                <Upload className="h-8 w-8 mx-auto text-muted-foreground mb-2" />
                <p className="text-sm text-muted-foreground">{t("bench.dragUpload")}</p>
                <p className="text-xs text-muted-foreground mt-1">{t("bench.uploadFormat")}</p>
              </div>
            )}
          </div>
        </div>

        <div className="rounded-lg border border-border bg-card p-5">
          <h2 className="text-sm font-semibold text-foreground mb-4">{t("bench.config")}</h2>
          <div className="space-y-4">
            <div>
              <Label className="text-xs text-muted-foreground">{t("bench.targetAddr")}</Label>
              <Input value={targetAddress} onChange={(e) => setTargetAddress(e.target.value)} className="mt-1 bg-secondary border-border" />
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
                <p className="text-[10px] text-muted-foreground mt-1">{t("config.range").replace("1024-65535", "1-10000")}</p>
              </div>
            )}
            <div>
              <Label className="text-xs text-muted-foreground">{t("bench.recordName")}</Label>
              <Input value={recordName} onChange={(e) => setRecordName(e.target.value)} className="mt-1 bg-secondary border-border" placeholder={t("bench.autoGenerate")} />
            </div>
          </div>
        </div>

        {isRunning && (
          <div className="rounded-lg border border-primary/30 bg-primary/5 p-5">
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-medium text-foreground">{t("bench.running")}</span>
              <span className="text-sm text-primary font-mono">{progress}%</span>
            </div>
            <Progress value={progress} className="h-2 mb-3" />
            <div className="grid grid-cols-3 gap-4 text-center">
              <div>
                <p className="text-lg font-bold text-foreground">{Math.floor(progress * 5)}</p>
                <p className="text-[10px] text-muted-foreground">{t("bench.completedReqs")}</p>
              </div>
              <div>
                <p className="text-lg font-bold text-primary">86.2</p>
                <p className="text-[10px] text-muted-foreground">{t("bench.currentTtft")}</p>
              </div>
              <div>
                <p className="text-lg font-bold text-primary">51.5</p>
                <p className="text-[10px] text-muted-foreground">{t("bench.currentTps")}</p>
              </div>
            </div>
          </div>
        )}

        <div className="flex gap-3">
          {isRunning ? (
            <Button variant="destructive" onClick={() => setIsRunning(false)}><Square className="h-4 w-4 mr-1" />{t("bench.stopTest")}</Button>
          ) : (
            <Button onClick={startBenchmark}><Play className="h-4 w-4 mr-1" />{t("bench.startTest")}</Button>
          )}
        </div>
      </div>
    </div>
  );
}
