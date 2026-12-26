# Copyright (c) 2026 José Edson Sebastião (PPGIA/UFRPE). MIT License (see LICENSE).
"""Gera docs/data/pisa_historico.json: séries históricas e guia metodológico do PISA (2000–2025).

Reúne:
  1. Linha do tempo dos 9 ciclos oficiais (2000 a 2025).
  2. Séries históricas oficiais Brasil vs. OCDE (Leitura, Matemática, Ciências,
     Pensamento Criativo e Resolução Computacional de Problemas).
  3. Guia metodológico para pesquisadores (PVs, Regras de Rubin, BRR de Fay,
     ESCS, TRI, MST e agrupamento escolar).
  4. Síntese agregada (100% compatível com LGPD, zero microdados individuais)
     da pesquisa de mestrado sobre resiliência criativa no PISA 2022.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = REPO_ROOT.parent.parent
RESULTS_DIR = (
    WORKSPACE_ROOT
    / "Mestrado"
    / "01_Artigos_e_Codigos"
    / "Artigo_01_Resiliencia_Estudantes_Transportabilidade"
    / "results"
)
OUT_PATH = REPO_ROOT / "docs" / "data" / "pisa_historico.json"

CYCLES = [
    {
        "year": "2000",
        "major_domain": "Leitura",
        "innovative_domain": "Nenhum (estudo piloto inaugural)",
        "delivery_mode": "Papel e lápis",
        "plausible_values": 5,
        "summary": "Primeira edição do PISA. Estabeleceu a escala âncora de Leitura (média OCDE = 500, DP = 100) e marcou a estreia do Brasil desde o início do programa.",
        "highlights": [
            "Escala base de Leitura calibrada em 500 pontos.",
            "Matemática e Ciências avaliadas como domínios secundários em escala preliminar.",
            "Participação brasileira com foco nos estudantes de 15 anos em escolas urbanas/elegíveis.",
        ],
        "source": "INEP/OCDE (Séries Históricas PISA 2000–2022)",
        "official_url": "https://www.oecd.org/en/about/programmes/pisa/pisa-data.html",
    },
    {
        "year": "2003",
        "major_domain": "Matemática",
        "innovative_domain": "Resolução de Problemas (Problem Solving)",
        "delivery_mode": "Papel e lápis",
        "plausible_values": 5,
        "summary": "Segunda edição, que fixou a escala comparativa principal de Matemática (média OCDE = 500). O Brasil registrou forte salto em Matemática entre 2003 e 2012 (+35,4 pontos).",
        "highlights": [
            "Início da série histórica plena e comparável de Matemática.",
            "Estreia de domínio transversal de resolução de problemas.",
            "Média brasileira em Matemática: 356,0 (EP 4,8) segundo Tabela 1.3 do Relatório INEP 2012.",
        ],
        "source": "INEP, Relatório Nacional PISA 2012, Tabela 1.3, p. 15",
        "official_url": "https://download.inep.gov.br/acoes_internacionais/pisa/resultados/2014/relatorio_nacional_pisa_2012_resultados_brasileiros.pdf#page=16",
    },
    {
        "year": "2006",
        "major_domain": "Ciências",
        "innovative_domain": "Ciências com questionário de atitudes ambientais",
        "delivery_mode": "Papel e lápis",
        "plausible_values": 5,
        "summary": "Terceira edição, responsável por calibrar a escala comparativa principal de Ciências (média OCDE = 500). Tornou-se referência de longo prazo adotada pelo INEP nas análises de 2006 a 2025.",
        "highlights": [
            "Escala base de Ciências consolidada para tendências futuras.",
            "Ampliação da cobertura na América Latina.",
            "Brasil atingiu 369,5 em Matemática (Tabela 1.3 INEP 2012) e 390 em Ciências.",
        ],
        "source": "INEP, Relatório Nacional PISA 2012, p. 15; INEP 2015",
        "official_url": "https://download.inep.gov.br/acoes_internacionais/pisa/resultados/2015/pisa2015_completo_final_baixa.pdf",
    },
    {
        "year": "2009",
        "major_domain": "Leitura",
        "innovative_domain": "Leitura Digital (Electronic Reading)",
        "delivery_mode": "Papel + opção digital",
        "plausible_values": 5,
        "summary": "Início do segundo ciclo rotativo de domínios. Primeiro ciclo a incorporar avaliação opcional de leitura em ambiente digital e forte avanço brasileiro frente a 2000–2006.",
        "highlights": [
            "Brasil avançou para 412 em Leitura, 385,8 em Matemática e 405 em Ciências.",
            "A partir de 2009, as médias brasileiras entraram em patamar de relativa estabilidade.",
            "Introdução opcional de leitura eletrônica em computadores.",
        ],
        "source": "INEP, Relatório Nacional PISA 2012, p. 15; Nota Brasil 2022, p. 7",
        "official_url": "https://download.inep.gov.br/acoes_internacionais/pisa/resultados/2022/pisa_2022_brazil_prt.pdf#page=9",
    },
    {
        "year": "2012",
        "major_domain": "Matemática",
        "innovative_domain": "Resolução Criativa de Problemas + Letramento Financeiro",
        "delivery_mode": "Papel + opção digital",
        "plausible_values": 5,
        "summary": "Segunda edição com foco em Matemática. Marcou a estreia do domínio opcional de Letramento Financeiro e registrou o pico histórico brasileiro em Matemática (391,5 na série INEP 2012; 389 na série recalibrada pós-2015).",
        "highlights": [
            "Estreia da avaliação de Letramento Financeiro (Financial Literacy).",
            "Brasil alcançou o maior crescimento acumulado em Matemática entre 2003 e 2012 (+35,4 pontos).",
            "Nota metodológica: a série recalibrada pela OCDE após a transição digital ajustou ligeiramente médias pré-2015.",
        ],
        "source": "INEP, Relatório Nacional PISA 2012, pp. 13–16",
        "official_url": "https://download.inep.gov.br/acoes_internacionais/pisa/resultados/2014/relatorio_nacional_pisa_2012_resultados_brasileiros.pdf#page=16",
    },
    {
        "year": "2015",
        "major_domain": "Ciências",
        "innovative_domain": "Resolução Colaborativa de Problemas (CPS)",
        "delivery_mode": "Computador (CBA) na maioria dos países",
        "plausible_values": 10,
        "summary": "Marco técnico fundamental do PISA: transição principal do papel para o computador e adoção de 10 valores plausíveis (PV1 a PV10) com modelo TRI híbrido de 2 parâmetros (2PL).",
        "highlights": [
            "Migração do modelo Rasch (1PL) para modelo generalizado de créditos parciais / 2PL.",
            "Passagem de 5 para 10 valores plausíveis por estudante.",
            "Brasil: Leitura 407, Matemática 377 e Ciências 401.",
        ],
        "source": "INEP, Brasil no PISA 2015",
        "official_url": "https://download.inep.gov.br/acoes_internacionais/pisa/resultados/2015/pisa2015_completo_final_baixa.pdf",
    },
    {
        "year": "2018",
        "major_domain": "Leitura",
        "innovative_domain": "Competência Global (Global Competence)",
        "delivery_mode": "Computador adaptativo (MST) em Leitura",
        "plausible_values": 10,
        "summary": "Introduziu o teste adaptativo multiestágio (MST) em Leitura, ajustando a dificuldade dos blocos de questões ao desempenho inicial do estudante durante a prova.",
        "highlights": [
            "Teste adaptativo multiestágio (MST) ampliou a precisão nas extremidades da escala.",
            "Brasil obteve 413 em Leitura, 384 em Matemática e 404 em Ciências.",
            "Competência Global introduzida como domínio inovador opcional.",
        ],
        "source": "INEP, Relatório Brasil no PISA 2018 (Preliminar)",
        "official_url": "https://download.inep.gov.br/acoes_internacionais/pisa/documentos/2019/relatorio_PISA_2018_preliminar.pdf",
    },
    {
        "year": "2022",
        "major_domain": "Matemática",
        "innovative_domain": "Pensamento Criativo (Creative Thinking)",
        "delivery_mode": "Computador adaptativo (MST)",
        "plausible_values": 10,
        "summary": "Originalmente planejado para 2021 e adiado pela pandemia de COVID-19. Primeiro ciclo a avaliar Pensamento Criativo em escala global (escala de 0 a 60 pontos), revelando quedas históricas na média da OCDE.",
        "highlights": [
            "Brasil: Leitura 410, Matemática 379, Ciências 403 e Pensamento Criativo 23 (média OCDE: 33).",
            "Amostra brasileira: 10.798 estudantes em 598 escolas (80 pesos replicados BRR de Fay).",
            "Atenção documental: o rascunho de 2019 (PISA 2021 Third Draft) precede a versão final publicada em 2023 e os resultados de 2024.",
        ],
        "source": "INEP Nota Brasil 2022; OECD Framework 2022; OECD Tech Report 2022",
        "official_url": "https://download.inep.gov.br/acoes_internacionais/pisa/resultados/2022/pisa_2022_brazil_prt.pdf#page=8",
    },
    {
        "year": "2025",
        "major_domain": "Ciências",
        "innovative_domain": "Aprendizagem no Mundo Digital (LDW / Resolução Computacional)",
        "delivery_mode": "Computador adaptativo (MST)",
        "plausible_values": 10,
        "summary": "Ciclo avaliado em 2025 com resultados divulgados pela OCDE e INEP em setembro de 2026 (91 países e economias). Foco principal em Ciências e estreia de Aprendizagem no Mundo Digital.",
        "highlights": [
            "Brasil: Ciências 409 (OCDE 482), Matemática 377 (OCDE 463) e Leitura 408 (OCDE 461).",
            "Resolução Computacional de Problemas: Brasil 406 (média OCDE 500).",
            "Comparando 2006 a 2025, o Brasil reduziu a distância absoluta para a média da OCDE nas três áreas.",
        ],
        "source": "OCDE PISA 2025 Volume I (set/2026); INEP Destaques PISA 2025",
        "official_url": "https://www.oecd.org/en/publications/pisa-2025-results-volume-i_73451bc5-en.html",
    },
]

# Série histórica consolidada Brasil vs. Média OCDE (2000–2025).
# Notas metodológicas preservadas explicitamente para evitar confusão interciclos.
HISTORICAL_SERIES = [
    {"year": 2000, "major": "Leitura", "bra_reading": 396, "oecd_reading": 500, "bra_math": 334, "oecd_math": None, "bra_science": 375, "oecd_science": None, "note": "Escalas iniciais de Matemática e Ciências não eram plenamente comparáveis aos ciclos seguintes."},
    {"year": 2003, "major": "Matemática", "bra_reading": 403, "oecd_reading": 494, "bra_math": 356, "oecd_math": 500, "bra_science": 390, "oecd_science": 500, "note": "Base comparativa plena de Matemática estabelecida neste ciclo."},
    {"year": 2006, "major": "Ciências", "bra_reading": 393, "oecd_reading": 492, "bra_math": 370, "oecd_math": 498, "bra_science": 390, "oecd_science": 500, "note": "Base comparativa plena de Ciências estabelecida neste ciclo."},
    {"year": 2009, "major": "Leitura", "bra_reading": 412, "oecd_reading": 493, "bra_math": 386, "oecd_math": 496, "bra_science": 405, "oecd_science": 501, "note": "Início do platô de estabilidade das notas brasileiras."},
    {"year": 2012, "major": "Matemática", "bra_reading": 407, "oecd_reading": 496, "bra_math": 389, "oecd_math": 494, "bra_science": 402, "oecd_science": 501, "note": "Série recalibrada pós-2015. No relatório original INEP 2012: Leitura 410, Matemática 391,5 e Ciências 405."},
    {"year": 2015, "major": "Ciências", "bra_reading": 407, "oecd_reading": 493, "bra_math": 377, "oecd_math": 490, "bra_science": 401, "oecd_science": 493, "note": "Transição para prova em computador e 10 valores plausíveis."},
    {"year": 2018, "major": "Leitura", "bra_reading": 413, "oecd_reading": 487, "bra_math": 384, "oecd_math": 489, "bra_science": 404, "oecd_science": 489, "note": "Adoção de teste adaptativo multiestágio (MST) em Leitura."},
    {"year": 2022, "major": "Matemática", "bra_reading": 410, "oecd_reading": 476, "bra_math": 379, "oecd_math": 472, "bra_science": 403, "oecd_science": 485, "note": "Pensamento Criativo (escala 0–60): Brasil 23 vs. OCDE 33. Adiado de 2021 pela COVID-19."},
    {"year": 2025, "major": "Ciências", "bra_reading": 408, "oecd_reading": 461, "bra_math": 377, "oecd_math": 463, "bra_science": 409, "oecd_science": 482, "note": "Resultados divulgados em set/2026. Resolução Computacional: Brasil 406 vs. OCDE 500."},
]

METHODOLOGY_GUIDE = [
    {
        "id": "pv",
        "title": "Valores Plausíveis (Plausible Values)",
        "code": "PV1..PV5 (2000–2012) | PV1..PV10 (2015–2025)",
        "summary": "O PISA não atribui uma única nota fixa a cada estudante. Cada aluno responde apenas a uma fração dos itens possíveis. Para evitar viés nas estimativas populacionais, a OCDE sorteia 10 valores plausíveis da distribuição posterior de habilidade de cada estudante.",
        "best_practice": "Rode a análise separadamente em cada um dos 10 PVs e combine os resultados pelas Regras de Rubin. Nunca tire a média dos PVs antes de ajustar regressões ou estimar erros-padrão.",
        "source": "OECD PISA 2022 Technical Report, Cap. 10 e 11",
    },
    {
        "id": "brr",
        "title": "Pesos Amostrais e Replicação BRR de Fay",
        "code": "W_FSTUWT + W_FSTURWT1..80 (Fay ρ = 0,5)",
        "summary": "A amostra do PISA é selecionada em dois estágios: primeiro escolas, depois estudantes dentro delas. Por isso, estudantes representam quantidades diferentes da população. Ignorar os pesos ou a estrutura de conglomerados subestima os erros-padrão.",
        "best_practice": "Use W_FSTUWT para estimativas pontuais e os 80 pesos replicados com BRR de Fay (ρ = 0,5) no pacote R survey ou equivalente para variâncias corretas.",
        "source": "OECD PISA 2022 Technical Report, Cap. 10, pp. 190–207",
    },
    {
        "id": "escs",
        "title": "Índice Socioeconômico ESCS",
        "code": "PAREDINT + HISEI + HOMEPOS",
        "summary": "O ESCS resume a condição econômica, social e cultural da família combinando escolaridade dos pais (PAREDINT), status ocupacional (HISEI) e bens domésticos/educacionais (HOMEPOS). O primeiro quartil nacional (Q1) delimita estudantes socioeconomicamente vulneráveis.",
        "best_practice": "Ao estudar resiliência educacional, compare alunos vulneráveis apenas com outros alunos vulneráveis (ESCS ≤ Q1) para não confundir resiliência com renda familiar.",
        "source": "OECD PISA 2022 Framework, Cap. 5; Technical Report, Cap. 19",
    },
    {
        "id": "school_split",
        "title": "Agrupamento Escolar em Machine Learning",
        "code": "CNTSCHID (GroupKFold)",
        "summary": "Colegas da mesma escola compartilham professores, infraestrutura e clima escolar. Separar alunos da mesma escola entre treino e teste causa vazamento de dados e infla artificialmente métricas como ROC-AUC.",
        "best_practice": "Sempre particione treino, validação e teste agrupando pelo identificador da escola (CNTSCHID).",
        "source": "OECD PISA 2022 Technical Report; Boas práticas PPGIA/UFRPE",
    },
    {
        "id": "creative_levels",
        "title": "Escala de Pensamento Criativo (PISA 2022)",
        "code": "PV1CRTH_NC..PV10CRTH_NC (0 a 60 pontos)",
        "summary": "Domínio inovador inédito do PISA 2022 com três facetas (gerar ideias diversas, gerar ideias criativas e avaliar/melhorar ideias) em quatro áreas: expressão escrita, expressão visual, problemas sociais e problemas científicos.",
        "best_practice": "Consulte a Tabela 18.A.3 do Technical Report 2022: Nível 3 começa em 23,0 pontos e Nível 4 em 32,0 pontos. Atenção: não confunda rascunho de 2019 com a versão final.",
        "source": "OECD PISA 2022 Technical Report, Cap. 18, pp. 360–379",
    },
    {
        "id": "mst",
        "title": "Teste Adaptativo Multiestágio (MST)",
        "code": "PISA 2018, 2022 e 2025",
        "summary": "No formato adaptativo em computador, o desempenho do estudante no bloco inicial define se ele receberá tarefas mais fáceis ou mais difíceis nos blocos seguintes. Isso aumenta a precisão da medida sem aumentar o tempo de prova.",
        "best_practice": "Sempre documente o modo de aplicação (papel, computador linear ou MST) ao comparar ciclos anteriores a 2015 com ciclos recentes.",
        "source": "OECD PISA 2022 Framework, Cap. 1; INEP PISA 2018",
    },
]


def load_resilience_summary() -> list[dict]:
    """Lê apenas métricas agregadas (zero microdados individuais) do Artigo 1."""
    path = RESULTS_DIR / "transportabilidade_plano2.csv"
    if not path.exists():
        return []
    rows = []
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append({
                "code": r["Codigo"],
                "country": r["Pais"],
                "n_total": int(r["N_Total"]),
                "n_vulnerable": int(r["N_Vulneraveis"]),
                "n_schools": int(r["N_Escolas"]),
                "q1_escs": float(r["Q1_ESCS"]),
                "q3_pv": float(r["Q3_PV_Medio"]),
                "resilient_def_a_pct": float(r["Prop_DefA_Pct"]),
                "oecd_level3_pct": float(r["Prop_Niv3_OCDE_Pct"]),
                "oecd_level4_pct": float(r["Prop_Niv4_OCDE_Pct"]),
                "roc_local_lr": float(r["ROC_Local_LR_9"]),
            })
    return rows


def build_historical_chunks(hist_data: dict) -> list[dict]:
    """Converte fichas estruturadas de séries históricas e guia em passagens indexáveis pelo RAG."""
    chunks = []
    # 1. Fichas por ciclo (2000–2025)
    for idx, c in enumerate(hist_data["cycles"], start=1):
        hl = " ".join(c["highlights"])
        text = (
            f"PISA {c['year']} ({c['major_domain']}): {c['summary']} "
            f"Domínio inovador: {c['innovative_domain']}. "
            f"Modo de aplicação: {c['delivery_mode']}. "
            f"Valores plausíveis: {c['plausible_values']} PVs. "
            f"Destaques: {hl} Fonte: {c['source']}."
        )
        chunks.append({
            "id": f"H{idx:02d}",
            "doc_id": "PISA_HISTORICO_2000_2025",
            "doc_title": "Síntese Histórica e Guia Metodológico do PISA (2000–2025)",
            "short_title": f"PISA Histórico ({c['year']})",
            "cycle": c["year"],
            "year_published": 2026,
            "domain": c["major_domain"],
            "doc_type": "Séries e Guia Metodológico",
            "lang": "pt",
            "source_org": "OCDE / INEP (Compilado)",
            "page": idx,
            "section": f"Ciclo PISA {c['year']}",
            "official_url": c["official_url"],
            "supports_page_anchor": False,
            "is_draft": False,
            "text": text,
        })

    # 2. Série histórica consolidada (Leitura, Matemática, Ciências)
    lines = ["Série histórica oficial Brasil vs. Média OCDE no PISA (2000 a 2025):"]
    for h in hist_data["historical_series"]:
        oecd_m = h["oecd_math"] if h["oecd_math"] is not None else "n/d"
        oecd_s = h["oecd_science"] if h["oecd_science"] is not None else "n/d"
        lines.append(
            f"PISA {h['year']} (foco {h['major']}): Brasil Leitura {h['bra_reading']} (OCDE {h['oecd_reading']}), "
            f"Matemática {h['bra_math']} (OCDE {oecd_m}), Ciências {h['bra_science']} (OCDE {oecd_s}). {h['note']}"
        )
    # Chunk geral + chunks por disciplina para alta precisão
    chunks.append({
        "id": "H10",
        "doc_id": "PISA_HISTORICO_2000_2025",
        "doc_title": "Síntese Histórica e Guia Metodológico do PISA (2000–2025)",
        "short_title": "PISA Série 2000–2025",
        "cycle": "2000-2025",
        "year_published": 2026,
        "domain": "Séries Históricas",
        "doc_type": "Séries e Guia Metodológico",
        "lang": "pt",
        "source_org": "OCDE / INEP (Compilado)",
        "page": 10,
        "section": "Evolução Histórica Brasil vs. OCDE (2000–2025)",
        "official_url": "https://www.oecd.org/en/publications/pisa-2025-results-volume-i_73451bc5-en.html",
        "supports_page_anchor": False,
        "is_draft": False,
        "text": "\n".join(lines),
    })

    # 3. Guia metodológico
    for j, m in enumerate(hist_data["methodology_guide"], start=11):
        chunks.append({
            "id": f"H{j:02d}",
            "doc_id": "PISA_HISTORICO_2000_2025",
            "doc_title": "Síntese Histórica e Guia Metodológico do PISA (2000–2025)",
            "short_title": "PISA Guia Metodológico",
            "cycle": "2022",
            "year_published": 2026,
            "domain": "Metodologia e Psicometria",
            "doc_type": "Séries e Guia Metodológico",
            "lang": "pt",
            "source_org": "OCDE / PPGIA-UFRPE",
            "page": j,
            "section": m["title"],
            "official_url": "https://www.oecd.org/en/publications/pisa-2022-technical-report_01820d6d-en.html",
            "supports_page_anchor": False,
            "is_draft": False,
            "text": f"{m['title']} ({m['code']}): {m['summary']} Boas práticas: {m['best_practice']} Fonte: {m['source']}.",
        })

    # 4. Síntese agregada de resiliência criativa em 6 países (LGPD-safe)
    if hist_data["resilience_2022"]:
        r_lines = [
            "Estatísticas agregadas de resiliência criativa no PISA 2022 em 6 países (estudantes vulneráveis ESCS <= Q1 nacional; zero microdados individuais, conforme LGPD):"
        ]
        for r in hist_data["resilience_2022"]:
            r_lines.append(
                f"{r['country']} ({r['code']}): N total válido {r['n_total']}, vulneráveis n={r['n_vulnerable']} em {r['n_schools']} escolas, "
                f"Q1 ESCS={r['q1_escs']:.2f}, Q3 pensamento criativo={r['q3_pv']:.1f}, "
                f"resiliência relativa Def. A={r['resilient_def_a_pct']:.1f}%, "
                f"Nível 3 OCDE={r['oecd_level3_pct']:.1f}%, Nível 4 OCDE={r['oecd_level4_pct']:.1f}%, ROC-AUC local (9 preditores)={r['roc_local_lr']:.3f}."
            )
        chunks.append({
            "id": "H17",
            "doc_id": "PISA_HISTORICO_2000_2025",
            "doc_title": "Síntese Histórica e Guia Metodológico do PISA (2000–2025)",
            "short_title": "PISA 2022 Resiliência (6 países)",
            "cycle": "2022",
            "year_published": 2026,
            "domain": "Pensamento Criativo",
            "doc_type": "Séries e Guia Metodológico",
            "lang": "pt",
            "source_org": "PPGIA/UFRPE (Microdados OCDE)",
            "page": 17,
            "section": "Resiliência Criativa Agregada (6 Países)",
            "official_url": "https://www.oecd.org/en/about/programmes/pisa/pisa-data.html",
            "supports_page_anchor": False,
            "is_draft": False,
            "text": "\n".join(r_lines),
        })
    return chunks


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    hist_data = {
        "updated_at": "2026-12-25",
        "cycles": CYCLES,
        "historical_series": HISTORICAL_SERIES,
        "methodology_guide": METHODOLOGY_GUIDE,
        "resilience_2022": load_resilience_summary(),
    }
    OUT_PATH.write_text(json.dumps(hist_data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {OUT_PATH} ({len(CYCLES)} cycles, {len(HISTORICAL_SERIES)} historical rows, {len(METHODOLOGY_GUIDE)} guides, {len(hist_data['resilience_2022'])} countries)")


if __name__ == "__main__":
    main()
