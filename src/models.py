import datetime
import re
from dataclasses import dataclass, field
from typing import List


@dataclass
class JobRecord:
    job_id: str
    url: str
    title: str = "Unknown"
    company: str = "Unknown"
    status: str = "pending"
    cover_letter: str = ""
    timestamp: str = ""


@dataclass
class SessionStats:
    applied: int = 0
    skipped: int = 0
    failed: int = 0
    total_queued: int = 0
    current_job_title: str = ""
    current_job_url: str = ""
    activity_log: List[str] = field(default_factory=list)
    job_records: List[JobRecord] = field(default_factory=list)
    start_time: datetime.datetime = field(default_factory=datetime.datetime.now)

    def log(self, message: str) -> None:
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        clean = message.replace("\r", "").replace("\n", " ").strip()
        clean = re.sub(r"\s+", " ", clean)

        level = "INFO"
        prefix_map = {
            "[SENT]": "APPLIED",
            "[FAIL]": "ERROR",
            "[WARN]": "WARN",
            "[SKIP]": "SKIP",
            "[STOP]": "STOP",
            "[OK]": "INFO",
        }
        for marker, marker_level in prefix_map.items():
            if clean.startswith(marker):
                level = marker_level
                clean = clean[len(marker) :].strip(" :-")
                break

        clean = re.sub(r"[^\x00-\x7F]+", "", clean).strip()
        if len(clean) > 110:
            clean = clean[:107] + "..."

        entry = f"[{ts}] {level:<7} | {clean}"
        self.activity_log.append(entry)
        if len(self.activity_log) > 200:
            self.activity_log.pop(0)
