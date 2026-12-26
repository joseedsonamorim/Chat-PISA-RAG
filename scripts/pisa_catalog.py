# Copyright (c) 2026 José Edson Sebastião (PPGIA/UFRPE). MIT License (see LICENSE).
"""Catálogo canônico multi-ciclo de documentos oficiais do PISA (OCDE / INEP).

Mantém uma única fonte de verdade para caminhos locais, URLs oficiais públicas
(com suporte a âncora `#page=N`), metadados de ciclo/domínio/idioma e faixas de
páginas relevantes (pulando apêndices brutos e referências bibliográficas puras).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = REPO_ROOT.parent.parent  # .../02 - Mestrado e Pesquisa Acadêmica (UFRPE - PPGIA)
MESTRADO_DIR = WORKSPACE_ROOT / "Mestrado"
RAW_PDF_DIR = REPO_ROOT / "data" / "raw_pdfs"


@dataclass(frozen=True)
class DocumentSpec:
    doc_id: str
    title: str
    short_title: str
    cycle: str
    year_published: int
    domain: str
    doc_type: str
    lang: str
    source_org: str
    official_url: str
    supports_page_anchor: bool
    is_draft: bool
    local_path: Path
    # Lista opcional de intervalos inclusivos (1-indexed) para evitar duplicidade
    # ou dezenas de tabelas puras em relatórios técnicos de 500+ páginas.
    page_ranges: Optional[list[tuple[int, int]]] = None
    notes: str = ""
    download_url: str = ""


def get_catalog() -> list[DocumentSpec]:
    """Retorna os documentos oficiais canônicos indexados no Chat PISA-RAG."""
    return [
        DocumentSpec(
            doc_id="INEP_2012_BR",
            title="Relatório Nacional PISA 2012: Resultados Brasileiros (INEP/MEC)",
            short_title="INEP PISA 2012",
            cycle="2012",
            year_published=2014,
            domain="Geral / Matemática",
            doc_type="Relatório Nacional",
            lang="pt",
            source_org="INEP/MEC",
            official_url="https://download.inep.gov.br/acoes_internacionais/pisa/resultados/2014/relatorio_nacional_pisa_2012_resultados_brasileiros.pdf",
            download_url="https://download.inep.gov.br/acoes_internacionais/pisa/resultados/2014/relatorio_nacional_pisa_2012_resultados_brasileiros.pdf",
            supports_page_anchor=True,
            is_draft=False,
            local_path=RAW_PDF_DIR / "INEP_PISA_2012_Brasil.pdf",
            notes="Ciclo focado em Matemática; inclui série comparativa 2003 a 2012.",
        ),
        DocumentSpec(
            doc_id="INEP_2015_BR",
            title="Brasil no PISA 2015: Análises e Reflexões sobre o Desempenho dos Estudantes Brasileiros (INEP/MEC)",
            short_title="INEP PISA 2015",
            cycle="2015",
            year_published=2016,
            domain="Geral / Ciências",
            doc_type="Relatório Nacional",
            lang="pt",
            source_org="INEP/MEC",
            official_url="https://download.inep.gov.br/acoes_internacionais/pisa/resultados/2015/pisa2015_completo_final_baixa.pdf",
            download_url="https://download.inep.gov.br/acoes_internacionais/pisa/resultados/2015/pisa2015_completo_final_baixa.pdf",
            supports_page_anchor=True,
            is_draft=False,
            local_path=RAW_PDF_DIR / "INEP_PISA_2015_Brasil.pdf",
            page_ranges=[(1, 20), (35, 140)],
            notes="Ciclo focado em Ciências e migração para prova computadorizada (CBA).",
        ),
        DocumentSpec(
            doc_id="INEP_2018_BR",
            title="Relatório Brasil no PISA 2018 (Versão Preliminar, INEP/MEC)",
            short_title="INEP PISA 2018",
            cycle="2018",
            year_published=2019,
            domain="Geral / Leitura",
            doc_type="Relatório Nacional",
            lang="pt",
            source_org="INEP/MEC",
            official_url="https://download.inep.gov.br/acoes_internacionais/pisa/documentos/2019/relatorio_PISA_2018_preliminar.pdf",
            download_url="https://download.inep.gov.br/acoes_internacionais/pisa/documentos/2019/relatorio_PISA_2018_preliminar.pdf",
            supports_page_anchor=True,
            is_draft=True,
            local_path=RAW_PDF_DIR / "INEP_PISA_2018_Brasil.pdf",
            notes="Ciclo focado em Leitura e teste adaptativo multiestágio (MST).",
        ),
        DocumentSpec(
            doc_id="INEP_2022_BR",
            title="Nota sobre o Brasil no PISA 2022 (INEP/MEC)",
            short_title="INEP PISA 2022",
            cycle="2022",
            year_published=2023,
            domain="Resultados Brasil",
            doc_type="Nota Nacional",
            lang="pt",
            source_org="INEP/MEC",
            official_url="https://download.inep.gov.br/acoes_internacionais/pisa/resultados/2022/pisa_2022_brazil_prt.pdf",
            download_url="https://download.inep.gov.br/acoes_internacionais/pisa/resultados/2022/pisa_2022_brazil_prt.pdf",
            supports_page_anchor=True,
            is_draft=False,
            local_path=RAW_PDF_DIR / "INEP_PISA_2022_Brasil.pdf",
            notes="Síntese oficial dos resultados do Brasil em Matemática, Leitura e Ciências em 2022.",
        ),
        DocumentSpec(
            doc_id="INEP_2025_BR",
            title="Resultados do PISA 2025: Destaques do Brasil e Evolução 2000–2025 (INEP/MEC)",
            short_title="INEP PISA 2025",
            cycle="2025",
            year_published=2026,
            domain="Geral / Ciências",
            doc_type="Relatório Nacional",
            lang="pt",
            source_org="INEP/MEC",
            official_url="https://download.inep.gov.br/acoes_internacionais/pisa/resultados/2025/resultados_pisa_2025.pdf",
            download_url="https://download.inep.gov.br/acoes_internacionais/pisa/resultados/2025/resultados_pisa_2025.pdf",
            supports_page_anchor=True,
            is_draft=False,
            local_path=RAW_PDF_DIR / "INEP_PISA_2025_Brasil.pdf",
            notes="Ciclo focado em Ciências e Aprendizagem no Mundo Digital; resultados divulgados em set/2026.",
        ),
        DocumentSpec(
            doc_id="OECD_2022_FW",
            title="PISA 2022 Assessment and Analytical Framework (OECD)",
            short_title="OECD Framework 2022",
            cycle="2022",
            year_published=2023,
            domain="Matemática / Criatividade / TIC",
            doc_type="Framework",
            lang="en",
            source_org="OECD",
            official_url="https://www.oecd.org/en/publications/pisa-2022-assessment-and-analytical-framework_dfe0bf9c-en.html",
            supports_page_anchor=False,
            is_draft=False,
            local_path=MESTRADO_DIR / "1. Assessment and Analytical Frameworks/Inglês/PISA 2022 Assessment and Analytical Framework.pdf",
            page_ranges=[(12, 35), (101, 118), (142, 175), (176, 198), (240, 260)],
            notes="Capítulos principais: Visão geral, Matemática, Letramento Financeiro, Pensamento Criativo, Questionários e TIC.",
        ),
        DocumentSpec(
            doc_id="OECD_2022_TR",
            title="PISA 2022 Technical Report (OECD)",
            short_title="OECD Tech Report 2022",
            cycle="2022",
            year_published=2025,
            domain="Metodologia e Psicometria",
            doc_type="Relatório Técnico",
            lang="en",
            source_org="OECD",
            official_url="https://www.oecd.org/en/publications/pisa-2022-technical-report_01820d6d-en.html",
            supports_page_anchor=False,
            is_draft=False,
            local_path=MESTRADO_DIR / "02_Dados_Referencias_e_Documentacao/02_Documentacao_e_Dicionarios_OCDE/3. Technical Report/Inglês/01820d6d-en.pdf",
            page_ranges=[(14, 21), (80, 91), (190, 207), (342, 355), (360, 379)],
            notes="Capítulos metodológicos centrais: Visão geral, Teste de Pensamento Criativo, Pesos e BRR, Escalas de Proficiência.",
        ),
        DocumentSpec(
            doc_id="OECD_2022_TS",
            title="PISA 2022 Technical Standards (OECD)",
            short_title="OECD Standards 2022",
            cycle="2022",
            year_published=2022,
            domain="Metodologia e Psicometria",
            doc_type="Padrões Técnicos",
            lang="en",
            source_org="OECD",
            official_url="https://www.oecd.org/en/about/programmes/pisa/pisa-data.html",
            supports_page_anchor=False,
            is_draft=False,
            local_path=MESTRADO_DIR / "02_Dados_Referencias_e_Documentacao/02_Documentacao_e_Dicionarios_OCDE/2. Technical Standards/Inglês/PISA-TS-2022-Technical-Standards.pdf",
            notes="Normas de amostragem, qualidade, tradução e segurança operacional do ciclo 2022.",
        ),
        DocumentSpec(
            doc_id="OECD_2022_TOTB",
            title="Thinking Outside the Box: The PISA 2022 Creative Thinking Assessment (OECD)",
            short_title="OECD Creative Booklet 2022",
            cycle="2022",
            year_published=2022,
            domain="Pensamento Criativo",
            doc_type="Guia Oficial",
            lang="en",
            source_org="OECD",
            official_url="https://www.oecd.org/en/topics/sub-issues/creative-thinking.html",
            supports_page_anchor=False,
            is_draft=False,
            local_path=MESTRADO_DIR / "02_Dados_Referencias_e_Documentacao/03_Referencias_PDFs_e_Normas_PPGIA/Thinking-Outside-the-box.pdf",
            notes="Guia ilustrativo da avaliação de pensamento criativo do PISA 2022.",
        ),
        DocumentSpec(
            doc_id="OECD_2019_CT_DRAFT",
            title="PISA 2021 Creative Thinking Framework (Third Draft, April 2019)",
            short_title="OECD CT Draft 2019",
            cycle="2022",
            year_published=2019,
            domain="Pensamento Criativo",
            doc_type="Rascunho Histórico",
            lang="en",
            source_org="OECD",
            official_url="https://www.oecd.org/content/dam/oecd/en/topics/policy-sub-issues/creative-thinking/pisa-2021-creative-thinking-framework.pdf",
            supports_page_anchor=True,
            is_draft=True,
            local_path=REPO_ROOT / "data" / "PISA_2021_Creative_Thinking_Framework.pdf",
            notes="Terceira minuta (abril/2019) antes do adiamento do ciclo de 2021 para 2022.",
        ),
    ]
