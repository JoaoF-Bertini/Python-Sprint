from __future__ import annotations
from typing import Any, Dict, Iterable, List
from datetime import date
from futfem.core.dates import parse_data

def jogos_no_intervalo(partidas: Iterable[Dict[str, Any]], inicio: date, fim: date) -> List[Dict[str, Any]]:
    """Filtra partidas cuja data esteja entre início e fim (inclusive)."""
    return [j for j in partidas if inicio <= parse_data(j["data"]) <= fim]
