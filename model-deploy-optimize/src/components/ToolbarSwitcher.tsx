import { useApp, type ColorTheme } from "@/contexts/AppContext";
import { Globe, Palette } from "lucide-react";
import type { Locale } from "@/lib/i18n";

const colorOptions: { value: ColorTheme; label: string; color: string }[] = [
  { value: "cyan", label: "Cyan", color: "bg-[hsl(174,72%,50%)]" },
  { value: "blue", label: "Blue", color: "bg-[hsl(217,91%,60%)]" },
  { value: "green", label: "Green", color: "bg-[hsl(152,60%,45%)]" },
  { value: "orange", label: "Orange", color: "bg-[hsl(28,90%,55%)]" },
  { value: "purple", label: "Purple", color: "bg-[hsl(270,60%,60%)]" },
];

export default function ToolbarSwitcher() {
  const { locale, setLocale, colorTheme, setColorTheme } = useApp();

  return (
    <div className="flex items-center gap-3">
      {/* Language */}
      <button
        onClick={() => setLocale(locale === "zh" ? "en" : "zh" as Locale)}
        className="flex items-center gap-1.5 rounded-md border border-border bg-secondary px-2.5 py-1.5 text-xs text-foreground hover:bg-muted transition-colors"
        title={locale === "zh" ? "Switch to English" : "切换到中文"}
      >
        <Globe className="h-3.5 w-3.5 text-primary" />
        <span className="font-medium">{locale === "zh" ? "EN" : "中"}</span>
      </button>

      {/* Color theme */}
      <div className="flex items-center gap-1.5 rounded-md border border-border bg-secondary px-2 py-1.5">
        <Palette className="h-3.5 w-3.5 text-primary" />
        {colorOptions.map((opt) => (
          <button
            key={opt.value}
            onClick={() => setColorTheme(opt.value)}
            className={`h-4 w-4 rounded-full transition-all ${opt.color} ${
              colorTheme === opt.value ? "ring-2 ring-foreground ring-offset-1 ring-offset-background scale-110" : "opacity-60 hover:opacity-100"
            }`}
            title={opt.label}
          />
        ))}
      </div>
    </div>
  );
}
