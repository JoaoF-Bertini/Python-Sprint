from __future__ import annotations
from typing import Any, Dict, List, Optional, Tuple
from datetime import date
from collections import Counter

from futfem.core.dates import parse_data, semana_de
from futfem.core.filters import jogos_no_intervalo
from futfem.stats.metrics import vitorias_por_time, gols_por_jogadora

def _formatar_lista(nomes: List[str]) -> str:
    if not nomes:
        return "—"
    if len(nomes) == 1:
        return nomes[0]
    return ", ".join(nomes[:-1]) + f" e {nomes[-1]}"

def _jogo_destaque(semana: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Escolhe o jogo da semana: maior soma de gols; em empate, maior saldo; depois mais recente."""
    if not semana:
        return None
    def chave(j: Dict[str, Any]) -> Tuple[int, int, date]:
        gm, gv = j.get("gols_mandante", 0), j.get("gols_visitante", 0)
        soma = gm + gv
        saldo = abs(gm - gv)
        d = parse_data(j["data"])
        return (soma, saldo, d)  # ordenaremos reverso
    jogo = sorted(semana, key=chave, reverse=True)[0]
    return {
        "data": parse_data(jogo["data"]).isoformat(),
        "mandante": jogo["mandante"],
        "visitante": jogo["visitante"],
        "placar": f'{jogo.get("gols_mandante", 0)}-{jogo.get("gols_visitante", 0)}',
        "gols_total": jogo.get("gols_mandante", 0) + jogo.get("gols_visitante", 0),
    }

def boletim_semana_dados(partidas: List[Dict[str, Any]], referencia: Optional[date] = None) -> Dict[str, Any]:
    """
    Retorna um dicionário estruturado com os destaques da semana.
    - referencia: data dentro da semana desejada (default: hoje)
    """
    ref = referencia or date.today()
    ini, fim = semana_de(ref)

    semana = jogos_no_intervalo(partidas, ini, fim)

    # Estreias (campo opcional 'estreias' por jogo)
    estreias = set()
    for j in semana:
        for nome in j.get("estreias", []) or []:
            estreias.add(nome)

    # Ranking até o fim da semana
    ate_fim = [j for j in partidas if parse_data(j["data"]) <= fim]
    ranking = vitorias_por_time(ate_fim).most_common()
    lideres, vit = [], 0
    if ranking:
        vit = ranking[0][1]
        topo = [t for t, v in ranking if v == vit]
        lideres = topo

    # Artilheiras da semana
    cont_gols_semana: Counter = gols_por_jogadora(semana)
    artilheiras: List[Dict[str, Any]] = []
    if cont_gols_semana:
        topo_g = max(cont_gols_semana.values())
        artilheiras = [{"nome": n, "gols": topo_g} for n, g in cont_gols_semana.items() if g == topo_g]

    return {
        "periodo": {"inicio": ini.isoformat(), "fim": fim.isoformat()},
        "qtd_partidas": len(semana),
        "estreias": sorted(estreias),
        "lideres_ranking": lideres,         # pode ter empate
        "lideres_vitorias": vit,            # vitórias dos líderes
        "artilheiras": artilheiras,         # lista de {nome, gols}
        "jogo_destaque": _jogo_destaque(semana),
    }

def boletim_semana(partidas: List[Dict[str, Any]], referencia: Optional[date] = None) -> str:
    """Gera um texto curto de boletim semanal em PT-BR."""
    d = boletim_semana_dados(partidas, referencia)
    ini, fim = d["periodo"]["inicio"], d["periodo"]["fim"]

    # Frases dinâmicas
    n_part = d["qtd_partidas"]
    trecho_partidas = f"{n_part} partida" if n_part == 1 else f"{n_part} partidas"

    n_est = len(d["estreias"])
    trecho_estreias = ""
    if n_est > 0:
        trecho_estreias = f", {n_est} jogadora{'s' if n_est>1 else ''} estrearam ({_formatar_lista(d['estreias'])})"

    trecho_lider = ""
    if d["lideres_ranking"]:
        nomes = _formatar_lista(d["lideres_ranking"])
        trecho_lider = f" e {nomes} lidera{'m' if len(d['lideres_ranking'])>1 else ''} o ranking ({d['lideres_vitorias']} vitória{'s' if d['lideres_vitorias']!=1 else ''})."
    else:
        trecho_lider = "."

    trecho_art = ""
    if d["artilheiras"]:
        nomes = _formatar_lista([x["nome"] for x in d["artilheiras"]])
        gols = d["artilheiras"][0]["gols"]
        trecho_art = f" Artilharia da semana: {nomes} ({gols} gol{'s' if gols!=1 else ''})."

    trecho_jogo = ""
    if d["jogo_destaque"]:
        jd = d["jogo_destaque"]
        trecho_jogo = f" Jogo da semana: {jd['mandante']} {jd['placar']} {jd['visitante']}."

    return (
        f"Nesta semana ({date.fromisoformat(ini):%d/%m}–{date.fromisoformat(fim):%d/%m}) "
        f"tivemos {trecho_partidas}{trecho_estreias}{trecho_lider}{trecho_art}{trecho_jogo}"
    )
