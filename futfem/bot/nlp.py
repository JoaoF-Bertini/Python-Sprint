# futfem/bot/nlp.py
from __future__ import annotations
import re, unicodedata
from datetime import date, timedelta
from typing import Any, Dict, Iterable, List, Optional, Tuple

from futfem.core.dates import parse_data, semana_de
from futfem.bot.knowledge import TEAM_ALIASES as DEFAULT_ALIASES

def normalize(text: str) -> str:
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", t).strip().lower()

def resolve_team_alias(raw: str, known_teams: Iterable[str], aliases: Optional[Dict[str, str]] = None) -> Optional[str]:
    """Resolve um texto para nome canônico do time, usando aliases e fallback por substring."""
    aliases = aliases or DEFAULT_ALIASES
    n = normalize(raw)
    # 1) aliases explícitos
    if n in aliases:
        return aliases[n]
    # 2) fallback por substring em times do dataset
    nteams = {normalize(t): t for t in known_teams}
    if n in nteams:
        return nteams[n]
    for nn, canon in nteams.items():
        if n in nn or nn in n:
            return canon
    return None

def times_do_dataset(partidas: Iterable[Dict[str, Any]]) -> List[str]:
    s = set()
    for j in partidas:
        s.add(j["mandante"]); s.add(j["visitante"])
    return sorted(s)

def jogos_no_intervalo(partidas: Iterable[Dict[str, Any]], inicio: date, fim: date) -> List[Dict[str, Any]]:
    return [j for j in partidas if inicio <= parse_data(j["data"]) <= fim]

def semana_texto(referencia: Optional[date]) -> Tuple[date, date, str]:
    ref = referencia or date.today()
    ini, fim = semana_de(ref)
    return ini, fim, f"{ini:%d/%m}–{fim:%d/%m}"

def interpretar_data_palavra(p: str, referencia: Optional[date] = None) -> Optional[date]:
    ref = referencia or date.today()
    n = normalize(p)
    if "hoje" in n: return ref
    if "amanha" in n or "amanhã" in p.lower(): return ref + timedelta(days=1)
    if "ontem" in n: return ref - timedelta(days=1)
    m = re.search(r"\d{4}-\d{2}-\d{2}", p)
    if m:
        try: return date.fromisoformat(m.group(0))
        except ValueError: return None
    return None
