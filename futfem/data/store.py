from __future__ import annotations
from pathlib import Path
from typing import Any, List, Dict
import json, os

def save_json_atomic(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)

# 👇 NOVO: salvar texto de forma atômica (para .txt do boletim)
def save_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)

def load_json_or_empty(path: Path) -> Any:
    if path.exists():
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    return []

def upsert_partidas_json(path: Path, novas: List[Dict[str, Any]]) -> dict:
    """
    Upsert por chave natural (data, mandante, visitante).
    Retorna contagem de added/updated/total.
    """
    atual = load_json_or_empty(path)
    index: dict[tuple, int] = {}
    for i, j in enumerate(atual):
        chave = (
            j["data"],
            j["mandante"].strip().lower(),
            j["visitante"].strip().lower(),
        )
        index[chave] = i

    added = updated = 0
    for j in novas:
        chave = (
            j["data"],
            j["mandante"].strip().lower(),
            j["visitante"].strip().lower(),
        )
        if chave in index:
            atual[index[chave]] = j
            updated += 1
        else:
            atual.append(j)
            index[chave] = len(atual) - 1
            added += 1

    save_json_atomic(path, atual)
    return {"added": added, "updated": updated, "total": len(atual)}

