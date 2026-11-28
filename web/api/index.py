"""Vercel serverless entrypoint (see pyproject.toml -> tool.vercel.entrypoint).

Deterministically puts the directory that contains app.py on sys.path for
both layouts, then imports the Flask app:
  * repo layout:  <root>/web/app.py   (this file is <root>/web/api/index.py)
  * flat layout:  <root>/app.py       (this file is <root>/api/index.py)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

for _cand in (HERE, os.path.join(HERE, ".."), os.path.join(HERE, "..", "..")):
    _cand = os.path.abspath(_cand)
    if os.path.exists(os.path.join(_cand, "app.py")) and _cand not in sys.path:
        sys.path.insert(0, _cand)

from app import app  # noqa: E402
