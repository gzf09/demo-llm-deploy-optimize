import { useApp } from "@/contexts/AppContext";

interface ComparisonCardProps {
  title: string;
  baselineValue: number;
  optimizedValue: number;
  unit: string;
  lowerIsBetter: boolean;
}

export default function ComparisonCard({ title, baselineValue, optimizedValue, unit, lowerIsBetter }: ComparisonCardProps) {
  const { t } = useApp();
  const diff = lowerIsBetter
    ? ((baselineValue - optimizedValue) / baselineValue) * 100
    : ((optimizedValue - baselineValue) / baselineValue) * 100;
  const isPositive = diff > 0;

  return (
    <div className="rounded-lg border border-border bg-card p-5 glow-card">
      <p className="text-xs font-medium text-muted-foreground mb-3">{title}</p>
      <div className={`text-3xl font-bold mb-3 ${isPositive ? "text-success" : "text-destructive"}`}>
        {isPositive ? "+" : ""}{diff.toFixed(1)}%
      </div>
      <div className="flex items-center gap-2 text-sm">
        <span className="text-muted-foreground">{baselineValue.toFixed(1)} {unit}</span>
        <span className="text-muted-foreground">→</span>
        <span className="text-foreground font-medium">{optimizedValue.toFixed(1)} {unit}</span>
      </div>
      <p className="mt-1 text-[10px] text-muted-foreground">
        {lowerIsBetter ? t("compare.decrease") : t("compare.increase")} {Math.abs(diff).toFixed(1)}%
      </p>
    </div>
  );
}
