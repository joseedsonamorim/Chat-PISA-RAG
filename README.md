# PISA 2022 · Caderno de Consulta aos Manuais (Chat PISA — RAG Híbrido)

[![License: MIT](https://img.shields.io/badge/License-MIT-1E2A78.svg)](LICENSE)
[![Corpus: PISA/OCDE](https://img.shields.io/badge/Corpus-PISA%20%2F%20OCDE%20(224%20chunks)-D9820B.svg)](data/)
[![RAG: Hybrid RRF](https://img.shields.io/badge/RAG-Hybrid%20RRF%20(HitRate%406%20%3D%201.000)-0F8A77.svg)](docs/app.js)
[![Slides: 5 Slides Pitch](https://img.shields.io/badge/Apresenta%C3%A7%C3%A3o-5%20Slides%20(.pptx)-455AEB.svg)](Apresentacao_Pitch_Chat_PISA_RAG.pptx)

**Autor:** José Edson Sebastião (`joseedson.sebastiao@ufrpe.br`) — Mestrando no Programa de Pós-Graduação em Informática Aplicada (PPGIA / UFRPE)  
**Disciplina:** Mineração de Texto (2026.2) — **Prof. Dr. Rafael Ferreira Leite de Mello**  
**Orientador (Dissertação de Mestrado):** **Prof. Dr. Rodrigo Lins Rodrigues** (PPGIA / UFRPE)  
**Repositório Oficial:** [`https://github.com/joseedsonamorim/Chat-PISA-RAG`](https://github.com/joseedsonamorim/Chat-PISA-RAG)  
**Aplicação Web (GitHub Pages):** [`https://joseedsonamorim.github.io/Chat-PISA-RAG/`](https://joseedsonamorim.github.io/Chat-PISA-RAG/)  
**Licença do Código:** MIT License ([`LICENSE`](LICENSE) · [`CITATION.cff`](CITATION.cff))  
**Direitos Autorais do Corpus:** Os documentos indexados pertencem exclusivamente à **OCDE (OECD / PISA)** e ao **INEP/MEC**, sendo utilizados neste projeto estritamente para fins de pesquisa acadêmica, com atribuição explícita de página e passagem.

---

## Entregáveis Principais do Projeto

| Entregável | Arquivo / Link | Descrição |
|---|---|---|
| **Apresentação (5 Slides)** | [`Apresentacao_Pitch_Chat_PISA_RAG.pptx`](Apresentacao_Pitch_Chat_PISA_RAG.pptx) | Apresentação objetiva em 5 slides (1. Introdução; 2. Banco de dados; 3. Algoritmos desenvolvidos; 4. Resultados; 5. Conclusões e lições aprendidas). |
| **Aplicação Web Interativa** | [`https://joseedsonamorim.github.io/Chat-PISA-RAG/`](https://joseedsonamorim.github.io/Chat-PISA-RAG/) | Interface editorial em duas colunas (*Swiss Grid*) com operação *Zero-Key* e citações clicáveis `[Cxx]`. |
| **Relatório Técnico Completo** | [`Relatorio_Projeto_Chat_PISA_RAG.pdf`](Relatorio_Projeto_Chat_PISA_RAG.pdf) · [`.md`](Relatorio_Projeto_Chat_PISA_RAG.md) | Documentação detalhada da arquitetura híbrida, fundamentação matemática e avaliação experimental. |
| **Benchmark de Recuperação** | [`docs/evaluation_benchmark.csv`](docs/evaluation_benchmark.csv) · [`scripts/evaluate_rag.py`](scripts/evaluate_rag.py) | Avaliação separada da recuperação ($k = 6$): comparativo entre **BM25**, **Dense (768d)** e **Hybrid RRF**. |
| **Pesquisa Associada (PISA 2022)** | [`docs/artigo_resiliencia_criativa.pdf`](docs/artigo_resiliencia_criativa.pdf) · [`.docx`](docs/artigo_resiliencia_criativa.docx) · [`Colab (.ipynb)`](docs/Resiliencia_Criativa_PISA2022_Colab.ipynb) | Artigo e notebook reprodutível no Google Colab sobre resiliência criativa sob vulnerabilidade socioeconômica no PISA 2022. |

---

## 1. Introdução e Contextualização do Tema

A interpretação rigorosa das avaliações internacionais do **PISA (*Programme for International Student Assessment*)**, conduzidas pela OCDE, exige consulta constante a manuais metodológicos extensos redigidos em inglês. O uso direto de modelos de linguagem de propósito geral (LLMs abertos) em pesquisa acadêmica apresenta três limitações críticas:
1. **Alucinação factual:** geração de definições ou rubricas plausíveis, porém ausentes do documento oficial;
2. **Contaminação entre edições:** mistura indevida de regras de diferentes ciclos do PISA (2018 vs. 2022);
3. **Falta de rastreabilidade:** ausência do identificador do trecho e do número exato da página do PDF oficial.

O **Chat PISA — RAG Híbrido** resolve esse problema por meio de um sistema de **Recuperação Aumentada por Geração (*Retrieval-Augmented Generation* — RAG)** em **domínio estritamente fechado**: responde em português utilizando apenas os documentos oficiais indexados, cita explicitamente as passagens utilizadas (`[C96]`) e destaca o parágrafo original em um leitor lateral sincronizado.

---

## 2. Banco de Dados Utilizado e Indexação Bilíngue

O corpus principal do sistema é o manual oficial ***PISA 2021 Creative Thinking Framework (Third Draft)*** (OCDE), processado no pipeline Python ([`scripts/rag_utils.py`](scripts/rag_utils.py), [`scripts/build_index.py`](scripts/build_index.py) e [`scripts/enrich_pt_corpus.py`](scripts/enrich_pt_corpus.py)):

- **56 páginas oficiais** extraídas individualmente via `PyMuPDF` com manifesto criptográfico `SHA-256`;
- **224 trechos (*chunks*)** segmentados com janela deslizante consciente de parágrafo (**1.000 caracteres** por trecho e **150 caracteres de sobreposição / *overlap***);
- **Vetorização semântica (768 dimensões):** embeddings gerados com `gemini-embedding-001`, truncados via *Matryoshka Representation Learning* em `768` dimensões e normalizados ($\ell_2 = 1$);
- **Enriquecimento bilíngue (PT + EN):** cada uma das 224 passagens em inglês recebeu uma síntese fiel em português (`c.pt`), viabilizando recuperação *cross-lingue* e leitura imediata;
- **Índice estático compacto:** consolidado em [`docs/index.json`](docs/index.json) (`1,75 MB`) acompanhado de base de consultas auditadas em [`docs/precomputed_qa.json`](docs/precomputed_qa.json).

---

## 3. Algoritmos Desenvolvidos

O motor de busca e geração ([`docs/app.js`](docs/app.js) e [`scripts/evaluate_rag.py`](scripts/evaluate_rag.py)), prototipado inicialmente no Google Colab e implantado como aplicação web estática, integra quatro módulos principais:

1. **Recuperação Esparsa (Okapi BM25):** implementada com parâmetros $k_1 = 1{,}2$ e $b = 0{,}75$ sobre o índice invertido bilíngue, garantindo precisão literal para siglas, códigos de variáveis (`ESCS`, `ICTRES`) e termos técnicos do PISA.
2. **Recuperação Densa (Busca Vetorial Semântica):** cálculo exato de similaridade de cosseno (produto escalar em vetores $\ell_2$-normalizados de 768 dimensões), alinhando perguntas em português aos conceitos equivalentes no manual em inglês.
3. **Fusão Híbrida via *Reciprocal Rank Fusion* (RRF):** combina as 30 melhores passagens da busca densa e da busca esparsa sem depender de calibração entre escalas distintas (Cormack et al., 2009), utilizando constante $k_{\text{RRF}} = 60$:
   $$\text{RRF}(c) = \sum_{m \in \{\text{Dense}, \text{BM25}\}} \frac{1}{60 + \text{rank}_m(c)}$$
4. **Geração Ancorada com Citação Clicável e Modo *Zero-Key*:** seleciona o `TOP_K = 6` para compor a resposta em português com notas `[Cxx]` clicáveis e abstenção automática para perguntas fora do escopo do manual. Opera em **modo *Zero-Key*** no navegador (sem exigir chave de API do visitante, com latência `< 0,5 s`) ou conectado em tempo real ao `gemini-flash-latest` via *Server-Sent Events* (SSE).

---

## 4. Resultados Experimentais

A recuperação foi avaliada separadamente da geração ([`scripts/evaluate_rag.py`](scripts/evaluate_rag.py)) sobre o conjunto de consultas analíticas em português ($k = 6$), com resultados completos registrados em [`docs/evaluation_benchmark.csv`](docs/evaluation_benchmark.csv):

| Método / Critério | BM25 (Esparso) | Dense (`gemini-embedding-001`) | Hybrid (`Dense + BM25 via RRF`) |
|---|---:|---:|---:|
| **HitRate@6** (revocação no top-6) | 0,667 | **1,000** | **1,000** |
| **Precision@6** (densidade útil no top-6) | 0,194 | **0,639** | 0,528 |
| **MRR@6** (*Mean Reciprocal Rank*) | 0,389 | **0,917** | 0,833 |
| **Consultas em PT $\to$ Manual em EN** | Falhou em 2/6 consultas sem cognatos | Alinhamento semântico total | Alinhamento semântico total |
| **Siglas e termos técnicos literais** | Forte correspondência exata | Semântica geral | **Preserva correspondência exata + semântica** |
| **Consultas fora do manual** | Score zero / abstenção | Abstenção segura | **Abstenção segura (0 alucinação)** |

---

## 5. Conclusões e Lições Aprendidas

### Principais Conclusões
- A arquitetura **RAG Híbrida (Dense + BM25 via RRF)** atingiu **100% de revocação (`HitRate@6 = 1,000`)** nas consultas em português sobre o manual em inglês, superando a barreira lexical do BM25 puro (`0,667`).
- O acoplamento entre **citações clicáveis `[Cxx]`** e o **leitor documental lateral** eliminou alucinações e permitiu auditoria imediata da página original.
- A arquitetura estática no **GitHub Pages** com sínteses bilíngues nos 224 trechos entregou respostas rápidas (`< 0,5 s`) sem custo de servidor dedicado.

### Lições Aprendidas
- **A qualidade da recuperação determina a geração:** nos experimentos iniciais no Google Colab, as falhas decorriam da barreira de idioma (perguntas em português contra texto em inglês), e não do LLM. O enriquecimento bilíngue dos chunks e a fusão RRF resolveram a causa-raiz.
- **Busca responsável e usabilidade (*Zero-Key*):** declarar explicitamente a versão do documento (*Third Draft*, 2019), abster-se diante de perguntas fora do manual e permitir uso imediato sem exigir chave de API tornam a ferramenta segura e reproduzível no ambiente acadêmico.

---

## 6. Estrutura de Arquivos do Repositório

```text
Chat-PISA-RAG/
├── Apresentacao_Pitch_Chat_PISA_RAG.pptx      # Apresentação do projeto em 5 slides objetivos (.pptx)
├── Relatorio_Projeto_Chat_PISA_RAG.pdf        # Relatório técnico completo em PDF
├── Relatorio_Projeto_Chat_PISA_RAG.md         # Fonte em Markdown do relatório técnico
├── .github/workflows/
│   └── sync_pisa_docs.yml                     # GitHub Actions: sincronização de PDFs por SHA-256
├── docs/                                      # Aplicação Web Estática (GitHub Pages) + Artefatos
│   ├── index.html                             # Interface editorial (Leitor à esquerda + Chat à direita)
│   ├── style.css                              # Design system Swiss Grid (Newsreader + Rubik)
│   ├── app.js                                 # Motor RAG no navegador: BM25 + Dense + RRF + SSE
│   ├── index.json                             # Índice vetorial bilíngue (224 chunks, 768 dims L2)
│   ├── precomputed_qa.json                    # Base auditada para operação Zero-Key (< 0,5 s)
│   ├── evaluation_benchmark.csv               # Resultados detalhados do benchmark (HitRate, P@6, MRR)
│   ├── Apresentacao_Pitch_Chat_PISA_RAG.pptx  # Cópia da apresentação de 5 slides em docs/
│   ├── Relatorio_Projeto_Chat_PISA_RAG.pdf    # Cópia do relatório técnico em docs/
│   ├── artigo_resiliencia_criativa.pdf        # Artigo da dissertação (PISA 2022 — Resiliência Criativa)
│   ├── artigo_resiliencia_criativa.docx       # Versão editável (.docx) formatada para Google Docs
│   └── Resiliencia_Criativa_PISA2022_Colab.ipynb # Notebook R executado no Google Colab
├── proxy/
│   └── cloudflare_worker.js                   # Worker Serverless opcional para proxy da API Gemini
├── scripts/
│   ├── rag_utils.py                           # Extração por página (PyMuPDF) e chunking (1000/150)
│   ├── build_index.py                         # Geração de embeddings (gemini-embedding-001, 768d)
│   ├── enrich_pt_corpus.py                    # Enriquecimento bilíngue (sínteses c.pt nos 224 chunks)
│   ├── evaluate_rag.py                        # Benchmark reprodutível (BM25 vs. Dense vs. Hybrid RRF)
│   ├── build_pitch_pptx.py                    # Gerador reprodutível da apresentação de 5 slides (.pptx)
│   ├── build_report_pdf.py                    # Gerador do relatório técnico em PDF
│   ├── sync_pisa_docs.py                      # Verificador de novos documentos oficiais por SHA-256
│   └── serve_local.py                         # Servidor local com proxy transparente (/api/gemini/*)
├── data/                                      # Documentos-fonte oficiais da OCDE em PDF
├── LICENSE                                    # Licença MIT + Aviso de Direitos Autorais OCDE
├── CITATION.cff                               # Metadados de citação acadêmica
└── README.md
```

---

## 7. Como Executar Localmente ou Reproduzir os Artefatos

```bash
# 1. Servir a aplicação web localmente (em http://localhost:8765):
python3 scripts/serve_local.py

# 2. Regerar a apresentação de 5 slides (.pptx):
python3 scripts/build_pitch_pptx.py

# 3. Reexecutar o benchmark de avaliação (HitRate@6, Precision@6, MRR@6):
GEMINI_API_KEY="AIzaSy..." PYTHONPATH=scripts python3 scripts/evaluate_rag.py
```

---

## 8. Como Citar

> SEBASTIÃO, José Edson. **PISA 2022 · Caderno de Consulta aos Manuais: Sistema Conversacional de Recuperação Aumentada por Geração (RAG) Híbrido**. Programa de Pós-Graduação em Informática Aplicada (PPGIA), Universidade Federal Rural de Pernambuco (UFRPE), Recife, 2026. Licença MIT. Disponível em: https://github.com/joseedsonamorim/Chat-PISA-RAG.
