#!/usr/bin/env python3
# Copyright (c) 2026 José Edson Sebastião (PPGIA/UFRPE). MIT License (see LICENSE).
"""Benchmark reprodutível multi-ciclo do Chat PISA-RAG (RQ1, RQ2 e RQ3).

Executa 100% localmente sobre o acervo real (docs/data/chunks.json +
evaluation/corpus_embeddings_f32.npz) usando embeddings multilíngues
`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (fastembed).

Avalia:
  - RQ1: Recuperação multi-ciclo e bilíngue a k=6 (48 queries PT sem dicas EN)
  - RQ2: Compressão estática para GitHub Pages (Float32 JSON vs. Float32 Bin vs.
         Int8 Bin 384d vs. Int8 Bin 128d)
  - RQ3: Detecção fora de escopo com split honesto 50/50 calibração/teste
         (24 in + 6 OOS calibração -> threshold tau*; 24 in + 6 OOS teste retido)
"""
from __future__ import annotations

import csv
import gzip
import json
import math
import re
import unicodedata
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import stats
from sklearn.metrics import roc_auc_score

REPO_ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = Path(__file__).resolve().parent
DOCS_DATA = REPO_ROOT / "docs" / "data"
FIG_DIR = EVAL_DIR / "figures"

CHUNKS_PATH = DOCS_DATA / "chunks.json"
CORPUS_EMB_PATH = EVAL_DIR / "corpus_embeddings_f32.npz"
BENCH_PATH = EVAL_DIR / "benchmark_queries_chat_pisa.json"
QUERY_CACHE = EVAL_DIR / "query_embeddings_minilm.npz"

LOCAL_EMBED_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
TOP_K = 6
CANDIDATES = 30
RRF_K = 60
BOOT_B = 2000
SEED = 42

# Espelha exatamente o glossário bilíngue de docs/app.js
PISA_GLOSSARY = [
    ("pensamento criativo", "creative thinking"),
    ("criatividade", "creativity creative"),
    ("resiliencia", "resilience resilient"),
    ("matematica", "mathematics mathematical literacy"),
    ("leitura", "reading literacy"),
    ("ciencias", "science scientific literacy"),
    ("letramento financeiro", "financial literacy"),
    ("valores plausiveis", "plausible values pv"),
    ("pesos replicados", "replicate weights brr fay"),
    ("amostragem", "sampling sample design"),
    ("nivel de proficiencia", "proficiency level"),
    ("niveis de proficiencia", "proficiency levels"),
    ("rubrica", "scoring rubric coding guide"),
    ("pontuacao", "scoring credit"),
    ("socioeconomico", "escs socioeconomic status"),
    ("autoeficacia", "self-efficacy"),
    ("questionario", "context questionnaire"),
    ("expressao visual", "visual expression"),
    ("expressao escrita", "written expression"),
    ("resolucao de problemas", "problem solving"),
    ("adaptativo", "multistage adaptive mst"),
    ("computacional", "computational digital world"),
]

STOP_PT = {
    "como", "quais", "qual", "que", "sao", "para", "pelo", "pela", "dos", "das",
    "uma", "uns", "umas", "por", "com", "sem", "sob", "sobre", "entre", "mais",
    "menos", "muito", "isso", "isto", "esse", "essa", "este", "esta", "foi",
    "ser", "tem", "onde", "quando", "porque", "nao", "nos",
}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")


def tokenize(s: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", norm(s)) if len(t) >= 2 and t not in STOP_PT]


def expand_query(q: str) -> str:
    nq = norm(q)
    extras = [en for pt, en in PISA_GLOSSARY if pt in nq]
    return f"{q} {' '.join(extras)}" if extras else q


def detect_cycle(q: str) -> str:
    m = re.search(r"\b(2000|2003|2006|2009|2012|2015|2018|2022|2025)\b", q)
    return m.group(1) if m else ""


class BM25:
    def __init__(self, chunks: list[dict], k1: float = 1.2, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.tfs: list[dict[str, int]] = []
        self.lens: list[int] = []
        df: dict[str, int] = {}
        for c in chunks:
            # Mesmos campos que o MiniSearch na UI
            field_text = f"{c.get('section','')} {c.get('section','')} {c.get('cycle','')} {c.get('cycle','')} {c.get('pt','')} {c.get('pt','')} {c.get('doc_title','')} {c['text']}"
            toks = tokenize(field_text)
            tf: dict[str, int] = {}
            for t in toks:
                tf[t] = tf.get(t, 0) + 1
            self.tfs.append(tf)
            self.lens.append(len(toks))
            for t in tf:
                df[t] = df.get(t, 0) + 1
        n = len(chunks)
        self.avg = sum(self.lens) / max(1, n)
        self.idf = {t: math.log(1.0 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    def score_all(self, q: str, chunks: list[dict], cycle_filter: str = "") -> list[tuple[int, float]]:
        q_toks = set(tokenize(q))
        out = []
        for i, c in enumerate(chunks):
            if cycle_filter and c["cycle"] not in (cycle_filter, "2000-2025"):
                continue
            tf = self.tfs[i]
            ln = self.lens[i]
            s = 0.0
            for t in q_toks:
                f = tf.get(t, 0)
                if f:
                    s += self.idf[t] * (f * (self.k1 + 1.0)) / (f + self.k1 * (1.0 - self.b + self.b * (ln / self.avg)))
            out.append((i, s))
        out.sort(key=lambda x: x[1], reverse=True)
        return out


def is_rel(chunk: dict, gold: list[dict]) -> bool:
    for g in gold:
        if chunk["doc_id"] == g["doc_id"] and int(chunk["page"]) in g["pages"]:
            return True
    return False


def metrics_for_ranking(ranked_idx: list[int], chunks: list[dict], gold: list[dict], expected_cycle: str, k: int = TOP_K) -> dict:
    top = [chunks[i] for i in ranked_idx[:k]]
    rels = [1 if is_rel(c, gold) else 0 for c in top]
    hit = 1.0 if any(rels) else 0.0
    mrr = 0.0
    for r, v in enumerate(rels, start=1):
        if v:
            mrr = 1.0 / r
            break
    # nDCG@k binário normalizado pelo total de chunks relevantes no corpus
    total_rel = sum(1 for c in chunks if is_rel(c, gold))
    dcg = sum(v / math.log2(r + 1) for r, v in enumerate(rels, start=1))
    idcg = sum(1.0 / math.log2(r + 1) for r in range(1, min(k, total_rel) + 1)) or 1.0
    ndcg = dcg / idcg
    doc_acc1 = 1.0 if top and any(top[0]["doc_id"] == g["doc_id"] for g in gold) else 0.0
    cyc_acc1 = 1.0 if top and top[0]["cycle"] in (expected_cycle, "2000-2025") else 0.0
    return {"hit": hit, "mrr": mrr, "ndcg": ndcg, "doc_acc1": doc_acc1, "cyc_acc1": cyc_acc1}


def boot_ci(vals: list[float], rng: np.random.Generator) -> tuple[float, float, float]:
    arr = np.asarray(vals, dtype=float)
    mean = float(arr.mean())
    samples = rng.choice(arr, size=(BOOT_B, len(arr)), replace=True).mean(axis=1)
    lo, hi = np.percentile(samples, [2.5, 97.5])
    return mean, float(lo), float(hi)


def holm_adjust(pvals: list[float]) -> list[float]:
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [0.0] * m
    running = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * pvals[idx])
        running = max(running, val)
        adj[idx] = running
    return adj


def get_query_embeddings(all_queries: dict[str, str]) -> dict[str, np.ndarray]:
    if QUERY_CACHE.exists():
        z = np.load(QUERY_CACHE)
        if all(k in z.files for k in all_queries):
            return {k: z[k].astype(np.float32) for k in all_queries}
    from fastembed import TextEmbedding

    print(f"Embedding {len(all_queries)} queries with {LOCAL_EMBED_MODEL} ...")
    model = TextEmbedding(model_name=LOCAL_EMBED_MODEL)
    keys = list(all_queries.keys())
    vecs = list(model.embed([all_queries[k] for k in keys], batch_size=32))
    out = {}
    for k, v in zip(keys, vecs):
        a = np.asarray(v, dtype=np.float32)
        a /= np.linalg.norm(a) or 1.0
        out[k] = a
    np.savez_compressed(QUERY_CACHE, **out)
    return out


def make_figures(rq1_summary, rq2_rows, cat_rows, oos_in_test, oos_out_test, tau_star):
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 9.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#CBD5E1",
    })
    navy, amber, teal, slate = "#162447", "#C97A10", "#0F766E", "#64748B"

    # Fig 1: RQ1 comparison
    labels_map = {
        "BM25_Puro": "BM25\nPuro",
        "BM25_Bilingue_Ciclo": "BM25 Bilíngue\n+ Ciclo",
        "Dense_MiniLM_384": "Dense\nMiniLM-384",
        "Hybrid_RRF_Ciclo": "Híbrido RRF\n+ Ciclo",
    }
    methods = [r["method"] for r in rq1_summary]
    x = np.arange(len(methods))
    w = 0.25
    fig, ax = plt.subplots(figsize=(7.6, 3.6))
    for offset, metric, color, mlabel in [
        (-w, "hit", navy, "HitRate@6"),
        (0.0, "mrr", amber, "MRR@6"),
        (w, "ndcg", teal, "nDCG@6"),
    ]:
        vals = [r[f"{metric}_mean"] for r in rq1_summary]
        yerr_lo = [r[f"{metric}_mean"] - r[f"{metric}_lo"] for r in rq1_summary]
        yerr_hi = [r[f"{metric}_hi"] - r[f"{metric}_mean"] for r in rq1_summary]
        bars = ax.bar(x + offset, vals, width=w, color=color, label=mlabel, zorder=3)
        ax.errorbar(x + offset, vals, yerr=[yerr_lo, yerr_hi], fmt="none", ecolor="#1E293B", elinewidth=0.9, capsize=2.5, zorder=4)
        for b, v, hi in zip(bars, vals, yerr_hi):
            ax.text(b.get_x() + b.get_width() / 2, v + hi + 0.02, f"{v:.2f}", ha="center", va="bottom", fontsize=7.5, color="#1E293B")
    ax.set_xticks(x)
    ax.set_xticklabels([labels_map[m] for m in methods])
    ax.set_ylim(0, 1.12)
    ax.set_ylabel("Pontuação (0 a 1)")
    ax.grid(axis="y", linestyle="--", alpha=0.35, zorder=0)
    ax.legend(frameon=False, ncol=3, loc="upper left")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig1_retrieval_multicycle.pdf")
    fig.savefig(FIG_DIR / "fig1_retrieval_multicycle.png", dpi=220)
    plt.close(fig)

    # Fig 2: RQ2 compression trade-off
    fig, ax1 = plt.subplots(figsize=(7.0, 3.3))
    r_labels = [r["format"] for r in rq2_rows]
    gz = [r["gzip_kb"] for r in rq2_rows]
    nd = [r["ndcg_mean"] for r in rq2_rows]
    xx = np.arange(len(r_labels))
    bars = ax1.bar(xx - 0.16, gz, width=0.32, color=navy, alpha=0.9, label="Tamanho gzip (KB)")
    ax1.set_ylabel("Tamanho gzipado (KB)", color=navy)
    ax1.set_xticks(xx)
    ax1.set_xticklabels(r_labels, fontsize=8.5)
    for b, v in zip(bars, gz):
        ax1.text(b.get_x() + b.get_width() / 2, v + 25, f"{v:.0f}", ha="center", fontsize=7.5, color=navy)
    ax2 = ax1.twinx()
    ax2.spines["top"].set_visible(False)
    ax2.plot(xx + 0.16, nd, "o-", color=amber, linewidth=2.2, markersize=7, label="nDCG@6 (Híbrido)")
    for xi, v in zip(xx + 0.16, nd):
        ax2.text(xi, v + 0.012, f"{v:.3f}", ha="center", fontsize=7.5, color=amber, fontweight="bold")
    ax2.set_ylim(0.25, 0.50)
    ax2.set_ylabel("nDCG@6 (48 consultas PT)", color=amber)
    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig2_payload_compression.pdf")
    fig.savefig(FIG_DIR / "fig2_payload_compression.png", dpi=220)
    plt.close(fig)

    # Fig 3: Categories + OOS held-out test
    fig, (axL, axR) = plt.subplots(1, 2, figsize=(8.2, 3.35), gridspec_kw={"width_ratios": [1.35, 1]})
    cats = [r["category_short"] for r in cat_rows]
    yy = np.arange(len(cats))
    axL.barh(yy - 0.18, [r["bm25_puro"] for r in cat_rows], height=0.34, color=slate, label="BM25 Puro")
    axL.barh(yy + 0.18, [r["hybrid"] for r in cat_rows], height=0.34, color=teal, label="Híbrido RRF + Ciclo")
    axL.set_yticks(yy)
    axL.set_yticklabels(cats, fontsize=8.5)
    axL.set_xlim(0, 1.0)
    axL.set_xlabel("nDCG@6 médio")
    axL.set_title("(a) nDCG@6 por categoria temática", fontsize=9.5, fontweight="bold")
    axL.legend(frameon=False, fontsize=8, loc="lower right")
    axL.grid(axis="x", linestyle="--", alpha=0.35)

    axR.hist(oos_out_test, bins=7, alpha=0.75, color=amber, label="Fora do escopo (n=6)")
    axR.hist(oos_in_test, bins=7, alpha=0.75, color=navy, label="No escopo (n=24)")
    axR.axvline(tau_star, color="#B91C1C", linestyle="--", linewidth=1.6, label=f"τ* = {tau_star:.2f}")
    axR.set_xlabel("Similaridade cosseno top-1")
    axR.set_ylabel("Frequência (teste retido)")
    axR.set_title("(b) Separação OOS no teste retido", fontsize=9.5, fontweight="bold")
    axR.legend(frameon=False, fontsize=7.5, loc="upper left")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig3_categories_oos.pdf")
    fig.savefig(FIG_DIR / "fig3_categories_oos.png", dpi=220)
    plt.close(fig)


def main() -> None:
    rng = np.random.default_rng(SEED)
    chunks = json.loads(CHUNKS_PATH.read_text(encoding="utf-8"))["chunks"]
    bench = json.loads(BENCH_PATH.read_text(encoding="utf-8"))
    emb_f32 = np.load(CORPUS_EMB_PATH)["embeddings"].astype(np.float32)
    assert emb_f32.shape[0] == len(chunks), "Mismatch between chunks and embeddings"

    # Valida que toda query tem pelo menos 1 chunk real no corpus
    for q in bench["in_scope"]:
        matches = sum(1 for c in chunks if is_rel(c, q["gold"]))
        assert matches > 0, f"Query {q['id']} has ZERO matching chunks for gold={q['gold']}"
    print(f"Validated all {len(bench['in_scope'])} in-scope gold labels against {len(chunks)} chunks.")

    all_q_texts = {q["id"]: q["question"] for q in bench["in_scope"]}
    all_q_texts.update({q["id"]: q["question"] for q in bench["out_of_scope"]})
    q_embs = get_query_embeddings(all_q_texts)

    bm25 = BM25(chunks)
    bm25_raw = BM25(chunks)  # sem expansão bilíngue nem roteamento

    methods = ["BM25_Puro", "BM25_Bilingue_Ciclo", "Dense_MiniLM_384", "Hybrid_RRF_Ciclo"]
    per_q = {m: [] for m in methods}

    for q in bench["in_scope"]:
        qid = q["id"]
        qtxt = q["question"]
        cyc = detect_cycle(qtxt)
        want_draft = any(w in norm(qtxt) for w in ("rascunho", "minuta", "2019", "draft"))

        # 1. BM25 Puro (sem glossário, sem ciclo)
        r_raw = bm25_raw.score_all(qtxt, chunks, cycle_filter="")
        idx_raw = [i for i, _ in r_raw]
        per_q["BM25_Puro"].append({"id": qid, "cat": q["category"], **metrics_for_ranking(idx_raw, chunks, q["gold"], q["expected_cycle"])})

        # 2. BM25 Bilíngue + Ciclo
        q_exp = expand_query(qtxt)
        r_bi = bm25.score_all(q_exp, chunks, cycle_filter=cyc)
        if len(r_bi) < 6:
            r_bi = bm25.score_all(q_exp, chunks, cycle_filter="")
        adj_bi = []
        for i, sc in r_bi[:CANDIDATES]:
            mult = 1.18 if (cyc and chunks[i]["cycle"] == cyc) else 1.0
            if chunks[i]["is_draft"] and not want_draft:
                mult *= 0.88
            adj_bi.append((i, sc * mult))
        adj_bi.sort(key=lambda x: x[1], reverse=True)
        idx_bi = [i for i, _ in adj_bi]
        per_q["BM25_Bilingue_Ciclo"].append({"id": qid, "cat": q["category"], **metrics_for_ranking(idx_bi, chunks, q["gold"], q["expected_cycle"])})

        # 3. Dense MiniLM-384
        qv = q_embs[qid]
        dots = emb_f32 @ qv
        order_d = np.argsort(-dots)
        idx_d = [int(i) for i in order_d[:CANDIDATES]]
        per_q["Dense_MiniLM_384"].append({"id": qid, "cat": q["category"], **metrics_for_ranking(idx_d, chunks, q["gold"], q["expected_cycle"])})

        # 4. Hybrid RRF + Ciclo (Dense + BM25 Bilíngue)
        d_filtered = [(int(i), float(dots[i])) for i in order_d if (not cyc or chunks[i]["cycle"] in (cyc, "2000-2025"))]
        if len(d_filtered) < 6:
            d_filtered = [(int(i), float(dots[i])) for i in order_d]
        rrf: dict[int, float] = {}
        for lst in (r_bi[:CANDIDATES], d_filtered[:CANDIDATES]):
            for rank, (i, sc) in enumerate(lst):
                if sc > 0:
                    rrf[i] = rrf.get(i, 0.0) + 1.0 / (RRF_K + rank + 1)
        fused = []
        for i, sc in rrf.items():
            mult = 1.18 if (cyc and chunks[i]["cycle"] == cyc) else 1.0
            if chunks[i]["is_draft"] and not want_draft:
                mult *= 0.88
            fused.append((i, sc * mult))
        fused.sort(key=lambda x: x[1], reverse=True)
        idx_h = [i for i, _ in fused]
        per_q["Hybrid_RRF_Ciclo"].append({"id": qid, "cat": q["category"], **metrics_for_ranking(idx_h, chunks, q["gold"], q["expected_cycle"])})

    # RQ1 Summary + Statistical tests
    rq1_summary = []
    print("\n=== RQ1: MULTI-CYCLE RETRIEVAL (48 PT queries, k=6) ===")
    for m in methods:
        row = {"method": m}
        for met in ("hit", "mrr", "ndcg", "doc_acc1", "cyc_acc1"):
            mean, lo, hi = boot_ci([r[met] for r in per_q[m]], rng)
            row[f"{met}_mean"], row[f"{met}_lo"], row[f"{met}_hi"] = round(mean, 4), round(lo, 4), round(hi, 4)
        rq1_summary.append(row)
        print(f"{m:22s} | Hit@6={row['hit_mean']:.3f} | MRR@6={row['mrr_mean']:.3f} | nDCG@6={row['ndcg_mean']:.3f} | Doc@1={row['doc_acc1_mean']:.3f} | Cycle@1={row['cyc_acc1_mean']:.3f}")

    with (EVAL_DIR / "results_rq1_summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rq1_summary[0].keys()))
        w.writeheader()
        w.writerows(rq1_summary)

    # Paired Wilcoxon tests vs Hybrid_RRF_Ciclo (nDCG@6 & MRR@6)
    contrasts = [
        ("Hybrid_RRF_Ciclo", "BM25_Puro", "ndcg"),
        ("Hybrid_RRF_Ciclo", "BM25_Bilingue_Ciclo", "ndcg"),
        ("Hybrid_RRF_Ciclo", "Dense_MiniLM_384", "ndcg"),
        ("Hybrid_RRF_Ciclo", "BM25_Puro", "mrr"),
        ("Hybrid_RRF_Ciclo", "BM25_Bilingue_Ciclo", "mrr"),
        ("Hybrid_RRF_Ciclo", "Dense_MiniLM_384", "mrr"),
    ]
    raw_ps = []
    stat_rows = []
    for a, b, met in contrasts:
        va = np.array([r[met] for r in per_q[a]])
        vb = np.array([r[met] for r in per_q[b]])
        _, pval = stats.wilcoxon(va, vb) if not np.allclose(va, vb) else (0.0, 1.0)
        raw_ps.append(float(pval))
        mean_d, lo_d, hi_d = boot_ci((va - vb).tolist(), rng)
        stat_rows.append({"a": a, "b": b, "metric": met, "mean_a": round(float(va.mean()), 4), "mean_b": round(float(vb.mean()), 4), "delta": round(mean_d, 4), "ci_lo": round(lo_d, 4), "ci_hi": round(hi_d, 4), "p_raw": float(pval)})
    for r, ph in zip(stat_rows, holm_adjust(raw_ps)):
        r["p_holm"] = round(ph, 6)
        r["p_raw"] = round(r["p_raw"], 6)
    with (EVAL_DIR / "results_rq1_stats.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(stat_rows[0].keys()))
        w.writeheader()
        w.writerows(stat_rows)

    # Category breakdown
    cat_labels = {
        "C1_Historico_MultiCiclo": "C1 Histórico\n(2000–2025)",
        "C2_Metodologia_Variaveis": "C2 Metodologia\ne Variáveis",
        "C3_Matrizes_CrossLingual": "C3 Matrizes\nPT→EN",
        "C4_Versao_e_Equidade": "C4 Versão e\nEquidade",
    }
    cat_rows = []
    for cat in cat_labels:
        r_raw = [r["ndcg"] for r in per_q["BM25_Puro"] if r["cat"] == cat]
        r_hyb = [r["ndcg"] for r in per_q["Hybrid_RRF_Ciclo"] if r["cat"] == cat]
        r_den = [r["ndcg"] for r in per_q["Dense_MiniLM_384"] if r["cat"] == cat]
        cat_rows.append({"category": cat, "category_short": cat_labels[cat], "bm25_puro": round(float(np.mean(r_raw)), 4), "dense": round(float(np.mean(r_den)), 4), "hybrid": round(float(np.mean(r_hyb)), 4)})
    with (EVAL_DIR / "results_categories.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(cat_rows[0].keys()))
        w.writeheader()
        w.writerows(cat_rows)

    # RQ2: Static storage compression (exact serialized byte measurements)
    def eval_matrix(mat_use: np.ndarray, q_dim: int | None = None) -> tuple[float, float, float]:
        hits, mrrs, ndcgs = [], [], []
        for q in bench["in_scope"]:
            qtxt = q["question"]
            cyc = detect_cycle(qtxt)
            want_draft = any(w in norm(qtxt) for w in ("rascunho", "minuta", "2019", "draft"))
            qv = q_embs[q["id"]]
            if q_dim is not None:
                qv = qv[:q_dim].copy()
                qv /= np.linalg.norm(qv) or 1.0
            dots = mat_use @ qv
            order_d = np.argsort(-dots)
            d_f = [(int(i), float(dots[i])) for i in order_d if (not cyc or chunks[i]["cycle"] in (cyc, "2000-2025"))]
            if len(d_f) < 6:
                d_f = [(int(i), float(dots[i])) for i in order_d]
            r_bi = bm25.score_all(expand_query(qtxt), chunks, cycle_filter=cyc)
            if len(r_bi) < 6:
                r_bi = bm25.score_all(expand_query(qtxt), chunks, cycle_filter="")
            rrf: dict[int, float] = {}
            for lst in (r_bi[:CANDIDATES], d_f[:CANDIDATES]):
                for rank, (i, sc) in enumerate(lst):
                    if sc > 0:
                        rrf[i] = rrf.get(i, 0.0) + 1.0 / (RRF_K + rank + 1)
            fused = []
            for i, sc in rrf.items():
                mult = 1.18 if (cyc and chunks[i]["cycle"] == cyc) else 1.0
                if chunks[i]["is_draft"] and not want_draft:
                    mult *= 0.88
                fused.append((i, sc * mult))
            fused.sort(key=lambda x: x[1], reverse=True)
            m = metrics_for_ranking([i for i, _ in fused], chunks, q["gold"], q["expected_cycle"])
            hits.append(m["hit"]); mrrs.append(m["mrr"]); ndcgs.append(m["ndcg"])
        return float(np.mean(hits)), float(np.mean(mrrs)), float(np.mean(ndcgs))

    json_f32_bytes = json.dumps([[round(float(x), 4) for x in v] for v in emb_f32]).encode("utf-8")
    bin_f32_bytes = emb_f32.tobytes()
    int8_384 = np.clip(np.rint(emb_f32 * 127.0), -127, 127).astype(np.int8)
    mat_384_i8 = int8_384.astype(np.float32) / 127.0
    m128 = emb_f32[:, :128].copy()
    m128 /= np.linalg.norm(m128, axis=1, keepdims=True)
    int8_128 = np.clip(np.rint(m128 * 127.0), -127, 127).astype(np.int8)
    mat_128_i8 = int8_128.astype(np.float32) / 127.0

    rq2_specs = [
        ("384d Float32\nJSON", json_f32_bytes, emb_f32, None),
        ("384d Float32\nBinário", bin_f32_bytes, emb_f32, None),
        ("384d Int8 Bin.\n(Produção)", int8_384.tobytes(), mat_384_i8, None),
        ("128d Int8 Bin.\n(Truncado)", int8_128.tobytes(), mat_128_i8, 128),
    ]
    rq2_rows = []
    print("\n=== RQ2: CLIENT PAYLOAD COMPRESSION (1,487 chunks) ===")
    for fmt, blob, mat_use, qd in rq2_specs:
        h, mr, nd = eval_matrix(mat_use, qd)
        raw_kb = len(blob) / 1024.0
        gz_kb = len(gzip.compress(blob, compresslevel=6)) / 1024.0
        rq2_rows.append({"format": fmt, "format_clean": fmt.replace("\n", " "), "raw_kb": round(raw_kb, 1), "gzip_kb": round(gz_kb, 1), "hit_mean": round(h, 4), "mrr_mean": round(mr, 4), "ndcg_mean": round(nd, 4)})
        print(f"{fmt.replace(chr(10),' '):26s} | raw={raw_kb:7.1f} KB | gzip={gz_kb:6.1f} KB | Hit@6={h:.3f} | MRR@6={mr:.3f} | nDCG@6={nd:.3f}")
    with (EVAL_DIR / "results_rq2_compression.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rq2_rows[0].keys()))
        w.writeheader()
        w.writerows(rq2_rows)

    # RQ3: Honest 50/50 split OOS separation (calibration -> held-out test)
    in_scores = [float((emb_f32 @ q_embs[q["id"]]).max()) for q in bench["in_scope"]]
    oos_scores = [float((emb_f32 @ q_embs[q["id"]]).max()) for q in bench["out_of_scope"]]

    # Stratified split (even indices -> cal, odd -> test)
    in_cal, in_test = in_scores[0::2], in_scores[1::2]
    oos_cal, oos_test = oos_scores[0::2], oos_scores[1::2]

    # Pick tau* maximizing Youden's J on calibration split ONLY
    best_tau, best_j = 0.5, -1.0
    for tau in np.linspace(0.30, 0.85, 111):
        tpr = sum(s >= tau for s in in_cal) / len(in_cal)
        fpr = sum(s >= tau for s in oos_cal) / len(oos_cal)
        if (tpr - fpr) > best_j:
            best_j, best_tau = tpr - fpr, float(tau)

    auc_all = float(roc_auc_score([1] * len(in_scores) + [0] * len(oos_scores), in_scores + oos_scores))
    auc_test = float(roc_auc_score([1] * len(in_test) + [0] * len(oos_test), in_test + oos_test))
    in_pass_test = sum(s >= best_tau for s in in_test) / len(in_test)
    oos_blk_test = sum(s < best_tau for s in oos_test) / len(oos_test)
    _, p_mw = stats.mannwhitneyu(in_scores, oos_scores, alternative="greater")

    oos_summary = {
        "n_in_total": len(in_scores),
        "n_oos_total": len(oos_scores),
        "in_mean_cos": round(float(np.mean(in_scores)), 4),
        "oos_mean_cos": round(float(np.mean(oos_scores)), 4),
        "roc_auc_full": round(auc_all, 4),
        "roc_auc_test_heldout": round(auc_test, 4),
        "mann_whitney_p": round(float(p_mw), 6),
        "tau_calibrated_on_cal_split": round(best_tau, 3),
        "cal_youden_j": round(float(best_j), 4),
        "test_in_scope_pass_rate": round(float(in_pass_test), 4),
        "test_oos_block_rate": round(float(oos_blk_test), 4),
    }
    (EVAL_DIR / "results_rq3_oos.json").write_text(json.dumps(oos_summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n=== RQ3: HONEST CALIBRATION/TEST OOS SEPARATION ===")
    print(json.dumps(oos_summary, indent=2))

    make_figures(rq1_summary, rq2_rows, cat_rows, in_test, oos_test, best_tau)
    print(f"Saved figures to {FIG_DIR}")


if __name__ == "__main__":
    main()
