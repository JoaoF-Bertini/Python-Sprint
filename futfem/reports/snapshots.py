from __future__ import annotations
from datetime import date
from pathlib import Path
from typing import Any, Dict, Literal, Tuple

from futfem.core.dates import semana_de
from futfem.reports.weekly import boletim_semana, boletim_semana_dados
from futfem.data.store import save_json_atomic, save_text_atomic

def _paths_para_semana(base_dir: Path, referencia: date) -> Tuple[date, date, Path, Path]:
    ini, fim = semana_de(referencia)
    base_dir.mkdir(parents=True, exist_ok=True)
    base = base_dir / ini.isoformat()  # ex.: 2025-03-10.json / .txt
    return ini, fim, base.with_suffix(".json"), base.with_suffix(".txt")

def salvar_snapshot(partidas: list[dict[str, Any]], base_dir: Path, referencia: date,
                    formato: Literal["json", "text", "both"] = "both") -> Dict[str, Any]:
    ini, fim, json_path, txt_path = _paths_para_semana(base_dir, referencia)
    out: Dict[str, Any] = {
        "periodo": {"inicio": ini.isoformat(), "fim": fim.isoformat()},
        "json": None,
        "texto": None,
    }
    if formato in ("json", "both"):
        dados = boletim_semana_dados(partidas, referencia=referencia)
        save_json_atomic(json_path, dados)
        out["json"] = str(json_path)
    if formato in ("text", "both"):
        texto = boletim_semana(partidas, referencia=referencia)
        save_text_atomic(txt_path, texto)
        out["texto"] = str(txt_path)
    return out
