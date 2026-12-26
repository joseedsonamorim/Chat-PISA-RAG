# Copyright (c) 2026 José Edson Sebastião (PPGIA/UFRPE). MIT License (see LICENSE).
"""Servidor local para desenvolvimento do Chat PISA-RAG.

Recursos:
  - Serve a aplicação estática `docs/`.
  - `/api/status`: informa se há chave Gemini no servidor e embedding local ativo.
  - `/api/embed`: calcula embedding multilíngue da consulta via `fastembed`
    (sem precisar de API Key!) para busca vetorial híbrida local real.
  - `/api/gemini/<model:action>`: proxy transparente para geração SSE quando
    `GEMINI_API_KEY` estiver configurada no ambiente ou em `.env`.
  - `/local-pdfs/<doc_id>`: abre o PDF oficial local diretamente na página `#page=N`.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from pisa_catalog import REPO_ROOT, get_catalog

DOCS_DIR = REPO_ROOT / "docs"
UPSTREAM = "https://generativelanguage.googleapis.com/v1beta/models/"
LOCAL_EMBED_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def load_api_key() -> str:
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"].strip()
    for env_path in (REPO_ROOT / ".env", REPO_ROOT.parent / ".env"):
        if env_path.exists():
            for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.strip().startswith("GEMINI_API_KEY="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


API_KEY = load_api_key()
PDF_MAP = {s.doc_id: s.local_path for s in get_catalog() if s.local_path.exists()}
_EMBED_MODEL = None


def get_embed_model():
    global _EMBED_MODEL
    if _EMBED_MODEL is None:
        from fastembed import TextEmbedding

        _EMBED_MODEL = TextEmbedding(model_name=LOCAL_EMBED_MODEL)
    return _EMBED_MODEL


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DOCS_DIR), **kwargs)

    def _send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/status":
            has_local_embed = True
            try:
                import fastembed  # noqa: F401
            except Exception:
                has_local_embed = False
            self._send_json(
                {
                    "proxy": bool(API_KEY),
                    "local_embed": has_local_embed,
                    "embed_model": LOCAL_EMBED_MODEL,
                    "local_pdfs": sorted(PDF_MAP.keys()),
                }
            )
            return

        if self.path.startswith("/local-pdfs/"):
            doc_id = self.path[len("/local-pdfs/") :].split("?", 1)[0].split("#", 1)[0]
            pdf_path = PDF_MAP.get(doc_id)
            if not pdf_path or not pdf_path.exists():
                self.send_error(404, "PDF local não disponível")
                return
            data = pdf_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Content-Disposition", f'inline; filename="{doc_id}.pdf"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        super().do_GET()

    def do_POST(self):
        if self.path == "/api/embed":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                req_json = json.loads(self.rfile.read(length) or b"{}")
                text = str(req_json.get("text", "")).strip()
                if not text:
                    self._send_json({"error": "empty text"}, 400)
                    return
                import numpy as np

                vec = next(get_embed_model().embed([text]))
                arr = np.asarray(vec, dtype=np.float32)
                norm = float(np.linalg.norm(arr)) or 1.0
                arr = arr / norm
                self._send_json({"embedding": [round(float(x), 5) for x in arr]})
            except Exception as exc:
                self._send_json({"error": str(exc)}, 500)
            return

        if not self.path.startswith("/api/gemini/"):
            self.send_error(404)
            return
        if not API_KEY:
            self._send_json({"error": "GEMINI_API_KEY não configurada no servidor local"}, 401)
            return

        action = self.path[len("/api/gemini/") :]
        length = int(self.headers.get("Content-Length", "0"))
        payload = self.rfile.read(length)
        req = urllib.request.Request(
            UPSTREAM + action,
            data=payload,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": API_KEY,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                self.send_response(resp.status)
                self.send_header(
                    "Content-Type", resp.headers.get("Content-Type", "application/json")
                )
                self.end_headers()
                while True:
                    chunk = resp.read(1024)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    self.wfile.flush()
        except urllib.error.HTTPError as exc:
            err_body = exc.read()
            self.send_response(exc.code)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(err_body)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8765"))
    print(f"Serving Chat PISA-RAG on http://127.0.0.1:{port} (gemini_proxy={bool(API_KEY)}, local_pdfs={len(PDF_MAP)})")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
