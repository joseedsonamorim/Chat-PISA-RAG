#!/usr/bin/env python3
# Copyright (c) 2026 José Edson Sebastião (PPGIA/UFRPE). MIT License (see LICENSE).
"""Avaliação opcional de geração ponta a ponta com Gemini (RQ3).

Requer a variável de ambiente GEMINI_API_KEY. Compara LLM puro (sem RAG) vs.
Chat PISA-RAG usando as 60 consultas de `benchmark_queries_chat_pisa.json`.
Uso:
  GEMINI_API_KEY="AIza..." PYTHONPATH=scripts .venv/bin/python evaluation/run_generation_eval.py
"""
from __future__ import annotations

import csv
import json
import os
import re
import time
from pathlib import Path

import numpy as np
from google import genai
from google.genai import types

from run_benchmark import (
    BM25,
    CANDIDATES,
    CHUNKS_PATH,
    CORPUS_EMB_PATH,
    EVAL_DIR,
    RRF_K,
    TOP_K,
    BENCH_PATH,
    detect_cycle,
    expand_query,
    get_query_embeddings,
    is_rel,
    norm,
)

GEN_MODEL = "gemini-2.5-flash"
SYSTEM_PROMPT = (
    "Responda em português claro e direto EXCLUSIVAMENTE com base nas passagens [Cxxxx]/[Hxx] fornecidas. "
    "Cite o identificador logo após cada afirmação. Se a resposta não estiver nas passagens, recuse com honestidade."
)


def main() -> None:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise SystemExit("Defina GEMINI_API_KEY antes de executar a avaliação de geração.")

    chunks = json.loads(CHUNKS_PATH.read_text(encoding="utf-8"))["chunks"]
    emb_f32 = np.load(CORPUS_EMB_PATH)["embeddings"].astype(np.float32)
    bench = json.loads(BENCH_PATH.read_text(encoding="utf-8"))
    bm25 = BM25(chunks)
    chunk_map = {c["id"]: c for c in chunks}

    all_q = {q["id"]: q["question"] for q in bench["in_scope"] + bench["out_of_scope"]}
    q_embs = get_query_embeddings(all_q)
    client = genai.Client(api_key=key)

    rows = []
    for scope, qlist in [("in_scope", bench["in_scope"]), ("out_of_scope", bench["out_of_scope"])]:
        for q in qlist:
            qtxt = q["question"]
            cyc = detect_cycle(qtxt)
            dots = emb_f32 @ q_embs[q["id"]]
            order_d = np.argsort(-dots)
            d_f = [(int(i), float(dots[i])) for i in order_d if (not cyc or chunks[i]["cycle"] in (cyc, "2000-2025"))]
            r_bi = bm25.score_all(expand_query(qtxt), chunks, cycle_filter=cyc)
            rrf: dict[int, float] = {}
            for lst in (r_bi[:CANDIDATES], d_f[:CANDIDATES]):
                for rank, (i, sc) in enumerate(lst):
                    if sc > 0:
                        rrf[i] = rrf.get(i, 0.0) + 1.0 / (RRF_K + rank + 1)
            top = [chunks[i] for i, _ in sorted(rrf.items(), key=lambda x: x[1], reverse=True)[:TOP_K]]
            ctx = "\n\n".join(f"[{c['id']}] ({c['short_title']}, p.{c['page']}): {c['text']}" for c in top)

            t0 = time.time()
            res = client.models.generate_content(
                model=GEN_MODEL,
                contents=f"CONTEXTO:\n{ctx}\n\nPERGUNTA: {qtxt}",
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT, temperature=0.0, max_output_tokens=500
                ),
            )
            lat = time.time() - t0
            ans = (res.text or "").strip()
            cites = re.findall(r"\b([CH]\d+)\b", ans)
            valid_ids = {c["id"] for c in top}
            valid_rate = sum(cid in valid_ids for cid in cites) / len(cites) if cites else 0.0
            gold_hit = (
                int(any(is_rel(chunk_map[cid], q["gold"]) for cid in cites if cid in valid_ids))
                if scope == "in_scope"
                else 0
            )
            rows.append({
                "id": q["id"],
                "scope": scope,
                "latency_s": round(lat, 2),
                "n_cites": len(cites),
                "citation_validity": round(valid_rate, 3),
                "gold_grounded": gold_hit,
                "abstained": int(any(w in norm(ans) for w in ("nao consta", "nao encontrei", "nao esta no", "nao ha informacao"))),
            })
            time.sleep(0.25)

    out_csv = EVAL_DIR / "results_generation_multicycle.csv"
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {out_csv}")


if __name__ == "__main__":
    main()
