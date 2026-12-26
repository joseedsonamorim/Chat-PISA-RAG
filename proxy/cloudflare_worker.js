/**
 * Proxy Serverless para o Chat PISA-RAG (Cloudflare Worker).
 * Copyright (c) 2026 José Edson Sebastião (PPGIA/UFRPE). MIT License (see LICENSE).
 *
 * Permite que visitantes no GitHub Pages utilizem geração Gemini em streaming
 * sem expor a chave do autor no código-fonte público.
 *
 * Configuração no Cloudflare Workers:
 *   1. Secret `GEMINI_API_KEY` com sua chave do Google AI Studio.
 *   2. Atualize `PROXY_URL` em `docs/app.js`.
 */
const ALLOWED_MODELS = new Set([
  "gemini-2.5-flash:generateContent",
  "gemini-2.5-flash:streamGenerateContent",
  "gemini-embedding-001:embedContent",
]);

const ALLOWED_ORIGINS = new Set([
  "https://joseedsonamorim.github.io",
  "http://localhost:8765",
  "http://127.0.0.1:8765",
]);

function corsHeaders(origin) {
  const allowed = ALLOWED_ORIGINS.has(origin) ? origin : "https://joseedsonamorim.github.io";
  return {
    "Access-Control-Allow-Origin": allowed,
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Vary": "Origin",
  };
}

export default {
  async fetch(request, env) {
    const origin = request.headers.get("Origin") || "";
    const headersBase = corsHeaders(origin);

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: headersBase });
    }
    if (request.method !== "POST") {
      return new Response("Method Not Allowed", { status: 405, headers: headersBase });
    }
    if (origin && !ALLOWED_ORIGINS.has(origin)) {
      return new Response("Origin not allowed", { status: 403, headers: headersBase });
    }
    if (!env.GEMINI_API_KEY) {
      return new Response("Server missing GEMINI_API_KEY", { status: 500, headers: headersBase });
    }

    const url = new URL(request.url);
    const action = url.pathname.replace(/^\/+/, "");
    if (!ALLOWED_MODELS.has(action)) {
      return new Response("Forbidden model/action", { status: 403, headers: headersBase });
    }

    const target = `https://generativelanguage.googleapis.com/v1beta/models/${action}${url.search}`;
    const upstream = await fetch(target, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "x-goog-api-key": env.GEMINI_API_KEY,
      },
      body: await request.text(),
    });

    const respHeaders = new Headers(headersBase);
    respHeaders.set("Content-Type", upstream.headers.get("Content-Type") || "application/json");
    return new Response(upstream.body, { status: upstream.status, headers: respHeaders });
  },
};
