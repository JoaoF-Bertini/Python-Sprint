from __future__ import annotations
from typing import Any, Dict, List
import json
from pathlib import Path

def carregar_partidas_json(caminho: str | Path) -> List[Dict[str, Any]]:
    """
    Lê um arquivo JSON com uma lista de partidas.
    Se o arquivo não existir, informa também o diretório atual (CWD).
    """
    p = Path(caminho).expanduser()
    if not p.exists():
        from pathlib import Path as _P
        raise FileNotFoundError(f"Arquivo não encontrado: {p} (CWD: {_P.cwd()})")
    with p.open("r", encoding="utf-8") as f:
        return json.load(f)
