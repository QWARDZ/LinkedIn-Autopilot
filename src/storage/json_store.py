import json
from pathlib import Path
from typing import Any

from src.config import ROOT_DIR


def resolve_workspace_path(path_like: str | Path) -> Path:
    path = Path(path_like)
    if path.is_absolute():
        return path
    return ROOT_DIR / path


def read_json(path_like: str | Path, default: Any) -> Any:
    path = resolve_workspace_path(path_like)
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except Exception:
        return default


def write_json(path_like: str | Path, payload: Any, *, indent: int = 2, atomic: bool = True) -> None:
    path = resolve_workspace_path(path_like)
    path.parent.mkdir(parents=True, exist_ok=True)

    if not atomic:
        with path.open("w", encoding="utf-8") as file:
            json.dump(payload, file, indent=indent)
        return

    # Write to a temp file first so runtime state files are not left half-written on interruption.
    temp_path = path.with_suffix(path.suffix + ".tmp")
    with temp_path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, indent=indent)
    temp_path.replace(path)


def load_application_history(path_like: str | Path = "runtime/application_history.json") -> list[str]:
    raw = read_json(path_like, [])
    if isinstance(raw, dict):
        return list(raw.keys())
    if isinstance(raw, list):
        return [str(item) for item in raw]
    return []


def save_application_history(job_ids: list[str], path_like: str | Path = "runtime/application_history.json") -> None:
    write_json(path_like, job_ids, indent=2, atomic=True)


def load_daily_stats(path_like: str | Path = "runtime/daily_stats.json") -> dict[str, int]:
    raw = read_json(path_like, {})
    if not isinstance(raw, dict):
        return {}
    normalized: dict[str, int] = {}
    for day, count in raw.items():
        try:
            normalized[str(day)] = int(count)
        except Exception:
            normalized[str(day)] = 0
    return normalized


def save_daily_stats(stats: dict[str, int], path_like: str | Path = "runtime/daily_stats.json") -> None:
    write_json(path_like, stats, indent=2, atomic=False)


def load_job_queue(
    applied_jobs: list[str],
    path_like: str | Path = "runtime/job_queue.json",
) -> list[list[str]]:
    raw = read_json(path_like, [])
    if not isinstance(raw, list):
        return []

    queue: list[list[str]] = []
    for item in raw:
        if not isinstance(item, list) or len(item) != 2:
            continue
        url, job_id = str(item[0]), str(item[1])
        if job_id in applied_jobs:
            continue
        queue.append([url, job_id])
    return queue


def save_job_queue(job_queue: list[list[str]], path_like: str | Path = "runtime/job_queue.json") -> None:
    write_json(path_like, job_queue, indent=2, atomic=True)
