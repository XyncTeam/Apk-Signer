"""Vercel serverless entrypoint.

Exposes the Flask `app` from the web package as a serverless function and
forwards all routes to it. Works for both layouts:
  * repo root:  web/app.py  +  api/index.py
  * flat layout: app.py (next to api/)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for cand in (os.path.join(HERE, "web"), os.path.join(HERE, ".."), HERE):
    if os.path.exists(os.path.join(cand, "app.py")):
        sys.path.insert(0, os.path.abspath(cand))
        break

from app import app  # noqa: E402

# Vercel expects a WSGI `app` object at module level.
