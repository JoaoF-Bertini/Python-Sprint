# futfem/bot/logs.py
from __future__ import annotations
from pathlib import Path
from typing import Any, Dict
from datetime import datetime
import json

def append_jsonl(path: Path, record: Dict[str, Any]) -> None:
    """Acrescenta uma linha JSON (UTF-8) em path, criando a pasta se preciso."""
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {"ts": datetime.utcnow().isoformat(timespec="seconds") + "Z", **record}
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
