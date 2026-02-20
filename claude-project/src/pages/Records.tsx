import { useState, useEffect, useCallback } from "react";
import { Database, Trash2, Edit2, Download, Search, FileX, ChevronUp, ChevronDown } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent,
  AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import {
  Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";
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
  created_at: string;
  target_address: string;
  model_name: string;
  dataset_source: string;
  total_requests: number;
  avg_ttft: number;
  avg_tps: number;
  avg_e2e_latency: number;
  storage_size: number;
}

interface RecordListResponse {
  items: RecordItem[];
  total: number;
  page: number;
  page_size: number;
}

// ---------------------------------------------------------------------------
// API helpers
// ---------------------------------------------------------------------------

const API = "/api";

async function apiListRecords(params: {
  search?: string;
  type?: string;
  status?: string;
  sort_by?: string;
  sort_order?: string;
  page?: number;
  page_size?: number;
}): Promise<RecordListResponse> {
  const qs = new URLSearchParams();
  if (params.search) qs.set("search", params.search);
  if (params.type) qs.set("type", params.type);
  if (params.status) qs.set("status", params.status);
  if (params.sort_by) qs.set("sort_by", params.sort_by);
  if (params.sort_order) qs.set("sort_order", params.sort_order);
  if (params.page) qs.set("page", String(params.page));
  if (params.page_size) qs.set("page_size", String(params.page_size));
  const res = await fetch(`${API}/records?${qs.toString()}`);
  if (!res.ok) throw new Error("Failed to load records");
  return res.json();
}

async function apiDeleteRecord(id: string): Promise<void> {
  const res = await fetch(`${API}/records/${id}`, { method: "DELETE" });
  if (!res.ok) throw new Error("Failed to delete record");
}

async function apiRenameRecord(id: string, name: string): Promise<void> {
  const res = await fetch(`${API}/records/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });
  if (!res.ok) throw new Error("Failed to rename record");
}

async function apiExportRecord(id: string, format: string): Promise<void> {
  const res = await fetch(`${API}/records/${id}/export?format=${format}`);
  if (!res.ok) throw new Error("Failed to export record");
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${id}.${format}`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function formatBytes(bytes: number) {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

function formatDate(iso: string, locale: string) {
  return new Date(iso).toLocaleString(locale === "zh" ? "zh-CN" : "en-US", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
}

type SortField = "name" | "total_requests" | "avg_ttft" | "avg_tps" | "created_at" | "storage_size";
type SortDir = "asc" | "desc";

const PAGE_SIZE = 10;

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function RecordsPage() {
  const { t, locale } = useApp();

  // Data from API
  const [records, setRecords] = useState<RecordItem[]>([]);
  const [totalCount, setTotalCount] = useState(0);

  // Search & filter
  const [searchQuery, setSearchQuery] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  // Sort
  const [sortField, setSortField] = useState<SortField>("created_at");
  const [sortDir, setSortDir] = useState<SortDir>("desc");

  // Pagination
  const [currentPage, setCurrentPage] = useState(1);

  // Delete dialog
  const [deleteTarget, setDeleteTarget] = useState<RecordItem | null>(null);

  // Edit dialog
  const [editTarget, setEditTarget] = useState<RecordItem | null>(null);
  const [editName, setEditName] = useState("");

  const totalPages = Math.max(1, Math.ceil(totalCount / PAGE_SIZE));

  const fetchRecords = useCallback(async () => {
    try {
      const data = await apiListRecords({
        search: searchQuery || undefined,
        type: typeFilter || undefined,
        status: statusFilter || undefined,
        sort_by: sortField,
        sort_order: sortDir,
        page: currentPage,
        page_size: PAGE_SIZE,
      });
      setRecords(data.items);
      setTotalCount(data.total);
    } catch {
      toast.error(t("records.loadFailed"));
    }
  }, [searchQuery, typeFilter, statusFilter, sortField, sortDir, currentPage, t]);

  useEffect(() => {
    fetchRecords();
  }, [fetchRecords]);

  const toggleSort = (field: SortField) => {
    if (sortField === field) {
      setSortDir(sortDir === "asc" ? "desc" : "asc");
    } else {
      setSortField(field);
      setSortDir("asc");
    }
    setCurrentPage(1);
  };

  const SortIcon = ({ field }: { field: SortField }) => {
    if (sortField !== field) return null;
    return sortDir === "asc" ? <ChevronUp className="h-3 w-3 inline ml-0.5" /> : <ChevronDown className="h-3 w-3 inline ml-0.5" />;
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await apiDeleteRecord(deleteTarget.id);
      toast.success(t("records.deleteSuccess"));
      setDeleteTarget(null);
      fetchRecords();
    } catch {
      toast.error("Delete failed");
    }
  };

  const handleEditSave = async () => {
    if (!editTarget || !editName.trim()) return;
    try {
      await apiRenameRecord(editTarget.id, editName.trim());
      toast.success(t("records.editSuccess"));
      setEditTarget(null);
      fetchRecords();
    } catch {
      toast.error("Rename failed");
    }
  };

  const handleExport = async (r: RecordItem) => {
    try {
      await apiExportRecord(r.id, "json");
      toast.success(t("records.exportSuccess"));
    } catch {
      toast.error("Export failed");
    }
  };

  const openEdit = (r: RecordItem) => {
    setEditTarget(r);
    setEditName(r.name);
  };

  return (
    <div>
      <div className="mb-6">
        <div className="flex items-center gap-2 mb-1">
          <Database className="h-5 w-5 text-primary" />
          <h1 className="text-xl font-bold text-foreground">{t("records.title")}</h1>
        </div>
        <p className="text-sm text-muted-foreground">{t("records.desc")}</p>
      </div>

      {/* Search & filters */}
      <div className="mb-4 space-y-3">
        <div className="relative max-w-sm">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            value={searchQuery}
            onChange={(e) => { setSearchQuery(e.target.value); setCurrentPage(1); }}
            placeholder={t("records.searchPlaceholder")}
            className="pl-9 bg-secondary border-border"
          />
        </div>
        <div className="flex gap-4 flex-wrap">
          <div className="flex gap-1">
            {(["", "capture", "benchmark"] as const).map((f) => (
              <Button key={f || "all"} size="sm" variant={typeFilter === f ? "default" : "outline"} onClick={() => { setTypeFilter(f); setCurrentPage(1); }}>
                {f === "" ? t("records.filterAll") : f === "capture" ? t("records.filterCapture") : t("records.filterBenchmark")}
              </Button>
            ))}
          </div>
          <div className="flex gap-1">
            {(["", "running", "completed", "stopped"] as const).map((f) => (
              <Button key={f || "all"} size="sm" variant={statusFilter === f ? "default" : "outline"} onClick={() => { setStatusFilter(f); setCurrentPage(1); }}>
                {f === "" ? t("records.filterAll") : f === "running" ? t("records.filterRunning") : f === "completed" ? t("records.filterCompleted") : t("records.filterStopped")}
              </Button>
            ))}
          </div>
        </div>
      </div>

      {/* Table */}
      <div className="rounded-lg border border-border bg-card overflow-hidden">
        {records.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-16 text-muted-foreground">
            <FileX className="h-10 w-10 mb-3" />
            <p className="text-sm font-medium">{t("records.emptyTitle")}</p>
            <p className="text-xs mt-1">{t("records.emptyDesc")}</p>
          </div>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border bg-secondary/50">
                <th className="text-left p-3 text-xs font-medium text-muted-foreground cursor-pointer select-none" onClick={() => toggleSort("name")}>
                  {t("records.name")}<SortIcon field="name" />
                </th>
                <th className="text-left p-3 text-xs font-medium text-muted-foreground">{t("records.type")}</th>
                <th className="text-left p-3 text-xs font-medium text-muted-foreground">{t("records.status")}</th>
                <th className="text-right p-3 text-xs font-medium text-muted-foreground cursor-pointer select-none" onClick={() => toggleSort("total_requests")}>
                  {t("records.requests")}<SortIcon field="total_requests" />
                </th>
                <th className="text-right p-3 text-xs font-medium text-muted-foreground cursor-pointer select-none" onClick={() => toggleSort("avg_ttft")}>
                  {t("records.avgTtft")}<SortIcon field="avg_ttft" />
                </th>
                <th className="text-right p-3 text-xs font-medium text-muted-foreground cursor-pointer select-none" onClick={() => toggleSort("avg_tps")}>
                  {t("records.avgTps")}<SortIcon field="avg_tps" />
                </th>
                <th className="text-left p-3 text-xs font-medium text-muted-foreground cursor-pointer select-none" onClick={() => toggleSort("created_at")}>
                  {t("records.time")}<SortIcon field="created_at" />
                </th>
                <th className="text-right p-3 text-xs font-medium text-muted-foreground cursor-pointer select-none" onClick={() => toggleSort("storage_size")}>
                  {t("records.size")}<SortIcon field="storage_size" />
                </th>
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
                      <Button variant="ghost" size="icon" className="h-7 w-7" onClick={() => openEdit(r)}>
                        <Edit2 className="h-3 w-3" />
                      </Button>
                      <Button variant="ghost" size="icon" className="h-7 w-7" onClick={() => handleExport(r)}>
                        <Download className="h-3 w-3" />
                      </Button>
                      <Button
                        variant="ghost" size="icon"
                        className="h-7 w-7 text-destructive hover:text-destructive"
                        disabled={r.status === "running"}
                        onClick={() => setDeleteTarget(r)}
                      >
                        <Trash2 className="h-3 w-3" />
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Pagination */}
      {totalCount > PAGE_SIZE && (
        <div className="flex items-center justify-center gap-2 mt-4">
          <Button size="sm" variant="outline" disabled={currentPage <= 1} onClick={() => setCurrentPage(currentPage - 1)}>
            {t("records.prev")}
          </Button>
          <span className="text-xs text-muted-foreground">
            {t("records.page")} {currentPage} / {totalPages}
          </span>
          <Button size="sm" variant="outline" disabled={currentPage >= totalPages} onClick={() => setCurrentPage(currentPage + 1)}>
            {t("records.next")}
          </Button>
        </div>
      )}

      {/* Delete confirmation dialog */}
      <AlertDialog open={!!deleteTarget} onOpenChange={(open) => { if (!open) setDeleteTarget(null); }}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t("records.deleteTitle")}</AlertDialogTitle>
            <AlertDialogDescription>
              {t("records.deleteDesc")}
              {deleteTarget && <span className="block mt-1 font-medium text-foreground">{deleteTarget.name}</span>}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{t("records.deleteCancel")}</AlertDialogCancel>
            <AlertDialogAction onClick={handleDelete} className="bg-destructive text-destructive-foreground hover:bg-destructive/90">
              {t("records.deleteConfirm")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      {/* Edit/rename dialog */}
      <Dialog open={!!editTarget} onOpenChange={(open) => { if (!open) setEditTarget(null); }}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t("records.editTitle")}</DialogTitle>
          </DialogHeader>
          <div>
            <Label className="text-xs text-muted-foreground">{t("records.editNameLabel")}</Label>
            <Input value={editName} onChange={(e) => setEditName(e.target.value)} className="mt-1 bg-secondary border-border" />
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setEditTarget(null)}>{t("records.editCancel")}</Button>
            <Button onClick={handleEditSave}>{t("records.editSave")}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
