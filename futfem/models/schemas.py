from __future__ import annotations
from typing import List, Optional
from datetime import date
from pydantic import BaseModel, Field, field_validator

class Gol(BaseModel):
    jogadora: str = Field(..., min_length=1)
    time: str = Field(..., min_length=1)
    minuto: Optional[int] = Field(None, ge=0, le=130)  # prorrogação + acréscimos

class Partida(BaseModel):
    data: date
    mandante: str = Field(..., min_length=1)
    visitante: str = Field(..., min_length=1)
    gols_mandante: int = Field(..., ge=0)
    gols_visitante: int = Field(..., ge=0)
    gols: List[Gol] = []
    estreias: List[str] = []

    @field_validator("estreias")
    @classmethod
    def _limpar_estreias(cls, v: List[str]) -> List[str]:
        # remove vazios e normaliza espaços
        return [s.strip() for s in v if isinstance(s, str) and s.strip()]

    # (Opcional) Validação “soft” de consistência de gols — não bloqueia, só poderia logar.
    # Mantive simples para não rejeitar dados em massa.
