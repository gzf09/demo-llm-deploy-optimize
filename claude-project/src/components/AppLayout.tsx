import { useState } from "react";
import { NavLink } from "react-router-dom";
import {
  Settings, Activity, TestTube2, GitCompareArrows, Database,
  Rocket, ChevronLeft, ChevronRight, Cpu, BarChart3,
} from "lucide-react";
import { useApp } from "@/contexts/AppContext";
import ToolbarSwitcher from "@/components/ToolbarSwitcher";

interface AppLayoutProps {
  children: React.ReactNode;
}

const perfLinks = [
  { to: "/service-config", labelKey: "nav.serviceConfig" as const, icon: Settings },
  { to: "/performance-analysis", labelKey: "nav.perfAnalysis" as const, icon: Activity },
  { to: "/benchmark", labelKey: "nav.benchmark" as const, icon: TestTube2 },
  { to: "/comparison", labelKey: "nav.comparison" as const, icon: GitCompareArrows },
  { to: "/records", labelKey: "nav.records" as const, icon: Database },
];

const deployLinks = [
  { to: "/deploy", labelKey: "nav.deploy" as const, icon: Rocket },
];

export default function AppLayout({ children }: AppLayoutProps) {
  const [collapsed, setCollapsed] = useState(false);
  const { t } = useApp();

  return (
    <div className="flex min-h-screen w-full">
      {/* Sidebar */}
      <aside
        className={`flex flex-col border-r border-border bg-sidebar transition-all duration-300 ${
          collapsed ? "w-16" : "w-60"
        }`}
      >
        <div className="flex h-14 items-center border-b border-border px-4">
          <Cpu className="h-6 w-6 shrink-0 text-primary" />
          {!collapsed && (
            <span className="ml-2 text-sm font-bold tracking-wide text-gradient">
              {t("app.brandName")}
            </span>
          )}
        </div>

        <nav className="flex-1 overflow-y-auto py-4">
          <div className="px-3 mb-2">
            {!collapsed && (
              <p className="mb-2 px-2 text-[10px] font-semibold uppercase tracking-widest text-muted-foreground">
                {t("nav.perfTool")}
              </p>
            )}
            {collapsed && <BarChart3 className="mx-auto mb-2 h-3 w-3 text-muted-foreground" />}
            <ul className="space-y-1">
              {perfLinks.map((link) => (
                <li key={link.to}>
                  <NavLink
                    to={link.to}
                    className={({ isActive }) =>
                      `flex items-center gap-2 rounded-md px-2 py-2 text-sm transition-colors ${
                        isActive
                          ? "bg-primary/10 text-primary font-medium"
                          : "text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground"
                      }`
                    }
                  >
                    <link.icon className="h-4 w-4 shrink-0" />
                    {!collapsed && <span>{t(link.labelKey)}</span>}
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>

          <div className="my-3 mx-3 border-t border-border" />

          <div className="px-3">
            {!collapsed && (
              <p className="mb-2 px-2 text-[10px] font-semibold uppercase tracking-widest text-muted-foreground">
                {t("nav.deployTool")}
              </p>
            )}
            {collapsed && <Rocket className="mx-auto mb-2 h-3 w-3 text-muted-foreground" />}
            <ul className="space-y-1">
              {deployLinks.map((link) => (
                <li key={link.to}>
                  <NavLink
                    to={link.to}
                    className={({ isActive }) =>
                      `flex items-center gap-2 rounded-md px-2 py-2 text-sm transition-colors ${
                        isActive
                          ? "bg-primary/10 text-primary font-medium"
                          : "text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground"
                      }`
                    }
                  >
                    <link.icon className="h-4 w-4 shrink-0" />
                    {!collapsed && <span>{t(link.labelKey)}</span>}
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        </nav>

        <button
          onClick={() => setCollapsed(!collapsed)}
          className="flex h-10 items-center justify-center border-t border-border text-muted-foreground hover:text-foreground transition-colors"
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
        </button>
      </aside>

      {/* Main Content */}
      <main className="flex-1 overflow-auto">
        {/* Top toolbar */}
        <div className="flex items-center justify-end border-b border-border px-6 py-2">
          <ToolbarSwitcher />
        </div>
        <div className="p-6">{children}</div>
      </main>
    </div>
  );
}
