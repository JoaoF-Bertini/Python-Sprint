from __future__ import annotations
from collections import Counter, defaultdict
from typing import Any, Dict, Iterable, List, Optional, Tuple
from futfem.core.dates import parse_data

# ---------- Funções base ----------
def vencedor(jogo: Dict[str, Any]) -> Optional[str]:
    """Retorna o vencedor da partida ou None em caso de empate."""
    gm = jogo.get("gols_mandante", 0)
    gv = jogo.get("gols_visitante", 0)
    if gm > gv:
        return jogo["mandante"]
    if gv > gm:
        return jogo["visitante"]
    return None

def vitorias_por_time(partidas: Iterable[Dict[str, Any]]) -> Counter:
    """Conta vitórias por time."""
    c = Counter()
    for j in partidas:
        v = vencedor(j)
        if v:
            c[v] += 1
    return c

def gols_por_jogadora(partidas: Iterable[Dict[str, Any]]) -> Counter:
    """
    Soma gols por jogadora. Espera 'gols' em cada jogo:
    [{'jogadora': 'Nome', 'time': 'Time', 'minuto': 12}, ...]
    """
    c = Counter()
    for j in partidas:
        for g in j.get("gols", []):
            c[g["jogadora"]] += 1
    return c

def partidas_por_mes(partidas: Iterable[Dict[str, Any]]) -> Dict[Tuple[int, int], List[Dict[str, Any]]]:
    """Agrupa partidas por (ano, mês)."""
    grupos: Dict[Tuple[int, int], List[Dict[str, Any]]] = defaultdict(list)
    for j in partidas:
        d = parse_data(j["data"])
        grupos[(d.year, d.month)].append(j)
    return dict(grupos)

# ---------- Métricas ----------
def equipe_mais_vitorias_no_mes(partidas: List[Dict[str, Any]], ano: int, mes: int
                                ) -> List[Tuple[str, int]]:
    """Lista (time, vitórias) empatados no topo em {mes}/{ano}."""
    do_mes = [j for j in partidas if (d:=parse_data(j["data"])).year == ano and d.month == mes]
    contagem = vitorias_por_time(do_mes)
    if not contagem:
        return []
    topo = max(contagem.values())
    return [(t, v) for t, v in contagem.items() if v == topo]

def jogadora_destaque_por_gols(partidas: List[Dict[str, Any]],
                               inicio: Optional[str] = None, fim: Optional[str] = None
                               ) -> List[Tuple[str, int]]:
    """
    Top artilheira(s) no intervalo [inicio, fim] (strings 'YYYY-MM-DD').
    Se não informado, considera todas as partidas.
    """
    if inicio and fim:
        di, df = parse_data(inicio), parse_data(fim)
        partidas = [j for j in partidas if di <= parse_data(j["data"]) <= df]
    contagem = gols_por_jogadora(partidas)
    if not contagem:
        return []
    topo = max(contagem.values())
    return [(j, g) for j, g in contagem.items() if g == topo]

def serie_crescimento_mensal(partidas: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Retorna série mensal com quantidade e crescimento % vs mês anterior.
    growth = ((atual - anterior) / anterior) * 100  (None se anterior==0 ou primeiro mês).
    """
    grupos = partidas_por_mes(partidas)
    chaves = sorted(grupos.keys())
    serie: List[Dict[str, Any]] = []
    anterior = None
    for (ano, mes) in chaves:
        qtd = len(grupos[(ano, mes)])
        if anterior in (None, 0):
            crescimento = None
        else:
            crescimento = round(((qtd - anterior) / anterior) * 100, 2)
        serie.append({"periodo": f"{ano}-{mes:02d}", "qtd": qtd, "crescimento_pct": crescimento})
        anterior = qtd
    return serie

def estatisticas_gerais(partidas: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Pacote para dashboard: total, ranking de vitórias e série de crescimento."""
    total = len(partidas)
    ranking_vit = vitorias_por_time(partidas).most_common()
    serie = serie_crescimento_mensal(partidas)
    ultimo = serie[-1]["crescimento_pct"] if serie else None
    return {
        "total_partidas": total,
        "ranking_vitorias": ranking_vit,
        "crescimento_ultimo_mes_pct": ultimo,
        "serie_mensal": serie,
    }
