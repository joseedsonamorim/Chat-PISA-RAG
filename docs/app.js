/*!
 * Chat PISA-RAG · Caderno de Consulta aos Manuais Oficiais (2000–2025)
 * Copyright (c) 2026 José Edson Sebastião, PPGIA/UFRPE. MIT License (see LICENSE).
 *
 * Arquitetura limpa (sem reinventar a roda):
 *   - Busca lexical bilíngue via MiniSearch + glossário técnico PT <-> EN.
 *   - Busca vetorial multilíngue compacta (embeddings_384_int8.bin) via RRF (k=60)
 *     quando executada com `/api/embed` local.
 *   - Roteamento automático por ciclo (2000–2025) e filtro manual por fonte.
 *   - Síntese real com Gemini 2.5 Flash em streaming via servidor local, proxy
 *     Cloudflare ou chave BYOK do próprio usuário (salva apenas em localStorage).
 *   - Modo Documental transparente quando nenhuma chave de IA está configurada.
 */
"use strict";

const PROXY_URL = ""; // Opcional: URL do Cloudflare Worker
const GEN_MODEL = "gemini-2.5-flash";
const TOP_K = 6;
const CANDIDATES = 30;
const RRF_K = 60;
const HISTORY_TURNS = 4;
const LS_KEY = "chat_pisa_rag_gemini_key";
const LS_NEURAL = "chat_pisa_rag_browser_neural";

const SYSTEM_PROMPT = `Você é um pesquisador especialista no PISA (OCDE/INEP), ajudando estudantes, professores e pesquisadores em português do Brasil.

Regras de clareza e rigor:
1. Escreva em português claro, direto e acessível a qualquer leitor. Evite jargões desnecessários e explique siglas na primeira menção.
2. Responda EXCLUSIVAMENTE com base nas passagens numeradas [Cxxxx] ou [Hxx] fornecidas no CONTEXTO.
3. Coloque a citação entre colchetes logo após a afirmação que ela sustenta, ex.: "... [C0042]" ou "... [H10]". Nunca invente códigos ou fatos fora do contexto.
4. Respeite o ciclo/ano da pergunta. Se uma passagem for de rascunho (ex.: Third Draft 2019), avise explicitamente que se trata de versão preliminar anterior aos resultados finais.
5. Se a resposta não estiver nas passagens fornecidas, diga isso com transparência e indique o que o acervo traz de mais próximo.
6. Não use travessões (— ou --). Prefira vírgula ou ponto final.`;

/* Glossário bilíngue enxuto para conectar perguntas em português aos manuais em inglês */
const PISA_GLOSSARY = [
  ["pensamento criativo", "creative thinking"],
  ["criatividade", "creativity creative"],
  ["resiliencia", "resilience resilient"],
  ["matematica", "mathematics mathematical literacy"],
  ["leitura", "reading literacy"],
  ["ciencias", "science scientific literacy"],
  ["letramento financeiro", "financial literacy"],
  ["valores plausiveis", "plausible values pv"],
  ["pesos replicados", "replicate weights brr fay"],
  ["amostragem", "sampling sample design"],
  ["nivel de proficiencia", "proficiency level"],
  ["niveis de proficiencia", "proficiency levels"],
  ["rubrica", "scoring rubric coding guide"],
  ["pontuacao", "scoring credit"],
  ["socioeconomico", "escs socioeconomic status"],
  ["autoeficacia", "self-efficacy"],
  ["questionario", "context questionnaire"],
  ["expressao visual", "visual expression"],
  ["expressao escrita", "written expression"],
  ["resolucao de problemas", "problem solving"],
  ["adaptativo", "multistage adaptive mst"],
  ["computacional", "computational digital world"],
];

const STOP_PT = new Set([
  "como", "quais", "qual", "que", "sao", "para", "pelo", "pela", "dos", "das",
  "uma", "uns", "umas", "por", "com", "sem", "sob", "sobre", "entre", "mais",
  "menos", "muito", "isso", "isto", "esse", "essa", "este", "esta", "foi",
  "ser", "tem", "são", "onde", "quando", "porque", "nao", "não", "dos", "nos",
]);

const STARTERS = [
  { tag: "Série Histórica", q: "Como evoluiu o Brasil em Matemática, Leitura e Ciências de 2000 a 2025?" },
  { tag: "PISA 2025", q: "Quais foram os resultados do Brasil no PISA 2025 e qual era o domínio inovador?" },
  { tag: "Pensamento Criativo", q: "Como o PISA define pensamento criativo e quais são seus quatro domínios?" },
  { tag: "Metodologia", q: "Por que o PISA usa valores plausíveis (PV) e pesos replicados BRR de Fay?" },
  { tag: "PISA 2018", q: "O que foi o teste adaptativo multiestágio (MST) introduzido no PISA 2018?" },
  { tag: "Equidade & Dados", q: "Quais são os dados agregados de resiliência criativa no PISA 2022 entre os 6 países?" },
];

const state = {
  manifest: null,
  historico: null,
  chunks: [],
  chunkMap: new Map(),
  docMap: new Map(),
  miniSearch: null,
  embeddingsInt8: null,
  embedDim: 0,
  localProxy: false,
  localEmbed: false,
  localPdfs: new Set(),
  userApiKey: localStorage.getItem(LS_KEY) || "",
  browserNeural: localStorage.getItem(LS_NEURAL) === "1",
  browserExtractor: null,
  embeddingsFile: "",
  activeInspectorDoc: "",
  activeChunkId: "",
  retrievedIds: new Set(),
  selectedCycle: "2025",
  selectedSubject: "math",
  history: [],
};

const $ = (id) => document.getElementById(id);
const norm = (s) =>
  String(s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
const esc = (t) =>
  String(t || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

function pdfUrlForChunk(chunk) {
  if (state.localPdfs.has(chunk.doc_id)) {
    return `/local-pdfs/${chunk.doc_id}#page=${chunk.page}`;
  }
  if (chunk.supports_page_anchor && chunk.official_url.toLowerCase().endsWith(".pdf")) {
    return `${chunk.official_url}#page=${chunk.page}`;
  }
  return chunk.official_url;
}

function pdfUrlForDoc(doc) {
  if (state.localPdfs.has(doc.doc_id)) {
    return `/local-pdfs/${doc.doc_id}`;
  }
  return doc.official_url;
}

function formatAbnt(chunk) {
  const org = chunk.source_org || "OECD";
  const year = chunk.year_published || chunk.cycle;
  const pageInfo = chunk.doc_type === "Séries e Guia Metodológico" ? `seção "${chunk.section}"` : `p. ${chunk.page}`;
  return `${org}. ${chunk.doc_title}. ${year}. (${pageInfo}). Disponível em: ${chunk.official_url}`;
}

function hasLiveLlm() {
  return Boolean(state.localProxy || PROXY_URL || state.userApiKey);
}

function llmSourceName() {
  if (state.localProxy) return "Servidor local";
  if (PROXY_URL) return "Proxy Cloudflare";
  if (state.userApiKey) return "Chave própria";
  return "";
}

function updateAiStatusUi() {
  const pill = $("open-ai-settings");
  const label = $("status-label");
  if (hasLiveLlm()) {
    pill.classList.add("live");
    label.textContent = `IA Ativa (${llmSourceName()})`;
  } else {
    pill.classList.remove("live");
    label.textContent = "Modo Documental";
  }
  const modeBits = [];
  if (state.localEmbed) modeBits.push("Híbrido (MiniSearch + MiniLM-L12 Int8 local)");
  else if (state.browserNeural) modeBits.push("Híbrido no navegador (MiniSearch + MiniLM-L12 WebAssembly)");
  else modeBits.push("Lexical Bilíngue (MiniSearch + Glossário PISA)");
  if (hasLiveLlm()) modeBits.push(`Gemini 2.5 Flash (${llmSourceName()})`);
  else modeBits.push("Configure uma chave gratuita em 'Modo Documental' para síntese com IA");
  $("engine-info").textContent = modeBits.join(" · ");
}

/* ---------- Carregamento ---------- */
async function detectLocalServer() {
  try {
    const r = await fetch("/api/status");
    if (!r.ok) return;
    const j = await r.json();
    state.localProxy = Boolean(j.proxy);
    state.localEmbed = Boolean(j.local_embed);
    state.localPdfs = new Set(j.local_pdfs || []);
  } catch {
    /* GitHub Pages estático */
  }
}

function buildMiniSearch(chunks) {
  if (typeof MiniSearch === "undefined") return null;
  const ms = new MiniSearch({
    idField: "id",
    fields: ["text", "pt", "section", "doc_title", "cycle", "domain"],
    storeFields: ["id"],
    processTerm: (term) => {
      const n = norm(term).replace(/[^a-z0-9]/g, "");
      if (n.length < 2 || STOP_PT.has(n)) return null;
      return n;
    },
    searchOptions: {
      boost: { section: 2.2, cycle: 2.5, pt: 1.8, doc_title: 1.2, text: 1.0 },
      prefix: true,
      fuzzy: 0.12,
    },
  });
  ms.addAll(chunks.map((c) => ({ ...c, pt: c.pt || "" })));
  return ms;
}

async function init() {
  await detectLocalServer();
  const [manifestRes, histRes, chunksRes] = await Promise.all([
    fetch("data/catalog_manifest.json"),
    fetch("data/pisa_historico.json"),
    fetch("data/chunks.json"),
  ]);
  state.manifest = await manifestRes.json();
  state.historico = await histRes.json();
  const chunkPayload = await chunksRes.json();

  state.chunks = chunkPayload.chunks || [];
  state.embedDim = chunkPayload.embed_dim || 384;
  state.embeddingsFile = chunkPayload.embeddings_file || "";
  state.chunks.forEach((c) => state.chunkMap.set(c.id, c));
  (state.manifest.documents || []).forEach((d) => state.docMap.set(d.doc_id, d));
  state.miniSearch = buildMiniSearch(state.chunks);

  // Carrega binário Int8 se servidor local OU busca neural no navegador estiver ativa
  if ((state.localEmbed || state.browserNeural) && state.embeddingsFile) {
    await ensureEmbeddingsLoaded();
  }

  renderHeroStats();
  renderStarters();
  populateInspectorDocs();
  renderHistoricalPanel();
  renderLibrary();
  updateAiStatusUi();
}

/* ---------- Busca Bilíngue, Roteamento de Ciclo e RRF ---------- */
function expandQuery(q) {
  const nq = norm(q);
  const extras = [];
  for (const [pt, en] of PISA_GLOSSARY) {
    if (nq.includes(pt)) extras.push(en);
  }
  return extras.length ? `${q} ${extras.join(" ")}` : q;
}

function detectCycleInQuery(q) {
  const m = String(q).match(/\b(2000|2003|2006|2009|2012|2015|2018|2022|2025)\b/);
  return m ? m[1] : "";
}

function matchesFilters(chunk, cycleFilter, typeFilter) {
  if (typeFilter && chunk.doc_type !== typeFilter) return false;
  if (cycleFilter) {
    if (chunk.cycle === cycleFilter) return true;
    if (chunk.cycle === "2000-2025") return true;
    return false;
  }
  return true;
}

function sparseSearch(query, cycleFilter, typeFilter, limit = CANDIDATES) {
  const expanded = expandQuery(query);
  if (!state.miniSearch) return [];
  const raw = state.miniSearch.search(expanded, {
    filter: (res) => {
      const c = state.chunkMap.get(res.id);
      return c ? matchesFilters(c, cycleFilter, typeFilter) : false;
    },
  });
  return raw.slice(0, limit).map((r) => ({ id: r.id, score: r.score }));
}

async function ensureEmbeddingsLoaded() {
  if (state.embeddingsInt8 || !state.embeddingsFile) return Boolean(state.embeddingsInt8);
  try {
    const binRes = await fetch(state.embeddingsFile);
    if (binRes.ok) {
      state.embeddingsInt8 = new Int8Array(await binRes.arrayBuffer());
      return true;
    }
  } catch {
    state.localEmbed = false;
  }
  return false;
}

async function getQueryEmbedding(query) {
  if (state.localEmbed) {
    const r = await fetch("/api/embed", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: query }),
    });
    if (r.ok) {
      const { embedding } = await r.json();
      if (Array.isArray(embedding) && embedding.length === state.embedDim) return embedding;
    }
  }
  if (state.browserNeural) {
    if (!state.browserExtractor) {
      const mod = await import("https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.4.0");
      state.browserExtractor = await mod.pipeline(
        "feature-extraction",
        "Xenova/paraphrase-multilingual-MiniLM-L12-v2"
      );
    }
    const out = await state.browserExtractor(query, { pooling: "mean", normalize: true });
    return Array.from(out.data);
  }
  return null;
}

async function denseSearch(query, cycleFilter, typeFilter, limit = CANDIDATES) {
  if ((!state.localEmbed && !state.browserNeural) || !state.embedDim) return [];
  const ok = await ensureEmbeddingsLoaded();
  if (!ok || !state.embeddingsInt8) return [];
  try {
    const embedding = await getQueryEmbedding(query);
    if (!embedding || embedding.length !== state.embedDim) return [];

    const dim = state.embedDim;
    const arr = state.embeddingsInt8;
    const scored = [];
    for (let i = 0; i < state.chunks.length; i++) {
      const c = state.chunks[i];
      if (!matchesFilters(c, cycleFilter, typeFilter)) continue;
      let dot = 0;
      const offset = i * dim;
      for (let j = 0; j < dim; j++) {
        dot += (arr[offset + j] / 127.0) * embedding[j];
      }
      scored.push({ id: c.id, score: dot });
    }
    scored.sort((a, b) => b.score - a.score);
    return scored.slice(0, limit);
  } catch {
    return [];
  }
}

async function retrieve(query) {
  const manualCycle = $("filter-cycle").value;
  const typeFilter = $("filter-type").value;
  const detectedCycle = manualCycle || detectCycleInQuery(query);
  const preferCycleBoost = !manualCycle && Boolean(detectedCycle);

  // Primeiro tenta respeitar o filtro explícito/detectado; se vier vazio, abre busca global
  let sparse = sparseSearch(query, detectedCycle, typeFilter, CANDIDATES);
  let dense = await denseSearch(query, detectedCycle, typeFilter, CANDIDATES);
  if (sparse.length < 3 && dense.length < 3 && preferCycleBoost) {
    sparse = sparseSearch(query, "", typeFilter, CANDIDATES);
    dense = await denseSearch(query, "", typeFilter, CANDIDATES);
  }

  const fused = new Map();
  const addList = (lst, weight = 1.0) => {
    lst.forEach((item, rank) => {
      if (item.score <= 0) return;
      fused.set(item.id, (fused.get(item.id) || 0) + weight / (RRF_K + rank + 1));
    });
  };
  addList(sparse, 1.0);
  addList(dense, 1.0);

  // Pequeno reforço para fontes oficiais finais (evita que rascunho 2019 domine resultado 2022)
  const ranked = Array.from(fused.entries())
    .map(([id, score]) => {
      const c = state.chunkMap.get(id);
      let adj = score;
      if (detectedCycle && c.cycle === detectedCycle) adj *= 1.18;
      if (c.is_draft && !norm(query).includes("rascunho") && !norm(query).includes("2019") && !norm(query).includes("draft")) {
        adj *= 0.88;
      }
      return { chunk: c, score: adj };
    })
    .sort((a, b) => b.score - a.score)
    .slice(0, TOP_K)
    .map((x) => x.chunk);

  return { hits: ranked, usedCycle: detectedCycle, usedHybrid: dense.length > 0 };
}

/* ---------- Geração LLM (Streaming SSE) ou Modo Documental ---------- */
async function callGemini(action, body) {
  let url = "";
  const headers = { "Content-Type": "application/json" };
  if (state.localProxy) {
    url = `/api/gemini/${action}`;
  } else if (PROXY_URL) {
    url = `${PROXY_URL.replace(/\/+$/, "")}/${action}`;
  } else if (state.userApiKey) {
    url = `https://generativelanguage.googleapis.com/v1beta/models/${action}`;
    headers["x-goog-api-key"] = state.userApiKey;
  } else {
    throw new Error("Sem backend de IA configurado");
  }
  const r = await fetch(url, { method: "POST", headers, body: JSON.stringify(body) });
  if (!r.ok) {
    const errTxt = await r.text().catch(() => "");
    throw new Error(`HTTP ${r.status}${errTxt ? `: ${errTxt.slice(0, 140)}` : ""}`);
  }
  return r;
}

const extractStreamText = (j) =>
  j.candidates?.[0]?.content?.parts?.map((p) => p.text || "").join("") || "";

async function generateWithLlm(query, hits, onChunk) {
  const ctx = hits
    .map((c) => {
      const draftNote = c.is_draft ? " [VERSÃO PRELIMINAR / RASCUNHO]" : "";
      const ptNote = c.pt ? `\nResumo PT: ${c.pt}` : "";
      return `[${c.id}] (${c.short_title}, ciclo ${c.cycle}, p. ${c.page}${draftNote})${ptNote}\nTexto: ${c.text}`;
    })
    .join("\n\n---\n\n");

  const contents = [];
  state.history.slice(-HISTORY_TURNS).forEach((h) => {
    contents.push({ role: "user", parts: [{ text: h.q }] });
    contents.push({ role: "model", parts: [{ text: h.a }] });
  });
  contents.push({
    role: "user",
    parts: [{ text: `CONTEXTO:\n${ctx}\n\nPERGUNTA: ${query}` }],
  });

  const resp = await callGemini(`${GEN_MODEL}:streamGenerateContent?alt=sse`, {
    systemInstruction: { parts: [{ text: SYSTEM_PROMPT }] },
    contents,
    generationConfig: { temperature: 0.25 },
  });

  const reader = resp.body.getReader();
  const dec = new TextDecoder();
  let buf = "";
  let full = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    const lines = buf.split("\n");
    buf = lines.pop() || "";
    for (const ln of lines) {
      if (!ln.startsWith("data:")) continue;
      try {
        full += extractStreamText(JSON.parse(ln.slice(5)));
        onChunk(full);
      } catch {
        /* fragmento parcial */
      }
    }
  }
  return full || "Não foi possível gerar uma resposta com o contexto recuperado.";
}

function buildDocumentaryAnswer(query, hits, usedCycle) {
  if (!hits.length) {
    return (
      "Não encontrei trechos diretamente correspondentes nos manuais e dados indexados para essa consulta. " +
      "Tente remover o filtro de ciclo ou reformular com termos como Leitura, Matemática, Ciências, Pensamento Criativo, ESCS, valores plausíveis ou PISA 2022."
    );
  }
  const cycleNote = usedCycle ? ` (foco detectado: PISA ${usedCycle})` : "";
  const lines = [
    `Abaixo estão os trechos mais relevantes recuperados no acervo oficial${cycleNote}. Ative uma chave gratuita do Gemini em **Modo Documental** (topo da tela) para receber uma síntese redigida por IA sobre essas fontes.`,
  ];
  hits.slice(0, 4).forEach((c) => {
    const snippetSource = c.pt ? c.pt : c.text.replace(/\s+/g, " ").trim();
    const snippet = snippetSource.length > 340 ? `${snippetSource.slice(0, 337)}...` : snippetSource;
    const draftWarn = c.is_draft ? " (versão preliminar)" : "";
    const loc = c.doc_type === "Séries e Guia Metodológico" ? `Ficha ${c.id}` : `p. ${c.page}`;
    lines.push(`* **${c.short_title}, ${loc}${draftWarn}:** ${snippet} [${c.id}]`);
  });
  return lines.join("\n\n");
}

/* ---------- Formatação de Mensagens e Citações ---------- */
function formatMarkdown(text) {
  const inline = (s) =>
    esc(s)
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/\*([^*]+)\*/g, "<em>$1</em>")
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\[([CH]\d+(?:\s*,\s*[CH]\d+)*)\]/g, (_, grp) =>
        grp
          .split(/\s*,\s*/)
          .map((id) => {
            const c = state.chunkMap.get(id);
            const label = c
              ? c.doc_type === "Séries e Guia Metodológico"
                ? `${c.short_title}, Ficha ${c.id}`
                : `${c.short_title}, p. ${c.page}`
              : id;
            const title = c
              ? c.doc_type === "Séries e Guia Metodológico"
                ? `Abrir ${c.doc_title} (Ficha ${c.id})`
                : `Abrir ${c.doc_title} (p. ${c.page})`
              : `Ver trecho ${id}`;
            return `<button type="button" class="cite" data-cid="${id}" title="${esc(title)}">${esc(label)}</button>`;
          })
          .join(" ")
      );

  const out = [];
  let inList = false;
  for (const rawLine of String(text).split("\n")) {
    const m = rawLine.match(/^\s*(?:[*-]|\d+\.)\s+(.*)/);
    if (m) {
      if (!inList) {
        out.push("<ul>");
        inList = true;
      }
      out.push(`<li>${inline(m[1])}</li>`);
      continue;
    }
    if (inList) {
      out.push("</ul>");
      inList = false;
    }
    const line = rawLine.trim();
    if (!line || /^---+$/.test(line)) continue;
    const h = line.match(/^#{1,4}\s+(.*)/);
    if (h) {
      out.push(`<h4>${inline(h[1])}</h4>`);
      continue;
    }
    out.push(`<p>${inline(line)}</p>`);
  }
  if (inList) out.push("</ul>");
  return out.join("");
}

function appendSourcesBar(container, hits, answerText) {
  const row = document.createElement("div");
  row.className = "sources-row";
  const lbl = document.createElement("span");
  lbl.className = "sources-label";
  lbl.textContent = "Fontes:";
  row.appendChild(lbl);

  hits.forEach((c) => {
    const pill = document.createElement("div");
    pill.className = `source-pill${c.is_draft ? " draft" : ""}`;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.style.cssText = "border:0;background:transparent;padding:0;cursor:pointer;font:inherit;color:inherit;";
    btn.dataset.cid = c.id;
    btn.textContent =
      c.doc_type === "Séries e Guia Metodológico"
        ? `${c.short_title} · Ficha ${c.id}`
        : `${c.short_title} · p. ${c.page}${c.is_draft ? " (rascunho)" : ""}`;
    const a = document.createElement("a");
    a.href = pdfUrlForChunk(c);
    a.target = "_blank";
    a.rel = "noopener";
    a.textContent = "↗";
    a.title = "Abrir PDF / fonte oficial";
    pill.append(btn, a);
    row.appendChild(pill);
  });
  container.appendChild(row);
}

async function ask(query) {
  if (!state.chunks.length) return;
  $("chat-pane").classList.add("has-messages");

  const u = document.createElement("div");
  u.className = "msg-user";
  u.textContent = query;
  $("chat-log").appendChild(u);

  const bot = document.createElement("article");
  bot.className = "msg-bot";
  const head = document.createElement("div");
  head.className = "msg-bot-head";
  const tag = document.createElement("span");
  tag.className = `mode-tag${hasLiveLlm() ? " llm" : ""}`;
  tag.textContent = hasLiveLlm() ? "Síntese com Gemini 2.5 Flash" : "Consulta Documental Direta";
  const copyBtn = document.createElement("button");
  copyBtn.type = "button";
  copyBtn.className = "copy-ans-btn";
  copyBtn.textContent = "Copiar com referências";
  head.append(tag, copyBtn);

  const bodyEl = document.createElement("div");
  bodyEl.innerHTML = "<p><em>Buscando nos manuais oficiais do PISA...</em></p>";
  bot.append(head, bodyEl);
  $("chat-log").appendChild(bot);
  bot.scrollIntoView({ behavior: "smooth", block: "end" });

  $("chat-send").disabled = true;
  try {
    const { hits, usedCycle, usedHybrid } = await retrieve(query);
    state.retrievedIds = new Set(hits.map((c) => c.id));
    if (hits.length) {
      state.activeInspectorDoc = hits[0].doc_id;
      $("inspector-doc-select").value = hits[0].doc_id;
      renderInspector($("inspector-filter").value);
    }

    let finalText = "";
    if (hasLiveLlm() && hits.length) {
      tag.textContent = usedHybrid
        ? "RAG Híbrido + Gemini 2.5 Flash"
        : "RAG Bilíngue + Gemini 2.5 Flash";
      finalText = await generateWithLlm(query, hits, (partial) => {
        bodyEl.innerHTML = formatMarkdown(partial);
      });
    } else {
      finalText = buildDocumentaryAnswer(query, hits, usedCycle);
      bodyEl.innerHTML = formatMarkdown(finalText);
    }
    bodyEl.innerHTML = formatMarkdown(finalText);
    appendSourcesBar(bot, hits, finalText);

    copyBtn.onclick = () => {
      const refs = hits.map((c) => `- ${formatAbnt(c)}`).join("\n");
      const plain = `${finalText}\n\nReferências:\n${refs}`;
      navigator.clipboard?.writeText(plain).then(() => {
        copyBtn.textContent = "Copiado!";
        setTimeout(() => (copyBtn.textContent = "Copiar com referências"), 1800);
      });
    };

    state.history.push({ q: query, a: finalText });
    bot.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch (err) {
    bodyEl.innerHTML = `<p>Erro ao consultar o modelo: <code>${esc(err.message)}</code>. Verifique sua chave no botão "IA Ativa / Modo Documental" no topo da página.</p>`;
  } finally {
    $("chat-send").disabled = false;
  }
}

/* ---------- Inspetor Lateral de PDF ---------- */
function populateInspectorDocs() {
  const sel = $("inspector-doc-select");
  sel.innerHTML = "";
  (state.manifest.documents || []).forEach((d) => {
    const opt = document.createElement("option");
    opt.value = d.doc_id;
    opt.textContent = `${d.short_title} (${d.cycle})`;
    sel.appendChild(opt);
  });
  state.activeInspectorDoc = state.manifest.documents?.[0]?.doc_id || "";
  sel.value = state.activeInspectorDoc;
  renderInspector("");
}

function renderInspector(filter = "") {
  const reader = $("inspector-reader");
  reader.innerHTML = "";
  const doc = state.docMap.get(state.activeInspectorDoc);
  $("inspector-meta").textContent = doc ? `${doc.chunks} trechos` : "";

  const q = norm(filter);
  const items = state.chunks.filter((c) => {
    if (c.doc_id !== state.activeInspectorDoc) return false;
    if (!q) return true;
    return (
      norm(c.id).includes(q) ||
      String(c.page) === q ||
      norm(c.section).includes(q) ||
      norm(c.text).includes(q) ||
      norm(c.pt || "").includes(q)
    );
  });

  if (!items.length) {
    reader.innerHTML = `<div class="reader-empty">Nenhum trecho encontrado para este filtro.</div>`;
    return;
  }

  // Renderiza até 120 cartões para manter fluidez no navegador
  items.slice(0, 120).forEach((c) => {
    const card = document.createElement("article");
    const isActive = c.id === state.activeChunkId;
    const isRet = state.retrievedIds.has(c.id);
    card.className = `chunk-card${isRet ? " retrieved" : ""}${isActive ? " active" : ""}`;
    card.id = `insp-${c.id}`;

    const isSeries = c.doc_type === "Séries e Guia Metodológico";
    const badgeCls = c.is_draft ? "draft" : isSeries ? "series" : "cycle";
    const badgeTxt = c.is_draft ? "Rascunho" : isSeries ? "Série/Guia" : `PISA ${c.cycle}`;
    const headLabel = isSeries ? `Ficha ${esc(c.id)}` : `${esc(c.id)} · p. ${c.page}`;
    const footLabel = isSeries ? "Abrir fonte oficial ↗" : `Abrir fonte na p. ${c.page} ↗`;

    card.innerHTML = `
      <div class="chunk-head">
        <strong>${headLabel}</strong>
        <span class="chunk-badges">
          <span class="tag ${badgeCls}">${esc(badgeTxt)}</span>
        </span>
      </div>
      ${c.pt ? `<p class="chunk-pt">${esc(c.pt)}</p>` : ""}
      <p class="chunk-text">${esc(c.text)}</p>
      <div class="chunk-foot">
        <a class="chunk-pdf-link" href="${esc(pdfUrlForChunk(c))}" target="_blank" rel="noopener">${footLabel}</a>
      </div>
    `;
    reader.appendChild(card);
  });
}

function focusChunk(chunkId) {
  const c = state.chunkMap.get(chunkId);
  if (!c) return;
  switchTab("chat");
  $("chat-workspace").classList.remove("inspector-hidden");
  $("chat-workspace").classList.add("mobile-inspector-open");
  $("toggle-inspector").classList.add("active");

  state.activeInspectorDoc = c.doc_id;
  state.activeChunkId = c.id;
  $("inspector-doc-select").value = c.doc_id;
  $("inspector-filter").value = "";
  renderInspector("");

  const bar = $("inspector-active-bar");
  bar.classList.remove("hidden");
  const isSeries = c.doc_type === "Séries e Guia Metodológico";
  $("active-cite-title").textContent = isSeries ? `${c.short_title} · Ficha ${c.id}` : `${c.short_title} · Página ${c.page}`;
  $("active-cite-sub").textContent = `${c.source_org} · ${c.section}${c.is_draft ? " · Versão preliminar" : ""}`;
  $("active-pdf-link").href = pdfUrlForChunk(c);
  $("active-pdf-link").textContent = isSeries
    ? "Abrir fonte oficial ↗"
    : state.localPdfs.has(c.doc_id)
      ? `Abrir PDF local p. ${c.page} ↗`
      : `Abrir fonte oficial p. ${c.page} ↗`;
  $("copy-abnt-btn").onclick = () => {
    navigator.clipboard?.writeText(formatAbnt(c)).then(() => {
      $("copy-abnt-btn").textContent = "ABNT copiada!";
      setTimeout(() => ($("copy-abnt-btn").textContent = "Copiar ABNT"), 1600);
    });
  };

  setTimeout(() => {
    const el = document.getElementById(`insp-${chunkId}`);
    if (el) el.scrollIntoView({ behavior: "smooth", block: "center" });
  }, 40);
}

/* ---------- Hero ---------- */
function renderHeroStats() {
  const m = state.manifest;
  const pdfCount = (m.documents || []).filter((d) => d.doc_type !== "Séries e Guia Metodológico").length;
  $("hero-stats").innerHTML = `
    <div class="stat-chip"><strong>9 ciclos</strong> (2000–2025)</div>
    <div class="stat-chip"><strong>${pdfCount}</strong> manuais e relatórios oficiais</div>
    <div class="stat-chip"><strong>${m.total_chunks}</strong> passagens indexadas</div>
    <div class="stat-chip"><strong>${(m.embeddings_bin_bytes / 1024).toFixed(0)} KB</strong> índice vetorial Int8</div>
  `;
}

function renderStarters() {
  const box = $("starters");
  box.innerHTML = "";
  STARTERS.forEach((s) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "starter-btn";
    b.innerHTML = `<span class="starter-tag">${esc(s.tag)}</span><span class="starter-text">${esc(s.q)}</span>`;
    b.onclick = () => ask(s.q);
    box.appendChild(b);
  });
}

/* ---------- Aba 2: Ciclos e Séries do PISA (2000–2025) ---------- */
function renderHistoricalPanel() {
  renderTimeline();
  renderHistoryChart(state.selectedSubject);
  renderHistoryTable();
  renderMethodology();
  renderResilienceTable();
}

function renderTimeline() {
  const pills = $("timeline-pills");
  pills.innerHTML = "";
  state.historico.cycles.forEach((c) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = `cycle-pill${c.year === state.selectedCycle ? " active" : ""}`;
    b.innerHTML = `<strong>${c.year}</strong><span>${esc(c.major_domain)}</span>`;
    b.onclick = () => {
      state.selectedCycle = c.year;
      renderTimeline();
    };
    pills.appendChild(b);
  });

  const active = state.historico.cycles.find((c) => c.year === state.selectedCycle) || state.historico.cycles[0];
  const card = $("cycle-detail-card");
  card.innerHTML = `
    <div class="cycle-detail-top">
      <div>
        <h4>PISA ${esc(active.year)}: foco em ${esc(active.major_domain)}</h4>
        <span style="font-size:12.5px;color:var(--muted);">Fonte: ${esc(active.source)}</span>
      </div>
      <span class="tag cycle">${active.plausible_values} Valores Plausíveis</span>
    </div>
    <div class="cycle-meta-row">
      <span class="tag series">Domínio inovador: ${esc(active.innovative_domain)}</span>
      <span class="tag">Aplicação: ${esc(active.delivery_mode)}</span>
    </div>
    <p style="margin:0 0 10px;line-height:1.6;color:var(--ink);">${esc(active.summary)}</p>
    <ul>${active.highlights.map((h) => `<li>${esc(h)}</li>`).join("")}</ul>
    <div class="cycle-actions">
      <button type="button" class="btn-primary" id="ask-cycle-btn">Perguntar ao Chat sobre o PISA ${esc(active.year)}</button>
      <a class="btn-outline-sm" href="${esc(active.official_url)}" target="_blank" rel="noopener">Abrir fonte oficial ↗</a>
    </div>
  `;
  $("ask-cycle-btn").onclick = () => {
    switchTab("chat");
    $("filter-cycle").value = active.year;
    ask(`Quais são os principais destaques, o domínio inovador e os resultados do Brasil no PISA ${active.year}?`);
  };
}

function renderHistoryChart(subject) {
  const map = {
    math: { label: "Matemática", br: "bra_math", oecd: "oecd_math" },
    reading: { label: "Leitura", br: "bra_reading", oecd: "oecd_reading" },
    science: { label: "Ciências", br: "bra_science", oecd: "oecd_science" },
  };
  const cfg = map[subject] || map.math;
  const rows = state.historico.historical_series;

  const W = 760, H = 260, padL = 52, padR = 26, padT = 28, padB = 40;
  const minY = 320, maxY = 520;
  const xOf = (i) => padL + (i / (rows.length - 1)) * (W - padL - padR);
  const yOf = (v) => padT + ((maxY - v) / (maxY - minY)) * (H - padT - padB);

  const grid = [350, 400, 450, 500]
    .map(
      (v) => `
      <line x1="${padL}" y1="${yOf(v)}" x2="${W - padR}" y2="${yOf(v)}" stroke="#E4E2DA" stroke-dasharray="3 3"/>
      <text x="${padL - 8}" y="${yOf(v) + 4}" text-anchor="end" font-size="11" fill="#687082">${v}</text>`
    )
    .join("");

  const pathFor = (key) => {
    const pts = [];
    rows.forEach((r, i) => {
      if (r[key] != null) pts.push(`${pts.length ? "L" : "M"} ${xOf(i).toFixed(1)} ${yOf(r[key]).toFixed(1)}`);
    });
    return pts.join(" ");
  };

  const dotsFor = (key, color, dy) =>
    rows
      .map((r, i) => {
        if (r[key] == null) return "";
        const x = xOf(i), y = yOf(r[key]);
        return `
          <circle cx="${x}" cy="${y}" r="4.5" fill="${color}" stroke="#fff" stroke-width="1.5"/>
          <text x="${x}" y="${y + dy}" text-anchor="middle" font-size="10.5" font-weight="600" fill="${color}">${r[key]}</text>`;
      })
      .join("");

  const labels = rows
    .map((r, i) => `<text x="${xOf(i)}" y="${H - 14}" text-anchor="middle" font-size="11" font-weight="600" fill="#3D4556">${r.year}</text>`)
    .join("");

  $("history-chart").innerHTML = `
    <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Evolução histórica em ${cfg.label}: Brasil versus Média OCDE">
      ${grid}
      <path d="${pathFor(cfg.oecd)}" fill="none" stroke="#162447" stroke-width="2.5"/>
      <path d="${pathFor(cfg.br)}" fill="none" stroke="#C97A10" stroke-width="2.5"/>
      ${dotsFor(cfg.oecd, "#162447", -10)}
      ${dotsFor(cfg.br, "#C97A10", 17)}
      ${labels}
      <g transform="translate(${padL}, 10)">
        <rect width="12" height="3" y="4" fill="#162447"/>
        <text x="17" y="9" font-size="11.5" font-weight="600" fill="#162447">Média OCDE</text>
        <rect x="112" width="12" height="3" y="4" fill="#C97A10"/>
        <text x="129" y="9" font-size="11.5" font-weight="600" fill="#C97A10">Brasil (${cfg.label})</text>
      </g>
    </svg>
  `;
}

function renderHistoryTable() {
  const tbody = $("history-table").querySelector("tbody");
  tbody.innerHTML = state.historico.historical_series
    .map(
      (r) => `
      <tr>
        <td><strong>${r.year}</strong></td>
        <td>${esc(r.major)}</td>
        <td>${r.bra_reading} / ${r.oecd_reading ?? "n/d"}</td>
        <td>${r.bra_math} / ${r.oecd_math ?? "n/d"}</td>
        <td>${r.bra_science} / ${r.oecd_science ?? "n/d"}</td>
        <td style="font-size:12px;color:var(--muted);">${esc(r.note)}</td>
      </tr>`
    )
    .join("");
}

function renderMethodology() {
  $("methodology-grid").innerHTML = state.historico.methodology_guide
    .map(
      (m) => `
      <article class="info-card">
        <h4>${esc(m.title)}</h4>
        <span class="code-line">${esc(m.code)}</span>
        <p>${esc(m.summary)}</p>
        <div class="tip"><strong>Boa prática:</strong> ${esc(m.best_practice)}</div>
        <div class="info-card-foot"><span>${esc(m.source)}</span></div>
      </article>`
    )
    .join("");
}

function renderResilienceTable() {
  const tbody = $("resilience-table").querySelector("tbody");
  tbody.innerHTML = (state.historico.resilience_2022 || [])
    .map(
      (r) => `
      <tr>
        <td><strong>${esc(r.country)}</strong> (${esc(r.code)})</td>
        <td>${r.n_total.toLocaleString("pt-BR")}</td>
        <td>${r.n_vulnerable.toLocaleString("pt-BR")}</td>
        <td>${r.n_schools}</td>
        <td>${r.q1_escs.toFixed(2)}</td>
        <td>${r.q3_pv.toFixed(1)}</td>
        <td>${r.resilient_def_a_pct.toFixed(1)}%</td>
        <td>${r.oecd_level3_pct.toFixed(1)}%</td>
        <td>${r.oecd_level4_pct.toFixed(1)}%</td>
        <td>${r.roc_local_lr.toFixed(3)}</td>
      </tr>`
    )
    .join("");
}

/* ---------- Aba 3: Biblioteca PDF ---------- */
function renderLibrary() {
  const q = norm($("lib-search").value);
  const cyc = $("lib-cycle").value;
  const docs = (state.manifest.documents || []).filter((d) => {
    if (cyc && d.cycle !== cyc) return false;
    if (!q) return true;
    return norm(`${d.title} ${d.source_org} ${d.domain} ${d.doc_type} ${d.notes}`).includes(q);
  });

  $("library-grid").innerHTML = docs
    .map(
      (d) => `
      <article class="info-card">
        <div class="chunk-badges">
          <span class="tag cycle">${esc(d.cycle)}</span>
          <span class="tag">${esc(d.lang.toUpperCase())}</span>
          <span class="tag">${esc(d.source_org)}</span>
          ${d.is_draft ? '<span class="tag draft">Preliminar / Rascunho</span>' : ""}
        </div>
        <h4>${esc(d.title)}</h4>
        <p>${esc(d.notes || d.domain)}</p>
        <div class="lib-actions">
          <a class="btn-outline-sm" href="${esc(pdfUrlForDoc(d))}" target="_blank" rel="noopener">Abrir PDF oficial ↗</a>
          <button type="button" class="btn-outline-sm" data-open-doc="${esc(d.doc_id)}">Ler trechos (${d.chunks})</button>
        </div>
        <div class="info-card-foot">
          <span>${d.scanned_pages}/${d.total_pdf_pages} p. · ${d.skipped_reference_pages} p. ref. filtradas</span>
          <code>sha:${esc(d.sha256.slice(0, 8))}</code>
        </div>
      </article>`
    )
    .join("");

  $("library-grid").querySelectorAll("[data-open-doc]").forEach((btn) => {
    btn.onclick = () => {
      switchTab("chat");
      state.activeInspectorDoc = btn.dataset.openDoc;
      $("inspector-doc-select").value = state.activeInspectorDoc;
      $("chat-workspace").classList.remove("inspector-hidden");
      $("chat-workspace").classList.add("mobile-inspector-open");
      renderInspector("");
    };
  });
}

/* ---------- Navegação & Eventos ---------- */
function switchTab(name) {
  document.querySelectorAll(".tab").forEach((t) => {
    const active = t.dataset.tab === name;
    t.classList.toggle("active", active);
    t.setAttribute("aria-selected", String(active));
  });
  document.querySelectorAll(".view").forEach((v) => v.classList.toggle("active", v.id === `view-${name}`));
}

document.querySelectorAll(".tab").forEach((t) => {
  t.onclick = () => switchTab(t.dataset.tab);
});
$("brand-home").onclick = (e) => {
  e.preventDefault();
  switchTab("chat");
};

$("subject-switch").addEventListener("click", (e) => {
  const b = e.target.closest("[data-subject]");
  if (!b) return;
  state.selectedSubject = b.dataset.subject;
  $("subject-switch").querySelectorAll(".seg").forEach((s) => s.classList.toggle("active", s === b));
  renderHistoryChart(state.selectedSubject);
});

$("lib-search").oninput = renderLibrary;
$("lib-cycle").onchange = renderLibrary;

$("inspector-doc-select").onchange = (e) => {
  state.activeInspectorDoc = e.target.value;
  renderInspector($("inspector-filter").value);
};
$("inspector-filter").oninput = (e) => renderInspector(e.target.value);

$("toggle-inspector").onclick = () => {
  const ws = $("chat-workspace");
  if (window.innerWidth <= 960) {
    ws.classList.toggle("mobile-inspector-open");
  } else {
    const hidden = ws.classList.toggle("inspector-hidden");
    $("toggle-inspector").classList.toggle("active", !hidden);
  }
};

$("reset-chat").onclick = () => {
  state.history.length = 0;
  state.retrievedIds.clear();
  state.activeChunkId = "";
  $("chat-log").innerHTML = "";
  $("chat-pane").classList.remove("has-messages");
  $("inspector-active-bar").classList.add("hidden");
  renderInspector("");
};

$("chat-log").addEventListener("click", (e) => {
  const el = e.target.closest("[data-cid]");
  if (el) focusChunk(el.dataset.cid);
});

$("chat-form").onsubmit = (e) => {
  e.preventDefault();
  const q = $("chat-input").value.trim();
  if (!q) return;
  $("chat-input").value = "";
  ask(q);
};
$("chat-input").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    $("chat-form").requestSubmit();
  }
});

/* Modais */
$("open-about").onclick = () => $("about-modal").showModal();
$("open-ai-settings").onclick = () => {
  $("api-key-input").value = state.userApiKey;
  $("browser-neural-toggle").checked = state.browserNeural;
  $("ai-modal-status").textContent = state.userApiKey
    ? "Uma chave está salva localmente neste navegador."
    : "";
  $("neural-toggle-status").textContent = state.localEmbed
    ? "Servidor local ativo: busca neural já roda via Python (/api/embed)."
    : state.browserNeural
      ? "Busca neural WebAssembly habilitada neste navegador."
      : "";
  $("ai-modal").showModal();
};
document.querySelectorAll("[data-close]").forEach((b) => {
  b.onclick = () => $(b.dataset.close).close();
});
document.querySelectorAll(".modal").forEach((m) => {
  m.onclick = (e) => {
    if (e.target === m) m.close();
  };
});
$("ai-key-form").onsubmit = (e) => {
  e.preventDefault();
  const val = $("api-key-input").value.trim();
  if (!val) {
    $("ai-modal-status").textContent = "Informe uma chave válida (começando com AIza...).";
    return;
  }
  state.userApiKey = val;
  localStorage.setItem(LS_KEY, val);
  updateAiStatusUi();
  $("ai-modal-status").textContent = "Chave salva neste navegador. IA ativada!";
  setTimeout(() => $("ai-modal").close(), 900);
};
$("clear-api-key").onclick = () => {
  state.userApiKey = "";
  localStorage.removeItem(LS_KEY);
  $("api-key-input").value = "";
  updateAiStatusUi();
  $("ai-modal-status").textContent = "Chave removida. Voltando ao Modo Documental.";
};
$("browser-neural-toggle").onchange = async (e) => {
  state.browserNeural = e.target.checked;
  localStorage.setItem(LS_NEURAL, state.browserNeural ? "1" : "0");
  updateAiStatusUi();
  if (state.browserNeural) {
    $("neural-toggle-status").textContent = "Carregando índice vetorial compacto...";
    await ensureEmbeddingsLoaded();
    $("neural-toggle-status").textContent = "Busca neural habilitada. O modelo WebAssembly será baixado na primeira consulta em modo estático.";
  } else {
    $("neural-toggle-status").textContent = "Desativada. Usando apenas busca lexical bilíngue MiniSearch.";
  }
};

init().catch((err) => {
  $("engine-info").textContent = `Erro ao carregar acervo: ${err.message}`;
});
