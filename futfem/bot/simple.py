# futfem/bot/simple.py
from __future__ import annotations
import re
from datetime import date
from typing import Any, Dict, Iterable, List, Optional, Tuple

from futfem.core.dates import parse_data, semana_de
from futfem.core.filters import jogos_no_intervalo as _jogos_intervalo_core
from futfem.stats.metrics import vitorias_por_time, gols_por_jogadora
from futfem.reports.weekly import boletim_semana, boletim_semana_dados
from futfem.bot.nlp import resolve_team_alias, times_do_dataset, interpretar_data_palavra, normalize

# ---------- helpers de formatação ----------
def _match_obj(j: Dict[str, Any]) -> Dict[str, Any]:
    d = parse_data(j["data"])
    return {
        "date_iso": d.isoformat(),
        "date_br": f"{d:%d/%m/%Y}",
        "home": j["mandante"],
        "away": j["visitante"],
        "score": (
            f"{j.get('gols_mandante', 0)}-{j.get('gols_visitante', 0)}"
            if "gols_mandante" in j and "gols_visitante" in j else None
        ),
    }

def _proximo_jogos(partidas: Iterable[Dict[str, Any]], time: str, a_partir: Optional[date] = None, n: int = 1) -> List[Dict[str, Any]]:
    a_partir = a_partir or date.today()
    futuros = [j for j in partidas if parse_data(j["data"]) > a_partir and time.lower() in (j["mandante"].lower(), j["visitante"].lower())]
    futuros.sort(key=lambda j: j["data"])
    return futuros[:max(1, n)]

def _jogos_da_semana(partidas: List[Dict[str, Any]], referencia: Optional[date]) -> List[Dict[str, Any]]:
    ref = referencia or date.today()
    ini, fim = semana_de(ref)
    return _jogos_intervalo_core(partidas, ini, fim)

def _artilheiras_intervalo(partidas: List[Dict[str, Any]], di: date, df: date) -> List[Tuple[str, int]]:
    subset = _jogos_intervalo_core(partidas, di, df)
    cont = gols_por_jogadora(subset)
    if not cont: return []
    topo = max(cont.values())
    return [(n, g) for n, g in cont.items() if g == topo]

def _ranking(partidas: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    c = vitorias_por_time(partidas).most_common()
    return [{"team": t, "wins": v} for t, v in c]

# ---------- resposta canônica ----------
def _resp(intent: str, text: str, data: Optional[Dict[str, Any]] = None, debug_meta: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    out: Dict[str, Any] = {"intent": intent, "text": text}
    if data is not None:
        out["data"] = data
    if debug_meta is not None:
        out["debug"] = debug_meta
    return out

# ---------- roteador principal ----------
def responder(pergunta: str, partidas: List[Dict[str, Any]], referencia: Optional[date] = None,
             n: int = 1, debug: bool = False, aliases: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """
    Retorna SEMPRE um dicionário estruturado:
    {
      "intent": "...",
      "text": "resumo em PT-BR",
      "data": {...},   # estrutura para o frontend
      "debug": {...}   # opcional, quando debug=True
    }
    """
    raw = pergunta.strip()
    p = normalize(raw)
    meta = {"intent": None, "entities": {}, "raw": raw}

    dataset_times = times_do_dataset(partidas)

    # -------- intent: próximos jogos / agenda --------
    m = re.search(r"proxim(?:o|os)?(?:\s+(\d+))?\s+jogos?\s+do\s+(.+)", p)
    if not m:
        m_ag = re.search(r"agenda\s+do\s+(.+)", p)
        if m_ag:
            nn = max(1, n or 3)
            team = resolve_team_alias(m_ag.group(1), dataset_times, aliases)
            meta["intent"] = "PROXIMOS_JOGOS"; meta["entities"] = {"team": team, "n": nn}
            if not team:
                return _resp("PROXIMOS_JOGOS", "Qual time? Tente: 'agenda do Corinthians Feminino'.", debug_meta=meta if debug else None)
            jogos = _proximo_jogos(partidas, team, referencia, nn)
            data = {"team": team, "matches": [_match_obj(j) for j in jogos]}
            text = f"Agenda do {team} — " + ("sem jogos futuros." if not jogos else "; ".join(f"{m['date_br']}: {m['home']} vs {m['away']}" for m in data["matches"]) + ".")
            return _resp("PROXIMOS_JOGOS", text, data, meta if debug else None)
        jm = re.search(r"jogos\s+do\s+(.+)", p)
        if jm:
            nn = max(1, n or 3)
            team = resolve_team_alias(jm.group(1), dataset_times, aliases)
            meta["intent"] = "PROXIMOS_JOGOS"; meta["entities"] = {"team": team, "n": nn}
            if not team:
                return _resp("PROXIMOS_JOGOS", "Qual time? Tente: 'jogos do Palmeiras Feminino'.", debug_meta=meta if debug else None)
            jogos = _proximo_jogos(partidas, team, referencia, nn)
            data = {"team": team, "matches": [_match_obj(j) for j in jogos]}
            text = f"Agenda do {team} — " + ("sem jogos futuros." if not jogos else "; ".join(f"{m['date_br']}: {m['home']} vs {m['away']}" for m in data["matches"]) + ".")
            return _resp("PROXIMOS_JOGOS", text, data, meta if debug else None)

    if m:
        nn = int(m.group(1)) if m.group(1) else max(1, n or 1)
        team = resolve_team_alias(m.group(2).strip(" ?!."), dataset_times, aliases)
        meta["intent"] = "PROXIMOS_JOGOS"; meta["entities"] = {"team": team, "n": nn}
        if not team:
            return _resp("PROXIMOS_JOGOS", "Não reconheci o time. Tente: 'próximo jogo do Corinthians Feminino'.", debug_meta=meta if debug else None)
        jogos = _proximo_jogos(partidas, team, referencia, nn)
        data = {"team": team, "matches": [_match_obj(j) for j in jogos]}
        if not jogos:
            text = f"Não encontrei próximos jogos para {team}."
        elif nn == 1:
            m0 = data["matches"][0]
            adv = m0["away"] if m0["home"].lower() == team.lower() else m0["home"]
            text = f"O próximo jogo do {team} é em {m0['date_br']} contra o {adv}."
        else:
            lista = "; ".join(f"{m['date_br']}: {m['home']} vs {m['away']}" for m in data["matches"])
            text = f"Próximos {len(data['matches'])} jogos do {team}: {lista}."
        return _resp("PROXIMOS_JOGOS", text, data, meta if debug else None)

    # -------- intent: ranking --------
    if any(k in p for k in ["topo do ranking","lidera o ranking","quem lidera","lider do ranking","líder do ranking"]):
        meta["intent"] = "RANKING"
        ranking = _ranking(partidas)
        if not ranking:
            return _resp("RANKING", "Ainda não há partidas suficientes para um ranking.", {"ranking": []}, meta if debug else None)
        topo = ranking[0]["wins"]
        leaders = [r for r in ranking if r["wins"] == topo]
        if len(leaders) == 1:
            text = f"{leaders[0]['team']} lidera o ranking com {topo} vitórias."
        else:
            nomes = ", ".join(r["team"] for r in leaders)
            text = f"Há empate na liderança entre: {nomes} ({topo} vitórias)."
        return _resp("RANKING", text, {"leaders": leaders, "ranking": ranking}, meta if debug else None)

    # -------- intent: boletim --------
    m2 = re.search(r"boletim( da semana)?( de (\d{4}-\d{2}-\d{2}))?", p)
    if m2:
        meta["intent"] = "BOLETIM_SEMANA"
        ref = None
        if m2.group(3):
            try: ref = date.fromisoformat(m2.group(3))
            except ValueError: ref = None
        text = boletim_semana(partidas, referencia=ref or referencia)
        dados = boletim_semana_dados(partidas, referencia=ref or referencia)
        return _resp("BOLETIM_SEMANA", text, {"boletim": dados}, meta if debug else None)

    # -------- intent: jogos da semana --------
    if "jogos desta semana" in p or "jogos da semana" in p:
        meta["intent"] = "JOGOS_SEMANA"
        base = interpretar_data_palavra(raw, referencia)
        jogos = _jogos_da_semana(partidas, base)
        data = {"matches": [_match_obj(j) for j in jogos]}
        text = "Não há partidas nesta semana." if not jogos else "Jogos desta semana: " + "; ".join(
            f"{m['date_br']}: {m['home']} vs {m['away']}" for m in data["matches"]
        ) + "."
        return _resp("JOGOS_SEMANA", text, data, meta if debug else None)

    # -------- intent: artilheira --------
    if "artilheira" in p:
        meta["intent"] = "ARTILHEIRA"
        m3 = re.search(r"artilheira de (\d{4}-\d{2}-\d{2}) a (\d{4}-\d{2}-\d{2})", p)
        if m3:
            di, df = date.fromisoformat(m3.group(1)), date.fromisoformat(m3.group(2))
        else:
            ref = interpretar_data_palavra(raw, referencia) or (referencia or date.today())
            di, df = semana_de(ref)
        top = _artilheiras_intervalo(partidas, di, df)
        data = {"period": {"inicio": di.isoformat(), "fim": df.isoformat()}, "top_scorers": [{"player": n, "goals": g} for n, g in top]}
        if not top:
            text = "Sem gols no período."
        else:
            nomes = ", ".join(n for n, _ in top); gols = top[0][1]
            text = f"Artilharia do período {di:%d/%m}–{df:%d/%m}: {nomes} ({gols} gol{'s' if gols!=1 else ''})."
        return _resp("ARTILHEIRA", text, data, meta if debug else None)

    # -------- fallback --------
    meta["intent"] = "AJUDA"
    text = ("Posso responder sobre próximos jogos ('próximos 3 jogos do Palmeiras'), agenda ('agenda do Santos'), "
            "liderança do ranking, boletim da semana ('boletim da semana de YYYY-MM-DD'), "
            "jogos da semana e artilheira do período.")
    return _resp("AJUDA", text, None, meta if debug else None)
