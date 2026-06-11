import datetime

from rich.layout import Layout
from rich.panel import Panel
from rich.table import Table

from src.models import SessionStats


class DashboardManager:
    def __init__(self, stats: SessionStats, max_applications: int):
        self.stats = stats
        self.max_applications = max_applications

    def make_layout(self) -> Layout:
        layout = Layout()
        layout.split_column(
            Layout(name="header", size=3),
            Layout(name="body", ratio=1),
            Layout(name="footer", size=4),
        )
        layout["body"].split_row(
            Layout(name="stats", ratio=1),
            Layout(name="log", ratio=2),
        )
        return layout

    def _elapsed(self) -> str:
        delta = datetime.datetime.now() - self.stats.start_time
        total = int(delta.total_seconds())
        h, rem = divmod(total, 3600)
        m, s = divmod(rem, 60)
        return f"{h:02d}:{m:02d}:{s:02d}"

    def make_header(self) -> Panel:
        grid = Table.grid(expand=True)
        grid.add_column(justify="left")
        grid.add_column(justify="center", ratio=1)
        grid.add_column(justify="right")
        live_badge = "[bold white on #6366f1]  LIVE  [/bold white on #6366f1]"
        grid.add_row(
            f"[bold #a5b4fc]LINKEDIN AUTOPILOT[/bold #a5b4fc]  {live_badge}",
            "[dim #94a3b8]Automated Job Application Engine[/dim #94a3b8]",
            f"[dim #64748b]elapsed [/dim #64748b][bold #e2e8f0]{self._elapsed()}[/bold #e2e8f0]",
        )
        return Panel(grid, border_style="#4f46e5")

    def make_stats_panel(self) -> Panel:
        pct = min(self.stats.applied / max(self.max_applications, 1), 1.0)
        done = int(pct * 18)
        bar = f"[green]{'#' * done}[/green][grey23]{'-' * (18 - done)}[/grey23]"

        def _row(color: str, label: str, value: int) -> None:
            table.add_row(
                f"[bold {color}]{label}[/bold {color}]",
                f"[bold {color}]{value}[/bold {color}]",
            )

        table = Table.grid(padding=(0, 3))
        table.add_column(min_width=10)
        table.add_column(justify="right", min_width=4)

        _row("#22c55e", "APPLIED", self.stats.applied)
        _row("#f59e0b", "SKIPPED", self.stats.skipped)
        _row("#ef4444", "FAILED", self.stats.failed)
        _row("#60a5fa", "QUEUED", self.stats.total_queued)
        table.add_row("", "")
        table.add_row(
            "[#cbd5e1]Daily quota[/#cbd5e1]",
            f"[bold #e2e8f0]{self.stats.applied}[/bold #e2e8f0][#64748b]/{self.max_applications}[/#64748b]",
        )
        table.add_row("", "")
        table.add_row(bar, "")
        return Panel(
            table,
            title="[bold #22d3ee] SESSION [/bold #22d3ee]",
            border_style="#1e3a5f",
        )

    def make_log_panel(self) -> Panel:
        visible = self.stats.activity_log[-22:]
        content = "\n".join(visible) if visible else "Waiting for activity..."
        return Panel(
            content,
            title=" ACTIVITY LOG ",
            border_style="#312e81",
        )

    def make_footer(self) -> Panel:
        from rich.text import Text

        if self.stats.current_job_title:
            body = Text(no_wrap=True, overflow="ellipsis")
            body.append(self.stats.current_job_title + "\n", style="bold #e2e8f0")
            body.append(self.stats.current_job_url, style="#38bdf8")
        else:
            body = Text("Initializing...", style="dim #475569", no_wrap=True, overflow="ellipsis")
        return Panel(
            body,
            title="[bold #fbbf24] PROCESSING [/bold #fbbf24]",
            border_style="#78350f",
        )

    def refresh(self, layout: Layout) -> None:
        layout["header"].update(self.make_header())
        layout["stats"].update(self.make_stats_panel())
        layout["log"].update(self.make_log_panel())
        layout["footer"].update(self.make_footer())
