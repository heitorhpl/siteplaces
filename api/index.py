"""Entrada da função Python na Vercel: expõe o app FastAPI de backend/server.py.

Toda rota /api/* (e /sitemap.xml) é reescrita para cá pelo vercel.json; o
FastAPI recebe o caminho original e roteia como no servidor do Emergent.
"""
import os
import sys

BACKEND = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

from server import app  # noqa: E402,F401
