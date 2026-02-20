"""PDF report generator for performance comparison results."""

from __future__ import annotations

import io
import os
from datetime import datetime, timezone
from typing import List

from fpdf import FPDF

from app.schemas import CompareResult


# ---------------------------------------------------------------------------
# Font discovery — pick the first available CJK font on the system
# ---------------------------------------------------------------------------

_CJK_FONT_CANDIDATES = [
    "/Library/Fonts/Arial Unicode.ttf",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/Supplemental/Songti.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    # Linux common paths
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
]


def _find_cjk_font() -> str | None:
    for path in _CJK_FONT_CANDIDATES:
        if os.path.isfile(path):
            return path
    return None


# ---------------------------------------------------------------------------
# PDF builder
# ---------------------------------------------------------------------------

class _ReportPDF(FPDF):
    """Custom FPDF subclass with header / footer."""

    def __init__(self, title: str, font_family: str) -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self._title = title
        self._font_family = font_family

    def header(self):
        self.set_font(self._font_family, "B", 10)
        self.set_text_color(120, 120, 120)
        self.cell(0, 8, self._title, align="L")
        self.ln(10)

    def footer(self):
        self.set_y(-15)
        self.set_font(self._font_family, "", 8)
        self.set_text_color(160, 160, 160)
        self.cell(0, 10, f"Page {self.page_no()}/{{nb}}", align="C")


def _pct_str(value: float) -> str:
    sign = "+" if value > 0 else ""
    return f"{sign}{value:.1f}%"


def _val_str(value: float, unit: str = "") -> str:
    s = f"{value:.1f}"
    if unit:
        s += f" {unit}"
    return s


def generate_compare_pdf(
    result: CompareResult,
    baseline_samples: List[dict] | None = None,
    optimized_samples: List[dict] | None = None,
) -> bytes:
    """Generate a PDF report and return its bytes."""

    cjk_font = _find_cjk_font()

    pdf = _ReportPDF(
        title="AICP Toolkit - Performance Comparison Report",
        font_family="cjk" if cjk_font else "Helvetica",
    )
    pdf.alias_nb_pages()

    if cjk_font:
        pdf.add_font("cjk", "", cjk_font, uni=True)
        pdf.add_font("cjk", "B", cjk_font, uni=True)
        font = "cjk"
    else:
        font = "Helvetica"

    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()

    # ------------------------------------------------------------------
    # Title
    # ------------------------------------------------------------------
    pdf.set_font(font, "B", 20)
    pdf.set_text_color(30, 30, 30)
    pdf.cell(0, 14, "Performance Comparison Report", ln=True, align="C")
    pdf.set_font(font, "", 14)
    pdf.cell(0, 10, "\u6027\u80fd\u5bf9\u6bd4\u62a5\u544a", ln=True, align="C")  # 性能对比报告
    pdf.ln(4)

    # Timestamp
    pdf.set_font(font, "", 9)
    pdf.set_text_color(120, 120, 120)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    pdf.cell(0, 6, f"Generated: {now}", ln=True, align="C")
    pdf.ln(8)

    # ------------------------------------------------------------------
    # Record info
    # ------------------------------------------------------------------
    pdf.set_font(font, "B", 12)
    pdf.set_text_color(30, 30, 30)
    pdf.cell(0, 8, "1. Test Records", ln=True)
    pdf.ln(2)

    _draw_info_table(pdf, font, [
        ["", "Baseline (\u57fa\u7ebf)", f"Optimized (\u4f18\u5316\u540e)"],
        ["Record ID", result.baseline_id, result.optimized_id],
        ["Record Name", result.baseline_name or "-", result.optimized_name or "-"],
    ])
    pdf.ln(6)

    if result.request_count_mismatch:
        pdf.set_font(font, "", 9)
        pdf.set_text_color(180, 120, 0)
        pdf.cell(0, 6, "\u26a0 Warning: The two records have different request counts. Results may be biased.", ln=True)
        pdf.set_text_color(30, 30, 30)
        pdf.ln(4)

    # ------------------------------------------------------------------
    # Improvement summary
    # ------------------------------------------------------------------
    pdf.set_font(font, "B", 12)
    pdf.cell(0, 8, "2. Performance Improvement Summary", ln=True)
    pdf.ln(2)

    metrics = [
        [
            "Metric",
            "Baseline (\u57fa\u7ebf)",
            "Optimized (\u4f18\u5316\u540e)",
            "Improvement (\u6539\u5584)",
        ],
        [
            "TTFT (ms)",
            _val_str(result.baseline_avg_ttft, "ms"),
            _val_str(result.optimized_avg_ttft, "ms"),
            _pct_str(result.ttft_improvement),
        ],
        [
            "TPS (tokens/s)",
            _val_str(result.baseline_avg_tps),
            _val_str(result.optimized_avg_tps),
            _pct_str(result.tps_improvement),
        ],
        [
            "E2E Latency (ms)",
            _val_str(result.baseline_avg_e2e),
            _val_str(result.optimized_avg_e2e),
            _pct_str(result.e2e_improvement),
        ],
        [
            "TPOT",
            "-",
            "-",
            _pct_str(result.tpot_improvement),
        ],
    ]
    _draw_metrics_table(pdf, font, metrics)
    pdf.ln(8)

    # ------------------------------------------------------------------
    # Interpretation
    # ------------------------------------------------------------------
    pdf.set_font(font, "B", 12)
    pdf.cell(0, 8, "3. Interpretation", ln=True)
    pdf.ln(2)
    pdf.set_font(font, "", 10)

    lines = []
    if result.ttft_improvement > 0:
        lines.append(f"\u2022 TTFT improved by {result.ttft_improvement:.1f}%: "
                     f"{result.baseline_avg_ttft:.1f}ms \u2192 {result.optimized_avg_ttft:.1f}ms")
    elif result.ttft_improvement < 0:
        lines.append(f"\u2022 TTFT regressed by {abs(result.ttft_improvement):.1f}%: "
                     f"{result.baseline_avg_ttft:.1f}ms \u2192 {result.optimized_avg_ttft:.1f}ms")
    else:
        lines.append(f"\u2022 TTFT unchanged: {result.baseline_avg_ttft:.1f}ms")

    if result.tps_improvement > 0:
        lines.append(f"\u2022 TPS improved by {result.tps_improvement:.1f}%: "
                     f"{result.baseline_avg_tps:.1f} \u2192 {result.optimized_avg_tps:.1f} tokens/s")
    elif result.tps_improvement < 0:
        lines.append(f"\u2022 TPS regressed by {abs(result.tps_improvement):.1f}%: "
                     f"{result.baseline_avg_tps:.1f} \u2192 {result.optimized_avg_tps:.1f} tokens/s")
    else:
        lines.append(f"\u2022 TPS unchanged: {result.baseline_avg_tps:.1f} tokens/s")

    if result.e2e_improvement > 0:
        lines.append(f"\u2022 E2E latency improved by {result.e2e_improvement:.1f}%: "
                     f"{result.baseline_avg_e2e:.1f}ms \u2192 {result.optimized_avg_e2e:.1f}ms")
    elif result.e2e_improvement < 0:
        lines.append(f"\u2022 E2E latency regressed by {abs(result.e2e_improvement):.1f}%: "
                     f"{result.baseline_avg_e2e:.1f}ms \u2192 {result.optimized_avg_e2e:.1f}ms")
    else:
        lines.append(f"\u2022 E2E latency unchanged: {result.baseline_avg_e2e:.1f}ms")

    for line in lines:
        pdf.cell(0, 7, line, ln=True)

    pdf.ln(8)

    # ------------------------------------------------------------------
    # Sample-level detail table (first 50 rows max)
    # ------------------------------------------------------------------
    if baseline_samples and optimized_samples:
        pdf.set_font(font, "B", 12)
        pdf.cell(0, 8, "4. Sample-Level Detail (first 50)", ln=True)
        pdf.ln(2)

        max_rows = min(50, len(baseline_samples), len(optimized_samples))
        detail_header = ["#", "B-TTFT", "O-TTFT", "B-TPS", "O-TPS", "B-E2E", "O-E2E"]
        detail_rows = [detail_header]
        for i in range(max_rows):
            b = baseline_samples[i]
            o = optimized_samples[i]
            detail_rows.append([
                str(i + 1),
                f"{b.get('ttft', 0):.0f}",
                f"{o.get('ttft', 0):.0f}",
                f"{b.get('tps', 0):.1f}",
                f"{o.get('tps', 0):.1f}",
                f"{b.get('e2e_latency', 0):.0f}",
                f"{o.get('e2e_latency', 0):.0f}",
            ])
        _draw_detail_table(pdf, font, detail_rows)

    # ------------------------------------------------------------------
    # Footer note
    # ------------------------------------------------------------------
    pdf.ln(10)
    pdf.set_font(font, "", 8)
    pdf.set_text_color(160, 160, 160)
    pdf.cell(0, 5, "Generated by AICP Toolkit (AI Gateway Toolkit)", ln=True, align="C")

    buf = io.BytesIO()
    pdf.output(buf)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Table drawing helpers
# ---------------------------------------------------------------------------

def _draw_info_table(pdf: FPDF, font: str, rows: list[list[str]]) -> None:
    col_widths = [30, 75, 75]
    pdf.set_font(font, "B", 9)
    pdf.set_fill_color(240, 240, 245)
    for j, cell in enumerate(rows[0]):
        pdf.cell(col_widths[j], 7, cell, border=1, fill=True, align="C")
    pdf.ln()

    pdf.set_font(font, "", 9)
    for row in rows[1:]:
        for j, cell in enumerate(row):
            pdf.cell(col_widths[j], 7, cell, border=1, align="C")
        pdf.ln()


def _draw_metrics_table(pdf: FPDF, font: str, rows: list[list[str]]) -> None:
    col_widths = [38, 42, 42, 42]

    # Header
    pdf.set_font(font, "B", 9)
    pdf.set_fill_color(55, 65, 81)
    pdf.set_text_color(255, 255, 255)
    for j, cell in enumerate(rows[0]):
        pdf.cell(col_widths[j], 8, cell, border=1, fill=True, align="C")
    pdf.ln()

    # Data rows
    pdf.set_text_color(30, 30, 30)
    for i, row in enumerate(rows[1:]):
        pdf.set_fill_color(248, 248, 252) if i % 2 == 0 else pdf.set_fill_color(255, 255, 255)
        pdf.set_font(font, "B", 9)
        pdf.cell(col_widths[0], 7, row[0], border=1, fill=True)
        pdf.set_font(font, "", 9)
        for j in range(1, len(row)):
            # Color the improvement column
            if j == 3:
                val = row[j]
                if val.startswith("+"):
                    pdf.set_text_color(22, 163, 74)  # green
                elif val.startswith("-"):
                    pdf.set_text_color(220, 38, 38)  # red
                else:
                    pdf.set_text_color(30, 30, 30)
            pdf.cell(col_widths[j], 7, row[j], border=1, fill=True, align="C")
            pdf.set_text_color(30, 30, 30)
        pdf.ln()


def _draw_detail_table(pdf: FPDF, font: str, rows: list[list[str]]) -> None:
    col_widths = [12, 24, 24, 24, 24, 28, 28]

    # Header
    pdf.set_font(font, "B", 8)
    pdf.set_fill_color(55, 65, 81)
    pdf.set_text_color(255, 255, 255)
    for j, cell in enumerate(rows[0]):
        pdf.cell(col_widths[j], 7, cell, border=1, fill=True, align="C")
    pdf.ln()

    # Data rows
    pdf.set_font(font, "", 8)
    pdf.set_text_color(30, 30, 30)
    for i, row in enumerate(rows[1:]):
        pdf.set_fill_color(248, 248, 252) if i % 2 == 0 else pdf.set_fill_color(255, 255, 255)
        for j, cell in enumerate(row):
            pdf.cell(col_widths[j], 6, cell, border=1, fill=True, align="C")
        pdf.ln()
