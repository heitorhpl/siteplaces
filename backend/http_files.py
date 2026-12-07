"""Cabeçalho de download seguro: nome de arquivo com acento ou travessão quebra
o header latin-1 do Starlette, então sempre vai como RFC 5987."""
from urllib.parse import quote


def content_disposition(filename: str, inline: bool = True) -> str:
    safe = quote(filename or "arquivo")
    return f"{'inline' if inline else 'attachment'}; filename*=UTF-8''{safe}"
