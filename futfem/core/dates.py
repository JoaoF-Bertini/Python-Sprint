from __future__ import annotations
from datetime import date, timedelta

def parse_data(iso: str) -> date:
    """Converte 'YYYY-MM-DD' em datetime.date."""
    return date.fromisoformat(iso)

def semana_de(referencia: date) -> tuple[date, date]:
    """Retorna (segunda, domingo) da semana da data de referência."""
    segunda = referencia - timedelta(days=referencia.weekday())
    domingo = segunda + timedelta(days=6)
    return segunda, domingo
