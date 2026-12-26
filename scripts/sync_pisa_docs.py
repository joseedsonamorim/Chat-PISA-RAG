# Copyright (c) 2026 José Edson Sebastião (PPGIA/UFRPE). MIT License (see LICENSE).
"""Sincronizador de PDFs oficiais do PISA (INEP/MEC) usando o catálogo único.

Baixa apenas arquivos com `download_url` verificada para `data/raw_pdfs/`
(pasta ignorada pelo Git) e registra SHA-256 em `data/raw_manifest.json`.
"""
from __future__ import annotations

import hashlib
import json
import urllib.request
from pathlib import Path

from pisa_catalog import RAW_PDF_DIR, REPO_ROOT, get_catalog

MANIFEST_PATH = REPO_ROOT / "data" / "raw_manifest.json"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sync() -> bool:
    RAW_PDF_DIR.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, str] = {}
    if MANIFEST_PATH.exists():
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    changed = False
    for spec in get_catalog():
        if not spec.download_url:
            continue
        dest = spec.local_path
        try:
            req = urllib.request.Request(
                spec.download_url, headers={"User-Agent": "ChatPISARAG-AcademicSync/2.0"}
            )
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = resp.read()
            if not data.startswith(b"%PDF"):
                print(f"[skip] {spec.doc_id}: resposta não é um PDF válido.")
                continue
            digest = sha256_bytes(data)
            if not dest.exists() or manifest.get(spec.doc_id) != digest:
                dest.write_bytes(data)
                manifest[spec.doc_id] = digest
                changed = True
                print(f"[updated] {spec.doc_id} ({len(data)//1024} KB, sha256={digest[:12]})")
            else:
                print(f"[up-to-date] {spec.doc_id}")
        except Exception as exc:
            print(f"[warn] falha ao verificar {spec.doc_id}: {exc}")

    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return changed


if __name__ == "__main__":
    updated = sync()
    print("CHANGED=1" if updated else "CHANGED=0")
