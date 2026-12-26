# Copyright (c) 2026 José Edson Sebastião (PPGIA/UFRPE). MIT License (see LICENSE).
"""Constrói o índice multi-ciclo do Chat PISA-RAG (docs/data/).

Etapas:
  1. Carrega os PDFs oficiais catalogados em `pisa_catalog.py`.
  2. Filtra páginas vazias, sumários puros e referências bibliográficas finais.
  3. Segmenta em chunks conscientes de parágrafo (1600 chars, overlap 200) com
     metadados completos (ciclo, domínio, tipo, idioma, página e URL oficial).
  4. Incorpora fichas estruturadas das séries históricas e guia metodológico (2000–2025).
  5. Gera embeddings multilíngues reais com `fastembed`
     (`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, 384d, Apache-2.0)
     e exporta:
       - `docs/data/catalog_manifest.json`
       - `docs/data/chunks.json`
       - `docs/data/embeddings_384_int8.bin` (384 bytes/chunk, quantização simétrica Int8)
       - `evaluation/corpus_embeddings_f32.npz` (Float32 completo para benchmark RQ1/RQ2)

Opcionalmente aceita `--provider gemini` quando GEMINI_API_KEY estiver definida.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pymupdf

from build_historical_data import build_historical_chunks, main as build_historical_main
from pisa_catalog import DocumentSpec, REPO_ROOT, get_catalog
from rag_utils import chunk_text

DOCS_DATA = REPO_ROOT / "docs" / "data"
EVAL_DIR = REPO_ROOT / "evaluation"
OLD_INDEX = REPO_ROOT / "docs" / "index.json"

CHUNK_SIZE = 1600
OVERLAP = 200
MIN_CHARS = 120
LOCAL_EMBED_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

_REF_HEADER_RE = re.compile(
    r"^\s*(references|refer[eê]ncias(\s+bibliogr[aá]ficas)?|bibliography|bibliografia)\s*$",
    re.I | re.M,
)
_YEAR_CITE_RE = re.compile(r"\(\s*(?:19|20)\d{2}[a-z]?\s*\)")
_DOT_LEADER_RE = re.compile(r"\.{4,}|…{2,}")


def clean_text(raw: str) -> str:
    txt = raw.replace("\x00", " ").replace("\u00a0", " ")
    txt = re.sub(r"[ \t]+", " ", txt)
    txt = re.sub(r"(\w)-\n(\w)", r"\1\2", txt)
    txt = re.sub(r"\n{3,}", "\n\n", txt)
    return txt.strip()


def is_noisy_page(text: str) -> tuple[bool, str]:
    """Identifica páginas vazias, sumários de pontos ou listas puras de referências."""
    stripped = text.strip()
    if len(stripped) < 160:
        return True, "empty_or_cover"

    lines = [ln.strip() for ln in stripped.splitlines() if ln.strip()]
    if not lines:
        return True, "empty"

    # Sumários ou listas de figuras/tabelas
    dot_lines = sum(1 for ln in lines if _DOT_LEADER_RE.search(ln))
    if len(lines) >= 6 and dot_lines / len(lines) >= 0.45:
        return True, "toc_or_list"

    # Páginas de referências bibliográficas puras
    years = len(_YEAR_CITE_RE.findall(stripped))
    if _REF_HEADER_RE.search(stripped[:400]) and years >= 5:
        return True, "references"
    if years >= 10 and (stripped.count("http") + stripped.count("doi") + stripped.count("OECD") >= 4):
        return True, "references"
    if years >= 14 and len(stripped) / max(1, years) < 280:
        return True, "references"

    return False, ""


def guess_section(text: str, fallback: str) -> str:
    for ln in text.splitlines()[:4]:
        s = ln.strip()
        if 8 <= len(s) <= 90 and not s.isdigit() and not _DOT_LEADER_RE.search(s):
            if not s.endswith(".") or s.isupper():
                return s[:90]
    return fallback


def load_old_pt_map() -> dict[tuple[int, str], str]:
    """Reaproveita sínteses em português já existentes do rascunho de 2019."""
    mapping: dict[tuple[int, str], str] = {}
    if not OLD_INDEX.exists():
        return mapping
    try:
        old = json.loads(OLD_INDEX.read_text(encoding="utf-8"))
        for c in old.get("chunks", []):
            if c.get("pt") and c.get("page"):
                key = (int(c["page"]), c["text"][:80].strip().lower())
                mapping[key] = c["pt"]
    except Exception:
        pass
    return mapping


def process_document(spec: DocumentSpec, old_pt: dict[tuple[int, str], str], start_idx: int):
    if not spec.local_path.exists():
        print(f"[SKIP] Missing file: {spec.local_path}")
        return [], None

    sha256 = hashlib.sha256(spec.local_path.read_bytes()).hexdigest()[:16]
    doc = pymupdf.open(spec.local_path)
    total_pages = len(doc)

    selected_pages: list[int] = []
    if spec.page_ranges:
        for a, b in spec.page_ranges:
            for p in range(max(1, a), min(total_pages, b) + 1):
                if p not in selected_pages:
                    selected_pages.append(p)
        selected_pages.sort()
    else:
        selected_pages = list(range(1, total_pages + 1))

    chunks = []
    skipped_refs = 0
    skipped_empty = 0
    cid = start_idx

    for page_no in selected_pages:
        raw = doc[page_no - 1].get_text("text")
        cleaned = clean_text(raw)
        noisy, reason = is_noisy_page(cleaned)
        if noisy:
            if reason == "references":
                skipped_refs += 1
            else:
                skipped_empty += 1
            continue

        sec = guess_section(cleaned, f"Página {page_no}")
        pieces = chunk_text(cleaned, CHUNK_SIZE, OVERLAP)
        for piece in pieces:
            if len(piece) < MIN_CHARS:
                continue
            cid += 1
            rec = {
                "id": f"C{cid:04d}",
                "doc_id": spec.doc_id,
                "doc_title": spec.title,
                "short_title": spec.short_title,
                "cycle": spec.cycle,
                "year_published": spec.year_published,
                "domain": spec.domain,
                "doc_type": spec.doc_type,
                "lang": spec.lang,
                "source_org": spec.source_org,
                "page": page_no,
                "section": sec,
                "official_url": spec.official_url,
                "supports_page_anchor": spec.supports_page_anchor,
                "is_draft": spec.is_draft,
                "text": piece,
            }
            if spec.doc_id == "OECD_2019_CT_DRAFT":
                pt_hit = old_pt.get((page_no, piece[:80].strip().lower()))
                if pt_hit:
                    rec["pt"] = pt_hit
            chunks.append(rec)

    doc.close()
    manifest_entry = {
        "doc_id": spec.doc_id,
        "title": spec.title,
        "short_title": spec.short_title,
        "cycle": spec.cycle,
        "year_published": spec.year_published,
        "domain": spec.domain,
        "doc_type": spec.doc_type,
        "lang": spec.lang,
        "source_org": spec.source_org,
        "official_url": spec.official_url,
        "supports_page_anchor": spec.supports_page_anchor,
        "is_draft": spec.is_draft,
        "total_pdf_pages": total_pages,
        "scanned_pages": len(selected_pages),
        "skipped_reference_pages": skipped_refs,
        "skipped_empty_or_toc_pages": skipped_empty,
        "chunks": len(chunks),
        "sha256": sha256,
        "notes": spec.notes,
    }
    return chunks, manifest_entry


def embed_local(texts: list[str]) -> np.ndarray:
    from fastembed import TextEmbedding

    print(f"Loading local multilingual embedding model: {LOCAL_EMBED_MODEL} ...")
    model = TextEmbedding(model_name=LOCAL_EMBED_MODEL)
    vecs = list(model.embed(texts, batch_size=64))
    mat = np.asarray(vecs, dtype=np.float32)
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return mat / norms


def embed_gemini(texts: list[str]) -> np.ndarray:
    import time
    from google import genai
    from google.genai import types

    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise SystemExit("GEMINI_API_KEY not set. Use default --provider local instead.")
    client = genai.Client(api_key=key)
    out = []
    for i in range(0, len(texts), 50):
        batch = texts[i : i + 50]
        for attempt in range(5):
            try:
                res = client.models.embed_content(
                    model="gemini-embedding-001",
                    contents=batch,
                    config=types.EmbedContentConfig(
                        task_type="RETRIEVAL_DOCUMENT", output_dimensionality=768
                    ),
                )
                out.extend(e.values for e in res.embeddings)
                break
            except Exception as exc:
                print(f"retry {attempt+1}: {str(exc)[:80]}")
                time.sleep(5 * (attempt + 1))
        else:
            raise RuntimeError("Gemini embedding failed")
    mat = np.asarray(out, dtype=np.float32)
    mat /= np.linalg.norm(mat, axis=1, keepdims=True)
    return mat


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["local", "gemini"], default="local")
    args = parser.parse_args()

    DOCS_DATA.mkdir(parents=True, exist_ok=True)
    EVAL_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Atualiza base estruturada de séries históricas e guia (2000–2025)
    build_historical_main()
    hist_data = json.loads((DOCS_DATA / "pisa_historico.json").read_text(encoding="utf-8"))
    hist_chunks = build_historical_chunks(hist_data)

    # 2. Processa os PDFs oficiais canônicos
    old_pt = load_old_pt_map()
    all_chunks = list(hist_chunks)
    documents = [
        {
            "doc_id": "PISA_HISTORICO_2000_2025",
            "title": "Síntese Histórica e Guia Metodológico do PISA (2000–2025)",
            "short_title": "PISA Série e Guia (2000–2025)",
            "cycle": "2000-2025",
            "year_published": 2026,
            "domain": "Séries Históricas / Metodologia",
            "doc_type": "Séries e Guia Metodológico",
            "lang": "pt",
            "source_org": "OCDE / INEP / PPGIA-UFRPE",
            "official_url": "https://www.oecd.org/en/publications/pisa-2025-results-volume-i_73451bc5-en.html",
            "supports_page_anchor": False,
            "is_draft": False,
            "total_pdf_pages": len(hist_chunks),
            "scanned_pages": len(hist_chunks),
            "skipped_reference_pages": 0,
            "skipped_empty_or_toc_pages": 0,
            "chunks": len(hist_chunks),
            "sha256": hashlib.sha256(json.dumps(hist_data, ensure_ascii=False).encode("utf-8")).hexdigest()[:16],
            "notes": "Compilação estruturada cobrindo todos os 9 ciclos (2000 a 2025), séries Brasil vs. OCDE, guia técnico e resultados agregados LGPD-safe.",
        }
    ]

    cid = 0
    for spec in get_catalog():
        d_chunks, m_entry = process_document(spec, old_pt, cid)
        if m_entry:
            cid += len(d_chunks)
            all_chunks.extend(d_chunks)
            documents.append(m_entry)
            print(
                f"  [{spec.doc_id:18s}] {m_entry['chunks']:4d} chunks "
                f"(scanned {m_entry['scanned_pages']:3d}/{m_entry['total_pdf_pages']:3d}p, "
                f"skip_ref={m_entry['skipped_reference_pages']}, skip_empty={m_entry['skipped_empty_or_toc_pages']})"
            )

    print(f"TOTAL: {len(all_chunks)} chunks across {len(documents)} sources")

    # 3. Gera embeddings reais
    embed_inputs = [
        f"{c['short_title']} | ciclo {c['cycle']} | {c['section']} | {c['text']}"
        for c in all_chunks
    ]
    mat = embed_local(embed_inputs) if args.provider == "local" else embed_gemini(embed_inputs)
    dim = int(mat.shape[1])

    # Salva Float32 completo localmente para benchmark e ablação RQ1/RQ2
    np.savez_compressed(
        EVAL_DIR / "corpus_embeddings_f32.npz",
        embeddings=mat,
        ids=np.array([c["id"] for c in all_chunks]),
        model=np.array(LOCAL_EMBED_MODEL if args.provider == "local" else "gemini-embedding-001"),
    )

    # Exporta binário compacto Int8 (L2-normalizado => cada valor em [-1, 1] => round(x * 127))
    q_int8 = np.clip(np.rint(mat * 127.0), -127, 127).astype(np.int8)
    bin_path = DOCS_DATA / f"embeddings_{dim}_int8.bin"
    bin_path.write_bytes(q_int8.tobytes())

    # Exporta chunks compactos sem embutir arrays de floats no JSON!
    chunks_payload = {
        "schema_version": 2,
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "embed_provider": args.provider,
        "embed_model": LOCAL_EMBED_MODEL if args.provider == "local" else "gemini-embedding-001",
        "embed_dim": dim,
        "embeddings_file": f"data/{bin_path.name}",
        "embeddings_quant": "int8_l2_127",
        "total_chunks": len(all_chunks),
        "chunks": all_chunks,
    }
    chunks_path = DOCS_DATA / "chunks.json"
    chunks_path.write_text(json.dumps(chunks_payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    manifest = {
        "updated_at": chunks_payload["updated_at"],
        "embed_provider": args.provider,
        "embed_model": chunks_payload["embed_model"],
        "embed_dim": dim,
        "total_documents": len(documents),
        "total_chunks": len(all_chunks),
        "chunks_json_bytes": chunks_path.stat().st_size,
        "embeddings_bin_bytes": bin_path.stat().st_size,
        "documents": documents,
    }
    (DOCS_DATA / "catalog_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"Wrote {chunks_path.name} ({chunks_path.stat().st_size/1024:.1f} KB) + "
        f"{bin_path.name} ({bin_path.stat().st_size/1024:.1f} KB)"
    )


if __name__ == "__main__":
    main()
