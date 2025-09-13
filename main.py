from __future__ import annotations
import argparse
from pprint import pprint
from pathlib import Path
from datetime import date
import json  # NOVO

from futfem.data.loaders import carregar_partidas_json
from futfem.stats.metrics import (
    estatisticas_gerais,
    equipe_mais_vitorias_no_mes,
    jogadora_destaque_por_gols,
    serie_crescimento_mensal,
)
from futfem.reports.weekly import boletim_semana, boletim_semana_dados  # NOVO

def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Gerador de Estatísticas - Futebol Feminino")
    base = Path(__file__).resolve().parent
    default_json = base / "examples" / "partidas_exemplo.json"
    ap.add_argument("--arquivo", default=str(default_json), help=f"JSON de partidas (default: {default_json})")
    ap.add_argument("--ano", type=int)
    ap.add_argument("--mes", type=int)
    ap.add_argument("--inicio")
    ap.add_argument("--fim")
    ap.add_argument("--boletim", action="store_true", help="Exibe o boletim semanal (texto)")
    ap.add_argument("--boletim-json", action="store_true", help="Exibe o boletim semanal em JSON")  # NOVO
    ap.add_argument("--ref", help="Data de referência da semana (YYYY-MM-DD)")
    return ap.parse_args()

def main() -> None:
    args = parse_args()

    base = Path(__file__).resolve().parent
    json_path = Path(args.arquivo)
    if not json_path.is_absolute():
        json_path = (base / json_path).resolve()

    print(f"Lendo arquivo: {json_path}")
    partidas = carregar_partidas_json(json_path)

    print("== Estatísticas gerais ==")
    pprint(estatisticas_gerais(partidas), sort_dicts=False)

    if args.ano and args.mes:
        print(f"\n== Mais vitórias em {args.mes:02d}/{args.ano} ==")
        pprint(equipe_mais_vitorias_no_mes(partidas, args.ano, args.mes))

    if args.inicio and args.fim:
        print(f"\n== Artilheira entre {args.inicio} e {args.fim} ==")
        pprint(jogadora_destaque_por_gols(partidas, args.inicio, args.fim))

    print("\n== Série de crescimento mensal ==")
    pprint(serie_crescimento_mensal(partidas))

    # --- Boletim semanal ---
    ref = date.fromisoformat(args.ref) if args.ref else None
    if args.boletim:  # texto
        print("\n== Boletim semanal (texto) ==")
        print(boletim_semana(partidas, referencia=ref))
    if args.boletim_json:  # NOVO
        print("\n== Boletim semanal (JSON) ==")
        dados = boletim_semana_dados(partidas, referencia=ref)
        print(json.dumps(dados, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()

