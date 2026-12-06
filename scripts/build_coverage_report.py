#!/usr/bin/env python3
"""Build a unified HTML coverage dashboard from backend/frontend coverage artifacts.

Reads:
- report/backend/coverage.json (coverage.py JSON)
- report/frontend/coverage-summary.json (Vitest/Istanbul json-summary)

Writes:
- report/index.html
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "report"
BACKEND_JSON = REPORT_DIR / "backend" / "coverage.json"
FRONTEND_JSON = REPORT_DIR / "frontend" / "coverage-summary.json"
OUT_HTML = REPORT_DIR / "index.html"


@dataclass
class Metric:
    label: str
    pct: float | None
    covered: int | None = None
    total: int | None = None

    @property
    def pct_display(self) -> str:
        return "—" if self.pct is None else f"{self.pct:.1f}%"

    @property
    def ratio_display(self) -> str:
        if self.covered is None or self.total is None:
            return "нет данных"
        return f"{self.covered} / {self.total}"


@dataclass
class FileRow:
    path: str
    pct: float
    covered: int
    total: int
    missing: int | None = None


def _pct(covered: int, total: int) -> float:
    return 100.0 if total == 0 else (covered / total) * 100.0


def load_backend() -> tuple[list[Metric], list[FileRow], dict]:
    if not BACKEND_JSON.exists():
        return [], [], {"status": "missing"}
    data = json.loads(BACKEND_JSON.read_text())
    totals = data.get("totals", {})
    lines_total = int(totals.get("num_statements", 0))
    lines_covered = int(totals.get("covered_lines", 0))
    lines_missing = int(totals.get("missing_lines", max(lines_total - lines_covered, 0)))
    line_pct = float(totals.get("percent_covered", _pct(lines_covered, lines_total)))

    metrics = [
        Metric("Statements", line_pct, lines_covered, lines_total),
        Metric("Missing", (100.0 - line_pct) if lines_total else 100.0, lines_missing, lines_total),
    ]

    branches_total = totals.get("num_branches")
    branches_covered = totals.get("covered_branches")
    if branches_total is not None and branches_covered is not None:
        bt = int(branches_total)
        bc = int(branches_covered)
        metrics.insert(1, Metric("Branches", _pct(bc, bt), bc, bt))

    files: list[FileRow] = []
    for path, info in (data.get("files") or {}).items():
        summary = info.get("summary", {})
        total = int(summary.get("num_statements", 0))
        covered = int(summary.get("covered_lines", 0))
        missing = int(summary.get("missing_lines", max(total - covered, 0)))
        pct = float(summary.get("percent_covered", _pct(covered, total)))
        display = path
        root_str = str(ROOT)
        if display.startswith(root_str):
            display = display[len(root_str):].lstrip("/")
        display = display.replace("backend/src/", "")
        files.append(FileRow(display, pct, covered, total, missing))
    files.sort(key=lambda r: (r.pct, -r.total))
    meta = {
        "status": "ok",
        "files_count": len(files),
        "lines_total": lines_total,
        "lines_covered": lines_covered,
        "lines_missing": lines_missing,
        "line_pct": line_pct,
    }
    return metrics, files, meta


def load_frontend() -> tuple[list[Metric], list[FileRow], dict]:
    if not FRONTEND_JSON.exists():
        return [], [], {"status": "missing"}
    data = json.loads(FRONTEND_JSON.read_text())
    total = data.get("total", {})

    def m(key: str, label: str) -> Metric:
        entry = total.get(key) or {}
        pct = entry.get("pct")
        covered = entry.get("covered")
        tot = entry.get("total")
        if pct is None:
            return Metric(label, None)
        return Metric(label, float(pct), int(covered), int(tot))

    metrics = [m("statements", "Statements"), m("branches", "Branches"), m("functions", "Functions"), m("lines", "Lines")]

    files: list[FileRow] = []
    for path, info in data.items():
        if path == "total":
            continue
        lines = info.get("lines") or {}
        pct = lines.get("pct")
        covered = lines.get("covered")
        tot = lines.get("total")
        if pct is None or covered is None or tot is None:
            continue
        display = path
        root_str = str(ROOT)
        if display.startswith(root_str):
            display = display[len(root_str):].lstrip("/")
        display = display.replace("frontend/src/", "src/")
        files.append(FileRow(display, float(pct), int(covered), int(tot), int(tot) - int(covered)))
    files.sort(key=lambda r: (r.pct, -r.total))
    line = (total.get("lines") or {})
    meta = {
        "status": "ok",
        "files_count": len(files),
        "lines_total": int(line.get("total", 0)),
        "lines_covered": int(line.get("covered", 0)),
        "line_pct": float(line.get("pct", 0.0)),
    }
    return metrics, files, meta


def color_for_pct(pct: float | None) -> str:
    if pct is None:
        return "#9ca3af"
    if pct >= 80:
        return "#16a34a"
    if pct >= 60:
        return "#ca8a04"
    if pct >= 40:
        return "#ea580c"
    return "#dc2626"


def donut_svg(pct: float | None, label: str, size: int = 132, stroke: int = 14) -> str:
    radius = (size - stroke) / 2
    circ = 2 * 3.141592653589793 * radius
    p = 0.0 if pct is None else max(0.0, min(100.0, pct))
    dash = (p / 100.0) * circ
    gap = circ - dash
    color = color_for_pct(pct)
    pct_text = "—" if pct is None else f"{p:.1f}%"
    return f"""
<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}" role="img" aria-label="{escape(label)} {escape(pct_text)}">
  <circle cx="{size/2}" cy="{size/2}" r="{radius}" fill="none" stroke="#e5e7eb" stroke-width="{stroke}" />
  <circle cx="{size/2}" cy="{size/2}" r="{radius}" fill="none" stroke="{color}" stroke-width="{stroke}"
    stroke-linecap="round" stroke-dasharray="{dash:.2f} {gap:.2f}" transform="rotate(-90 {size/2} {size/2})" />
  <text x="50%" y="50%" dominant-baseline="middle" text-anchor="middle" font-size="20" font-weight="700" fill="#111827">{escape(pct_text)}</text>
  <text x="50%" y="64%" dominant-baseline="middle" text-anchor="middle" font-size="10" fill="#6b7280">{escape(label)}</text>
</svg>""".strip()


def bar_row(label: str, pct: float | None, ratio: str) -> str:
    p = 0.0 if pct is None else max(0.0, min(100.0, pct))
    color = color_for_pct(pct)
    pct_text = "—" if pct is None else f"{p:.1f}%"
    return f"""
    <div class="metric-row">
      <div class="metric-label"><span>{escape(label)}</span><span class="metric-ratio">{escape(ratio)}</span></div>
      <div class="bar-track"><div class="bar-fill" style="width:{p:.2f}%;background:{color}"></div></div>
      <div class="metric-pct" style="color:{color}">{escape(pct_text)}</div>
    </div>"""


def metric_cards(metrics: list[Metric]) -> str:
    if not metrics:
        return '<p class="muted">Нет данных. Запустите <code>make coverage</code>.</p>'
    cards = []
    for m in metrics:
        cards.append(f"""
      <div class="mini-card">
        <div class="mini-label">{escape(m.label)}</div>
        <div class="mini-value" style="color:{color_for_pct(m.pct)}">{escape(m.pct_display)}</div>
        <div class="mini-ratio">{escape(m.ratio_display)}</div>
      </div>""")
    return '<div class="mini-grid">' + "".join(cards) + "</div>"


def files_table(files: list[FileRow], *, limit: int = 15) -> str:
    if not files:
        return '<p class="muted">Нет данных по файлам.</p>'
    rows = []
    for f in files[:limit]:
        color = color_for_pct(f.pct)
        rows.append(f"""
        <tr>
          <td class="file-path">{escape(f.path)}</td>
          <td class="num">{f.covered}</td>
          <td class="num">{f.total}</td>
          <td class="num">{'' if f.missing is None else f.missing}</td>
          <td>
            <div class="table-bar"><div class="table-bar-fill" style="width:{max(0,min(100,f.pct)):.2f}%;background:{color}"></div></div>
          </td>
          <td class="num" style="color:{color};font-weight:700">{f.pct:.1f}%</td>
        </tr>""")
    return f"""
    <div class="table-wrap">
      <table>
        <thead><tr><th>Файл</th><th>Покрыто</th><th>Всего</th><th>Пропущено</th><th>Покрытие</th><th>%</th></tr></thead>
        <tbody>{''.join(rows)}</tbody>
      </table>
    </div>
    <p class="muted small">Показаны {min(limit, len(files))} файлов с наименьшим покрытием из {len(files)}.</p>"""


def section(title: str, subtitle: str, detail_href: str, metrics: list[Metric], files: list[FileRow], meta: dict, accent: str) -> str:
    main_pct = meta.get("line_pct") if meta.get("status") == "ok" else None
    bars = "".join(bar_row(m.label, m.pct, m.ratio_display) for m in metrics if m.label != "Missing") if metrics else ""
    status_note = "" if meta.get("status") == "ok" else '<p class="warn">Данные не найдены (отчёт не был сгенерирован).</p>'
    return f"""
  <section class="panel">
    <div class="panel-head">
      <div>
        <div class="eyebrow">{escape(accent)}</div>
        <h2>{escape(title)}</h2>
        <p class="muted">{escape(subtitle)}</p>
      </div>
      <a class="btn" href="{escape(detail_href)}">Открыть детальный HTML</a>
    </div>
    {status_note}
    <div class="panel-body">
      <div class="donut-wrap">
        {donut_svg(main_pct, 'Line coverage')}
        <div class="donut-caption">Покрытие строк</div>
      </div>
      <div class="metrics-wrap">
        {metric_cards(metrics)}
        <div class="bars">{bars}</div>
      </div>
    </div>
    <details class="files-details" {'open' if files else ''}>
      <summary>Файлы с наименьшим покрытием</summary>
      {files_table(files)}
    </details>
  </section>"""


def overall_card(name: str, meta: dict, href: str) -> str:
    pct = meta.get("line_pct") if meta.get("status") == "ok" else None
    color = color_for_pct(pct)
    pct_text = "—" if pct is None else f"{float(pct):.1f}%"
    files = meta.get("files_count", 0)
    covered = meta.get("lines_covered", 0)
    total = meta.get("lines_total", 0)
    return f"""
    <a class="summary-card" href="{escape(href)}">
      <div class="summary-name">{escape(name)}</div>
      <div class="summary-pct" style="color:{color}">{escape(pct_text)}</div>
      <div class="summary-meta">{covered} / {total} строк покрыто</div>
      <div class="summary-meta">{files} файлов в отчёте</div>
      <div class="summary-bar"><div style="width:{0 if pct is None else max(0,min(100,float(pct))):.2f}%;background:{color};height:100%;border-radius:999px"></div></div>
    </a>"""


def build_html() -> str:
    backend_metrics, backend_files, backend_meta = load_backend()
    frontend_metrics, frontend_files, frontend_meta = load_frontend()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    pcts = [m["line_pct"] for m in (backend_meta, frontend_meta) if m.get("status") == "ok"]
    overall = sum(pcts) / len(pcts) if pcts else None

    return f"""<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Coverage Report — tech_interview_agent</title>
  <style>
    :root{{--bg:#f6f8fb;--card:#fff;--text:#111827;--muted:#6b7280;--border:#e5e7eb;--brand:#2563eb;--brand2:#7c3aed;}}
    *{{box-sizing:border-box}} body{{margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--text);line-height:1.45}}
    .container{{max-width:1280px;margin:0 auto;padding:28px 20px 48px}}
    .hero{{background:linear-gradient(135deg,#1e3a8a 0%,#2563eb 45%,#7c3aed 100%);color:#fff;border-radius:20px;padding:28px 28px 24px;box-shadow:0 10px 30px rgba(37,99,235,.22);margin-bottom:22px}}
    .hero h1{{margin:0 0 6px;font-size:32px;letter-spacing:-.02em}} .hero p{{margin:0;color:rgba(255,255,255,.88)}}
    .hero-grid{{display:grid;grid-template-columns:1fr auto;gap:20px;align-items:end;margin-top:18px}}
    .hero-stats{{display:flex;gap:18px;flex-wrap:wrap}}
    .hero-stat{{background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.18);border-radius:14px;padding:12px 16px;min-width:150px}}
    .hero-stat .k{{font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:rgba(255,255,255,.75)}} .hero-stat .v{{font-size:28px;font-weight:800;margin-top:4px}}
    .hero-meta{{font-size:13px;color:rgba(255,255,255,.8)}}
    .summary-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px;margin:20px 0 24px}}
    .summary-card{{display:block;background:var(--card);border:1px solid var(--border);border-radius:16px;padding:18px 18px 16px;text-decoration:none;color:inherit;box-shadow:0 1px 2px rgba(0,0,0,.04);transition:transform .12s ease,box-shadow .12s ease}}
    .summary-card:hover{{transform:translateY(-2px);box-shadow:0 8px 20px rgba(0,0,0,.08)}}
    .summary-name{{font-size:14px;color:var(--muted);font-weight:600}} .summary-pct{{font-size:34px;font-weight:800;margin:6px 0}} .summary-meta{{font-size:13px;color:var(--muted)}} .summary-bar{{margin-top:12px;height:8px;background:#edf2f7;border-radius:999px;overflow:hidden}}
    .panel{{background:var(--card);border:1px solid var(--border);border-radius:18px;padding:22px;margin-bottom:20px;box-shadow:0 1px 2px rgba(0,0,0,.04)}}
    .panel-head{{display:flex;justify-content:space-between;gap:16px;align-items:flex-start;flex-wrap:wrap;margin-bottom:18px}}
    .eyebrow{{font-size:12px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--brand);margin-bottom:6px}}
    .panel h2{{margin:0 0 4px;font-size:26px}} .muted{{color:var(--muted)}} .small{{font-size:12px;margin-top:10px}}
    .btn{{display:inline-block;background:var(--brand);color:#fff;text-decoration:none;padding:10px 14px;border-radius:10px;font-weight:700;font-size:14px}} .btn:hover{{background:#1d4ed8}}
    .panel-body{{display:grid;grid-template-columns:220px 1fr;gap:24px;align-items:start}}
    .donut-wrap{{text-align:center;padding:10px 0}} .donut-caption{{margin-top:8px;font-size:13px;color:var(--muted);font-weight:600}}
    .mini-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin-bottom:18px}}
    .mini-card{{background:#f8fafc;border:1px solid #eef2f7;border-radius:12px;padding:14px}} .mini-label{{font-size:12px;color:var(--muted);font-weight:600;text-transform:uppercase;letter-spacing:.04em}}
    .mini-value{{font-size:28px;font-weight:800;margin:4px 0}} .mini-ratio{{font-size:12px;color:var(--muted)}}
    .bars{{display:flex;flex-direction:column;gap:10px}} .metric-row{{display:grid;grid-template-columns:180px 1fr 70px;gap:12px;align-items:center}}
    .metric-label{{display:flex;justify-content:space-between;gap:10px;font-size:14px}} .metric-ratio{{color:var(--muted);font-size:12px}} .metric-pct{{text-align:right;font-weight:700}}
    .bar-track{{height:10px;background:#edf2f7;border-radius:999px;overflow:hidden}} .bar-fill{{height:100%;border-radius:999px}}
    .files-details{{margin-top:18px;border-top:1px solid var(--border);padding-top:14px}} .files-details summary{{cursor:pointer;font-weight:700;color:#1f2937}}
    .table-wrap{{overflow:auto;margin-top:12px}} table{{width:100%;border-collapse:collapse;font-size:14px}} th,td{{padding:10px 10px;border-bottom:1px solid #eef2f7;text-align:left}}
    th{{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.04em}} .file-path{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12px;word-break:break-all}} .num{{text-align:right;white-space:nowrap}}
    .table-bar{{width:160px;height:8px;background:#edf2f7;border-radius:999px;overflow:hidden}} .table-bar-fill{{height:100%;border-radius:999px}}
    .warn{{background:#fff7ed;border:1px solid #fed7aa;color:#9a3412;padding:10px 12px;border-radius:10px}}
    .footer{{margin-top:24px;font-size:12px;color:var(--muted);text-align:center}}
    code{{background:#eef2ff;padding:2px 6px;border-radius:6px}}
    @media (max-width:900px){{.panel-body{{grid-template-columns:1fr}}.metric-row{{grid-template-columns:1fr;gap:6px}}.metric-pct{{text-align:left}}.hero-grid{{grid-template-columns:1fr}}}}
  </style>
</head>
<body>
  <div class="container">
    <header class="hero">
      <h1>Test Coverage Report</h1>
      <p>Единый отчёт покрытия тестов проекта <strong>tech_interview_agent</strong> (backend + frontend).</p>
      <div class="hero-grid">
        <div class="hero-stats">
          <div class="hero-stat"><div class="k">Общее покрытие (avg lines)</div><div class="v">{'—' if overall is None else f'{overall:.1f}%'}</div></div>
          <div class="hero-stat"><div class="k">Backend lines</div><div class="v">{'—' if backend_meta.get('status')!='ok' else f"{backend_meta['line_pct']:.1f}%"}</div></div>
          <div class="hero-stat"><div class="k">Frontend lines</div><div class="v">{'—' if frontend_meta.get('status')!='ok' else f"{frontend_meta['line_pct']:.1f}%"}</div></div>
        </div>
        <div class="hero-meta">Сгенерировано: {escape(now)}<br/>Команда: <code>make coverage</code></div>
      </div>
    </header>

    <div class="summary-grid">
      {overall_card('Backend (pytest-cov)', backend_meta, './backend/index.html')}
      {overall_card('Frontend (Vitest v8)', frontend_meta, './frontend/index.html')}
    </div>

    {section('Backend coverage', 'Покрытие Python-кода (backend/src) по данным pytest-cov / coverage.py.', './backend/index.html', backend_metrics, backend_files, backend_meta, 'Python / Pytest')}
    {section('Frontend coverage', 'Покрытие frontend-кода (frontend/src) по данным Vitest (V8).', './frontend/index.html', frontend_metrics, frontend_files, frontend_meta, 'TypeScript / React / Vitest')}

    <div class="footer">
      Детальные отчёты: <a href="./backend/index.html">backend/html</a> · <a href="./frontend/index.html">frontend/html</a>
      · Артефакты: <code>report/backend/coverage.json</code>, <code>report/frontend/coverage-summary.json</code>
    </div>
  </div>
</body>
</html>"""


def main() -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(build_html(), encoding="utf-8")
    print(f"Coverage dashboard: {OUT_HTML}")


if __name__ == "__main__":
    main()
