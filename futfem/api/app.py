# futfem/api/app.py
from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Optional, Literal, List
import json

from fastapi import FastAPI, Query, Body, HTTPException

from futfem.data.loaders import carregar_partidas_json
from futfem.data.store import upsert_partidas_json, save_json_atomic
from futfem.models.schemas import Partida
from futfem.stats.metrics import estatisticas_gerais
from futfem.reports.weekly import boletim_semana, boletim_semana_dados
from futfem.reports.snapshots import salvar_snapshot
from futfem.bot.simple import responder  # <- NOVO: chatbot

app = FastAPI(title="FutFem API", version="0.4.0")

# ----------------------------
# Configuração de caminhos
# ----------------------------
# Raiz do projeto = .../Challenge/
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Dados padrão (fora do pacote, na raiz do projeto)
DATA_DIR = PROJECT_ROOT / "data"
DATA_JSON = DATA_DIR / "partidas.json"
BOLETINS_DIR = DATA_DIR / "boletins"

# Se não existir data/partidas.json, usar o arquivo de exemplo
DEFAULT_JSON = DATA_JSON if DATA_JSON.exists() else (PROJECT_ROOT / "examples" / "partidas_exemplo.json")


def _resolver_arquivo(arquivo: Optional[str]) -> Path:
    """
    Resolve um caminho de arquivo vindo da query (?arquivo=...).
    Se não informado, usa DEFAULT_JSON.
    """
    p = Path(arquivo) if arquivo else DEFAULT_JSON
    if not p.is_absolute():
        p = (PROJECT_ROOT / p).resolve()
    return p


# ----------------------------
# Endpoints
# ----------------------------
@app.get("/")
def saude():
    return {"status": "ok"}


@app.get("/estatisticas")
def get_estatisticas(arquivo: Optional[str] = Query(None, description="Caminho do JSON de partidas")):
    path = _resolver_arquivo(arquivo)
    partidas = carregar_partidas_json(path)
    return estatisticas_gerais(partidas)


@app.get("/boletim")
def get_boletim(
    arquivo: Optional[str] = Query(None, description="Caminho do JSON de partidas"),
    ref: Optional[str] = Query(None, description="Data (YYYY-MM-DD) dentro da semana"),
    formato: Literal["text", "json"] = Query("text", description="Formato da resposta"),
):
    path = _resolver_arquivo(arquivo)
    partidas = carregar_partidas_json(path)

    try:
        ref_date = date.fromisoformat(ref) if ref else None
    except ValueError:
        raise HTTPException(status_code=400, detail="Parâmetro 'ref' inválido. Use YYYY-MM-DD.")

    if formato == "json":
        return boletim_semana_dados(partidas, referencia=ref_date)
    return {"texto": boletim_semana(partidas, referencia=ref_date)}


# ------------ Escrita (sem autenticação) ------------
@app.post("/partidas")
def post_partidas(
    partidas: List[Partida] = Body(..., description="Lista de partidas para inserir/atualizar"),
    modo: Literal["upsert", "replace"] = Query("upsert", description="Comportamento de escrita"),
):
    """
    Recebe uma lista de partidas e grava em data/partidas.json.
    - upsert: atualiza por (data, mandante, visitante) e insere as novas
    - replace: substitui todo o arquivo
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    novas = [p.model_dump(mode="json") for p in partidas]

    if modo == "replace":
        save_json_atomic(DATA_JSON, novas)
        return {"added": len(novas), "updated": 0, "total": len(novas), "destino": str(DATA_JSON)}

    stats = upsert_partidas_json(DATA_JSON, novas)
    stats["destino"] = str(DATA_JSON)
    return stats


@app.post("/boletins")
def criar_boletim_snapshot(
    arquivo: Optional[str] = Query(None, description="Fonte de partidas (default: data/partidas.json)"),
    ref: Optional[str] = Query(None, description="YYYY-MM-DD dentro da semana"),
    formato: Literal["json", "text", "both"] = Query("both"),
):
    """
    Cria snapshot da semana (JSON e/ou TXT) em data/boletins/AAAA-MM-DD.{json,txt}
    AAAA-MM-DD = segunda-feira da semana da data 'ref' (ou hoje, se não informado).
    """
    path = _resolver_arquivo(arquivo)
    partidas = carregar_partidas_json(path)

    try:
        ref_date = date.fromisoformat(ref) if ref else date.today()
    except ValueError:
        raise HTTPException(status_code=400, detail="Parâmetro 'ref' inválido. Use YYYY-MM-DD.")

    return salvar_snapshot(partidas, BOLETINS_DIR, ref_date, formato=formato)


@app.get("/boletins")
def listar_boletins():
    BOLETINS_DIR.mkdir(parents=True, exist_ok=True)
    itens = []
    for j in sorted(BOLETINS_DIR.glob("*.json")):
        inicio = j.stem  # ex.: 2025-03-10
        txt = j.with_suffix(".txt")
        itens.append({
            "inicio": inicio,
            "json": str(j.resolve()),
            "texto": str(txt.resolve()) if txt.exists() else None,
        })
    return {"total": len(itens), "itens": itens}


@app.get("/boletins/{inicio}")
def obter_boletim_snapshot(
    inicio: str,  # "AAAA-MM-DD" (segunda-feira)
    formato: Literal["json", "text"] = Query("json"),
):
    p = (BOLETINS_DIR / inicio).with_suffix(".json" if formato == "json" else ".txt")
    if not p.exists():
        raise HTTPException(status_code=404, detail=f"Snapshot não encontrado: {p.name}")
    if formato == "json":
        with p.open("r", encoding="utf-8") as f:
            return json.load(f)
    return {"texto": p.read_text(encoding="utf-8")}



# ------------- Chatbot (melhorado) -------------
# ------------- Chatbot (melhorado c/ aliases e log) -------------
from futfem.bot.knowledge import TEAM_ALIASES  # para defaults
from futfem.bot.logs import append_jsonl

CHAT_LOG = DATA_DIR / "chat_logs.jsonl"  # arquivo de log
ALIASES_JSON = DATA_DIR / "aliases.json"  # arquivo opcional de aliases

def _load_aliases() -> dict:
    """Carrega aliases de data/aliases.json (se existir) sobrepondo os padrões."""
    if ALIASES_JSON.exists():
        try:
            import json as _json
            user_aliases = _json.loads(ALIASES_JSON.read_text(encoding="utf-8"))
            if isinstance(user_aliases, dict):
                # normaliza chaves para minúsculas já que o resolver normaliza
                return {**TEAM_ALIASES, **{k.lower(): v for k, v in user_aliases.items()}}
        except Exception:
            pass
    return TEAM_ALIASES

# ------------- Chatbot (rico c/ aliases, log e formato) -------------
from futfem.bot.knowledge import TEAM_ALIASES
from futfem.bot.logs import append_jsonl

CHAT_LOG = DATA_DIR / "chat_logs.jsonl"
ALIASES_JSON = DATA_DIR / "aliases.json"

def _load_aliases() -> dict:
    if ALIASES_JSON.exists():
        try:
            user_aliases = json.loads(ALIASES_JSON.read_text(encoding="utf-8"))
            if isinstance(user_aliases, dict):
                return {**TEAM_ALIASES, **{k.lower(): v for k, v in user_aliases.items()}}
        except Exception:
            pass
    return TEAM_ALIASES

@app.get("/chat")
def chat(
    q: str = Query(..., description="Pergunta do usuário"),
    arquivo: Optional[str] = Query(None, description="Fonte de partidas (default: data/partidas.json)"),
    ref: Optional[str] = Query(None, description="Data base (YYYY-MM-DD)"),
    n: int = Query(1, ge=1, le=10, description="Quantidade para 'próximos jogos'"),
    debug: bool = Query(False, description="Se verdadeiro, inclui intent/entities"),
    log: bool = Query(False, description="Se verdadeiro, registra em data/chat_logs.jsonl"),
    formato: Literal["json", "text"] = Query("json", description="Forma de resposta: JSON estruturado ou texto"),
):
    path = _resolver_arquivo(arquivo)
    partidas = carregar_partidas_json(path)

    ref_date = None
    if ref:
        try:
            ref_date = date.fromisoformat(ref)
        except ValueError:
            raise HTTPException(status_code=400, detail="Parâmetro 'ref' inválido. Use YYYY-MM-DD.")

    aliases = _load_aliases()
    result = responder(q, partidas, referencia=ref_date, n=n, debug=(debug or log), aliases=aliases)

    # logging opcional
    if log:
        append_jsonl(CHAT_LOG, {"q": q, "resposta": result.get("text"), "intent": result.get("intent"), "data": result.get("data")})

    # formato
    if formato == "text":
        return {"resposta": result["text"]}
    return result





