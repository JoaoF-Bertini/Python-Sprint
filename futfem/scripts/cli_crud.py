# futfem/scripts/cli_crud.py
from __future__ import annotations
import argparse
from pathlib import Path
from typing import Any, Dict, List, Optional

from futfem.data.loaders import carregar_partidas_json
from futfem.data.store import save_json_atomic
from futfem.models.schemas import Partida
from futfem.core.dates import parse_data

# --------------------------
# Configuração de caminhos
# --------------------------
# Este arquivo está em futfem/scripts/ -> raiz = 2 níveis acima
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
DATA_JSON = DATA_DIR / "partidas.json"

def _resolve_arquivo(arquivo: Optional[str]) -> Path:
    p = Path(arquivo) if arquivo else DATA_JSON
    if not p.is_absolute():
        p = (PROJECT_ROOT / p).resolve()
    return p

# --------------------------
# Helpers
# --------------------------
def _natural_key(j: Dict[str, Any]) -> tuple:
    return (
        j["data"],
        j["mandante"].strip().lower(),
        j["visitante"].strip().lower(),
    )

def _load_list(path: Path) -> List[Dict[str, Any]]:
    try:
        return carregar_partidas_json(path)
    except FileNotFoundError as e:
        print(f"[ERRO] {e}")
        raise SystemExit(1)
    except Exception as e:
        print(f"[ERRO] Falha ao ler/parsear JSON: {e}")
        raise SystemExit(1)

def _save_list(path: Path, itens: List[Dict[str, Any]]) -> None:
    try:
        save_json_atomic(path, itens)
    except Exception as e:
        print(f"[ERRO] Falha ao salvar JSON: {e}")
        raise SystemExit(1)

def _filter_list(
    itens: List[Dict[str, Any]],
    time: Optional[str],
    inicio: Optional[str],
    fim: Optional[str],
) -> List[Dict[str, Any]]:
    out = itens
    if time:
        t = time.strip().lower()
        out = [j for j in out if t in (j["mandante"].strip().lower(), j["visitante"].strip().lower())]
    if inicio:
        di = parse_data(inicio)
        out = [j for j in out if parse_data(j["data"]) >= di]
    if fim:
        df = parse_data(fim)
        out = [j for j in out if parse_data(j["data"]) <= df]
    out.sort(key=lambda j: parse_data(j["data"]))
    return out

# --------------------------
# Operações CRUD
# --------------------------
def op_list(args: argparse.Namespace) -> None:
    path = _resolve_arquivo(args.arquivo)
    itens = _load_list(path)
    filtrados = _filter_list(itens, args.time, args.inicio, args.fim)
    if not filtrados:
        print("Nenhuma partida encontrada com os filtros informados.")
        return
    for j in filtrados:
        d = parse_data(j["data"]).strftime("%d/%m/%Y")
        gm = j.get("gols_mandante", 0); gv = j.get("gols_visitante", 0)
        placar = f"{gm}-{gv}" if ("gols_mandante" in j and "gols_visitante" in j) else "—"
        print(f"{d}: {j['mandante']} vs {j['visitante']}  [{placar}]")

def op_add(args: argparse.Namespace) -> None:
    path = _resolve_arquivo(args.arquivo)
    itens = _load_list(path)

    payload = {
        "data": args.data,
        "mandante": args.mandante,
        "visitante": args.visitante,
        "gols_mandante": args.gols_mandante,
        "gols_visitante": args.gols_visitante,
        "gols": [],
        "estreias": list(args.estreias or []),
    }
    try:
        p = Partida(**payload)  # valida com Pydantic
    except Exception as e:
        print(f"[ERRO] Dados inválidos: {e}")
        raise SystemExit(1)

    mapa = { _natural_key(j): i for i, j in enumerate(itens) }
    k = _natural_key(p.model_dump(mode="json"))
    if k in mapa:
        itens[mapa[k]] = p.model_dump(mode="json")
        print("Atualizado (upsert) com sucesso.")
    else:
        itens.append(p.model_dump(mode="json"))
        print("Inserido com sucesso.")
    _save_list(path, itens)

def op_update(args: argparse.Namespace) -> None:
    op_add(args)  # mesmo comportamento (upsert)

def op_delete(args: argparse.Namespace) -> None:
    path = _resolve_arquivo(args.arquivo)
    itens = _load_list(path)
    chave = (args.data, args.mandante.strip().lower(), args.visitante.strip().lower())
    novo = [j for j in itens if _natural_key(j) != chave]
    if len(novo) == len(itens):
        print("Nenhum registro removido (partida não encontrada).")
        return
    _save_list(path, novo)
    print("Removido com sucesso.")

def op_validate(args: argparse.Namespace) -> None:
    path = _resolve_arquivo(args.arquivo)
    itens = _load_list(path)
    ok = 0; erros = 0
    for idx, j in enumerate(itens):
        try:
            Partida(**j)
            ok += 1
        except Exception as e:
            erros += 1
            print(f"[ERRO] item #{idx}: {e}")
    print(f"Validação concluída: OK={ok}, ERROS={erros}")

# --------------------------
# CLI
# --------------------------
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="futfem-crud",
        description="CRUD em data/partidas.json (linha de comando)"
    )
    ap.add_argument("--arquivo", help="Caminho do JSON (default: data/partidas.json)")
    sp = ap.add_subparsers(dest="cmd", required=True)

    p_list = sp.add_parser("list", help="Listar partidas (com filtros opcionais)")
    p_list.add_argument("--time", help="Filtrar por time (mandante ou visitante)")
    p_list.add_argument("--inicio", help="Filtrar a partir de data YYYY-MM-DD")
    p_list.add_argument("--fim", help="Filtrar até data YYYY-MM-DD")
    p_list.set_defaults(func=op_list)

    p_add = sp.add_parser("add", help="Inserir/atualizar (upsert) uma partida")
    p_add.add_argument("--data", required=True, help="YYYY-MM-DD")
    p_add.add_argument("--mandante", required=True)
    p_add.add_argument("--visitante", required=True)
    p_add.add_argument("--gols-mandante", type=int, default=0)
    p_add.add_argument("--gols-visitante", type=int, default=0)
    p_add.add_argument("--estreias", nargs="*", help="Lista de jogadoras estreantes")
    p_add.set_defaults(func=op_add)

    p_upd = sp.add_parser("update", help="Atualizar (mesma assinatura do add)")
    p_upd.add_argument("--data", required=True, help="YYYY-MM-DD")
    p_upd.add_argument("--mandante", required=True)
    p_upd.add_argument("--visitante", required=True)
    p_upd.add_argument("--gols-mandante", type=int, default=0)
    p_upd.add_argument("--gols-visitante", type=int, default=0)
    p_upd.add_argument("--estreias", nargs="*", help="Lista de jogadoras estreantes")
    p_upd.set_defaults(func=op_update)

    p_del = sp.add_parser("delete", help="Excluir uma partida pela chave natural")
    p_del.add_argument("--data", required=True, help="YYYY-MM-DD")
    p_del.add_argument("--mandante", required=True)
    p_del.add_argument("--visitante", required=True)
    p_del.set_defaults(func=op_delete)

    p_val = sp.add_parser("validate", help="Validar todas as partidas com Pydantic")
    p_val.set_defaults(func=op_validate)

    return ap

def main() -> None:
    ap = build_parser()
    args = ap.parse_args()
    args.func(args)

if __name__ == "__main__":
    main()
