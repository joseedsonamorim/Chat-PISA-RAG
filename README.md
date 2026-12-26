# Chat PISA-RAG · Caderno de Consulta aos Manuais Oficiais (2000–2025)

[![License: MIT](https://img.shields.io/badge/License-MIT-162447.svg)](LICENSE) [![Acervo: 11 fontes](https://img.shields.io/badge/Acervo-11%20fontes%20(1.487%20trechos)-C97A10.svg)](docs/data/catalog_manifest.json) [![Dados Compactos](https://img.shields.io/badge/GitHub%20Pages-%3C%201%20MB%20gzip-0F766E.svg)](docs/data/)

Plataforma aberta de **Recuperação Aumentada por Geração (RAG)** para consulta em português aos manuais, relatórios nacionais e séries históricas oficiais do PISA (2000 a 2025), com citações clicáveis e links diretos para os PDFs da OCDE e do INEP.

- **Autor:** José Edson Amorim Sebastião (`joseedson.sebastiao@ufrpe.br`)
- **Disciplina:** Mineração de Texto (PPGIA/UFRPE, 2026.2)
- **Orientador:** Prof. Dr. Rodrigo Lins Rodrigues (PPGIA/UFRPE)
- **Aplicação Web:** https://joseedsonamorim.github.io/Chat-PISA-RAG/
- **Repositório:** https://github.com/joseedsonamorim/Chat-PISA-RAG

## Entregáveis principais

| Entregável | Arquivo ou link | Descrição |
| :--- | :--- | :--- |
| **Aplicação Web Interativa** | https://joseedsonamorim.github.io/Chat-PISA-RAG/ | Interface em três abas (`Consulta RAG`, `Ciclos e Séries (2000–2025)` e `Acervo Oficial (PDFs)`), com citações clicáveis. |
| **Relatório Técnico do Projeto** | [`Relatorio_Projeto_Chat_PISA_RAG.pdf`](Relatorio_Projeto_Chat_PISA_RAG.pdf) | Documentação técnica completa da versão inicial do projeto. |
| **Apresentação (5 Slides)** | [`Apresentacao_Pitch_Chat_PISA_RAG.pptx`](Apresentacao_Pitch_Chat_PISA_RAG.pptx) | Síntese objetiva em 5 slides apresentada na disciplina. |
| **Benchmark Multi-Ciclo** | [`evaluation/run_benchmark.py`](evaluation/run_benchmark.py) | Avaliação reprodutível com 60 consultas em português sobre 1.487 trechos oficiais. |
| **Pesquisa Associada** | [`docs/data/pisa_historico.json`](docs/data/pisa_historico.json) | Estatísticas agregadas de resiliência criativa em 6 países (sem microdados individuais, conforme a LGPD). |

## O que a plataforma oferece

1. **Consulta RAG com citação de página:** permite perguntar em português sobre qualquer edição entre 2000 e 2025, regras psicométricas (`PV`, `BRR`, `ESCS`, `MST`) e resultados brasileiros. Cada citação azul abre o trecho exato no painel lateral com link para o PDF oficial e cópia pronta em ABNT.
2. **Ciclos e Séries (2000–2025):** reúne a linha do tempo das 9 edições, gráfico interativo Brasil versus média da OCDE em Matemática, Leitura e Ciências, guia metodológico para pesquisadores e tabela agregada de resiliência criativa no PISA 2022.
3. **Acervo Oficial (PDFs):** organiza 10 PDFs oficiais do INEP e da OCDE (2012, 2015, 2018, 2019 preliminar, 2022 e 2025) mais a síntese histórica estruturada, com hash SHA-256 e filtragem automática de páginas de bibliografia.

## Modos de funcionamento

- **Modo Documental (zero chave):** roda direto no GitHub Pages com busca lexical bilíngue via MiniSearch, glossário técnico português/inglês e roteamento automático por ciclo.
- **Busca semântica neural no navegador (opcional):** ativável pelo usuário em "Modo Documental" no cabeçalho. Carrega o índice binário `embeddings_384_int8.bin` (558 KB bruto, 362 KB gzipado) junto ao modelo `paraphrase-multilingual-MiniLM-L12-v2` via WebAssembly.
- **Síntese com IA (`gemini-2.5-flash`):** aceita chave gratuita do Google AI Studio salva somente no `localStorage` do navegador, proxy Cloudflare (`proxy/cloudflare_worker.js`) ou servidor local (`scripts/serve_local.py`).

## Estrutura do repositório

```text
Chat-PISA-RAG/
├── .github/workflows/sync_pisa_docs.yml    # Sincronização e rebuild semanal
├── Apresentacao_Pitch_Chat_PISA_RAG.pptx   # Apresentação em 5 slides
├── Relatorio_Projeto_Chat_PISA_RAG.pdf     # Relatório técnico em PDF
├── Relatorio_Projeto_Chat_PISA_RAG.md      # Fonte Markdown do relatório
├── data/                                   # PDF de referência e raw_pdfs/ (ignorado no Git)
├── docs/                                   # Aplicação estática (GitHub Pages)
│   ├── index.html, style.css, app.js
│   ├── vendor/minisearch.min.js
│   └── data/
│       ├── catalog_manifest.json           # Metadados, páginas e SHA-256
│       ├── chunks.json                     # 1.487 passagens (553 KB gzip)
│       ├── embeddings_384_int8.bin         # Vetores Int8 (362 KB gzip)
│       └── pisa_historico.json             # Linha do tempo e séries 2000–2025
├── evaluation/
│   ├── benchmark_queries_chat_pisa.json    # 60 consultas auditadas (48 no escopo + 12 fora)
│   ├── run_benchmark.py                    # Benchmark reprodutível (RQ1, RQ2 e RQ3)
│   ├── run_generation_eval.py              # Avaliação opcional com Gemini API
│   └── figures/                            # Gráficos gerados em PDF e PNG
├── proxy/cloudflare_worker.js              # Proxy serverless opcional com CORS restrito
└── scripts/
    ├── pisa_catalog.py                     # Catálogo canônico das fontes oficiais
    ├── sync_pisa_docs.py                   # Download verificado por SHA-256
    ├── build_historical_data.py            # Gerador das séries e guia 2000–2025
    ├── build_index.py                      # Ingestão, filtragem e embeddings Int8
    ├── rag_utils.py                        # Extração e segmentação de PDFs
    └── serve_local.py                      # Servidor local com /api/embed e PDFs locais
```

## Como executar localmente

```bash
# 1. Baixar PDFs oficiais públicos do INEP (opcional se já presentes)
PYTHONPATH=scripts .venv/bin/python scripts/sync_pisa_docs.py

# 2. Reconstruir a síntese histórica e o índice compacto com embeddings locais
PYTHONPATH=scripts .venv/bin/python scripts/build_index.py --provider local

# 3. Subir a aplicação em http://127.0.0.1:8765
PYTHONPATH=scripts .venv/bin/python scripts/serve_local.py

# 4. Reproduzir o benchmark completo (RQ1, RQ2, RQ3) e as figuras
.venv/bin/python evaluation/run_benchmark.py
```

## Licença e direitos autorais

O código-fonte deste projeto usa licença MIT (`LICENSE`). Os relatórios, matrizes e notas técnicas indexados pertencem à OCDE e ao INEP/MEC e são referenciados apenas para pesquisa e ensino.
