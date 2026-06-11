import datetime
import os

from src.models import SessionStats


def generate_html_report(stats: SessionStats, output_path: str = "runtime/session_report.html") -> str:
    elapsed = datetime.datetime.now() - stats.start_time
    elapsed_str = str(elapsed).split(".")[0]
    total = stats.applied + stats.skipped + stats.failed
    success_rate = round((stats.applied / max(stats.applied + stats.failed, 1)) * 100)
    report_date = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    rows = ""
    for record in stats.job_records:
        badge_map = {
            "applied": '<span class="badge applied">Applied</span>',
            "skipped": '<span class="badge skipped">Skipped</span>',
            "failed": '<span class="badge failed">Failed</span>',
        }
        badge = badge_map.get(record.status, '<span class="badge">Pending</span>')
        cover_letter_cell = (
            '<details><summary>View Cover Letter</summary>'
            f'<pre class="cl-pre">{record.cover_letter}</pre></details>'
            if record.cover_letter
            else '<span class="dim">-</span>'
        )
        rows += f"""
        <tr>
            <td><a href=\"{record.url}\" target=\"_blank\">{record.title}</a></td>
            <td>{record.company}</td>
            <td>{badge}</td>
            <td class=\"ts\">{record.timestamp}</td>
            <td>{cover_letter_cell}</td>
        </tr>"""

    html = f"""<!DOCTYPE html>
<html lang=\"en\">
<head>
<meta charset=\"UTF-8\">
<meta name=\"viewport\" content=\"width=device-width,initial-scale=1.0\">
<title>LinkedIn Autopilot - Session Report</title>
<link href=\"https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap\" rel=\"stylesheet\">
<style>
  *{{margin:0;padding:0;box-sizing:border-box}}
  body{{font-family:'Inter',sans-serif;background:#07071a;color:#e2e8f0;min-height:100vh;padding:2rem}}
  .hero{{text-align:center;padding:3rem 2rem;background:linear-gradient(135deg,#13133a 0%,#0d1b4b 50%,#13133a 100%);border-radius:20px;margin-bottom:2rem;border:1px solid rgba(99,102,241,.4)}}
  .hero h1{{font-size:2.4rem;font-weight:700;background:linear-gradient(135deg,#60a5fa,#a78bfa,#34d399);-webkit-background-clip:text;-webkit-text-fill-color:transparent;margin-bottom:.5rem}}
  .hero p{{color:#94a3b8}}
  .cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:1rem;margin-bottom:2rem}}
  .card{{background:linear-gradient(135deg,#1e1e3f,#151530);border-radius:14px;padding:1.5rem;border:1px solid rgba(255,255,255,.07);text-align:center;transition:transform .2s}}
  .card:hover{{transform:translateY(-3px)}}
  .card .val{{font-size:2.4rem;font-weight:700;line-height:1}}
  .card .lbl{{font-size:.8rem;color:#94a3b8;margin-top:.4rem}}
  .green .val{{color:#34d399}}.yellow .val{{color:#fbbf24}}.red .val{{color:#f87171}}.blue .val{{color:#60a5fa}}.purple .val{{color:#a78bfa}}
  .section-title{{font-size:1.15rem;font-weight:600;margin-bottom:1rem;padding-bottom:.5rem;border-bottom:2px solid rgba(99,102,241,.35)}}
  .tbl-wrap{{background:#0e0e28;border-radius:14px;border:1px solid rgba(255,255,255,.07);overflow:hidden;margin-bottom:2rem}}
  table{{width:100%;border-collapse:collapse}}
  th{{background:#15153a;padding:.9rem 1rem;text-align:left;font-size:.78rem;font-weight:600;color:#94a3b8;text-transform:uppercase;letter-spacing:.05em}}
  td{{padding:.8rem 1rem;border-top:1px solid rgba(255,255,255,.04);font-size:.85rem;vertical-align:top}}
  tr:hover td{{background:rgba(99,102,241,.06)}}
  a{{color:#60a5fa;text-decoration:none}}a:hover{{text-decoration:underline}}
  .badge{{display:inline-flex;align-items:center;gap:.25rem;padding:.2rem .7rem;border-radius:20px;font-size:.75rem;font-weight:600}}
  .badge.applied{{background:rgba(52,211,153,.15);color:#34d399}}
  .badge.skipped{{background:rgba(251,191,36,.15);color:#fbbf24}}
  .badge.failed{{background:rgba(248,113,113,.15);color:#f87171}}
  details summary{{cursor:pointer;color:#60a5fa;font-size:.8rem;user-select:none}}
  .cl-pre{{margin-top:.5rem;padding:.75rem;background:#07071a;border-radius:6px;white-space:pre-wrap;font-family:inherit;font-size:.78rem;color:#cbd5e1;max-width:480px;border:1px solid rgba(255,255,255,.06)}}
  .ts{{color:#64748b;font-size:.8rem}}
  .dim{{color:#475569}}
  footer{{text-align:center;color:#334155;font-size:.8rem;padding:2rem}}
</style>
</head>
<body>
<div class=\"hero\">
  <h1>LinkedIn Autopilot</h1>
  <p>Session Report - {report_date}</p>
</div>
<div class=\"cards\">
  <div class=\"card green\"><div class=\"val\">{stats.applied}</div><div class=\"lbl\">Applied</div></div>
  <div class=\"card yellow\"><div class=\"val\">{stats.skipped}</div><div class=\"lbl\">Skipped</div></div>
  <div class=\"card red\"><div class=\"val\">{stats.failed}</div><div class=\"lbl\">Failed</div></div>
  <div class=\"card blue\"><div class=\"val\">{success_rate}%</div><div class=\"lbl\">Success Rate</div></div>
  <div class=\"card purple\"><div class=\"val\" style=\"font-size:1.6rem\">{elapsed_str}</div><div class=\"lbl\">Duration</div></div>
</div>
<h2 class=\"section-title\">Job Applications ({total} total)</h2>
<div class=\"tbl-wrap\">
<table>
  <thead><tr><th>Job Title</th><th>Company</th><th>Status</th><th>Time</th><th>Cover Letter</th></tr></thead>
  <tbody>{rows}</tbody>
</table>
</div>
<footer>Generated by LinkedIn Autopilot - {report_date}</footer>
</body></html>"""

    # Create the report folder if needed so session export does not fail on first run.
    output_dir = os.path.dirname(os.path.abspath(output_path))
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as file:
        file.write(html)
    return os.path.abspath(output_path)
