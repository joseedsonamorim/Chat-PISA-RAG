# Copyright (c) 2026 José Edson Sebastião (PPGIA/UFRPE). MIT License (see LICENSE).
"""Gera a apresentação final de 5 slides (.pptx) do projeto Chat PISA — RAG Híbrido
para a disciplina Mineração de Texto 2026.2 (Prof. Dr. Rafael Ferreira Leite de Mello),
a partir do template oficial do usuário (preservando 100% da identidade visual,
fontes, cores, caixas, tabelas e relações OpenXML).

Estrutura exigida no Google Classroom (máximo 5 slides):
  1 - Introdução contextualizando o tema
  2 - Banco de dados usado
  3 - Algoritmos desenvolvidos
  4 - Resultados
  5 - Conclusões e lições aprendidas
"""
from __future__ import annotations

import shutil
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = ROOT.parent
TEMPLATE_PPTX = Path(
    "/Users/macbookair/.gemini/antigravity/brain/97823d7d-5499-417c-b389-682e2358a04e/"
    ".user_uploaded/media_1795141199802_5ad80d7a.pptx"
)

OUT_TARGETS = [
    ROOT / "Apresentacao_Pitch_Chat_PISA_RAG.pptx",
    ROOT / "docs" / "Apresentacao_Pitch_Chat_PISA_RAG.pptx",
    ROOT / "Chat PISA RAG" / "Apresentacao_Pitch_Chat_PISA_RAG.pptx",
    ROOT / "Chat PISA RAG" / "docs" / "Apresentacao_Pitch_Chat_PISA_RAG.pptx",
    WORKSPACE_ROOT / "Apresentacao_Pitch_Chat_PISA_RAG.pptx",
]

NS = {
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
    "ct": "http://schemas.openxmlformats.org/package/2006/content-types",
}

for prefix, uri in NS.items():
    if prefix not in ("rel", "ct"):
        ET.register_namespace(prefix, uri)

P_NS = f"{{{NS['p']}}}"
A_NS = f"{{{NS['a']}}}"
R_NS = f"{{{NS['r']}}}"


def set_shape_paragraphs(sp: ET.Element, spec: list[str | list[str]]) -> None:
    """Atualiza os parágrafos de um shape preservando <a:rPr> e <a:pPr> originais."""
    tx_body = sp.find(f"{P_NS}txBody")
    if tx_body is None:
        return
    all_ps = tx_body.findall(f"{A_NS}p")
    p_with_runs = [p for p in all_ps if p.findall(f"{A_NS}r")]
    for pi, p_el in enumerate(p_with_runs):
        if pi >= len(spec):
            break
        val = spec[pi]
        runs = p_el.findall(f"{A_NS}r")
        if isinstance(val, list):
            for ri, r_el in enumerate(runs):
                t_el = r_el.find(f"{A_NS}t")
                if t_el is not None:
                    t_el.text = val[ri] if ri < len(val) else ""
        else:
            if runs:
                t_el = runs[0].find(f"{A_NS}t")
                if t_el is not None:
                    t_el.text = val
                for extra_r in runs[1:]:
                    extra_t = extra_r.find(f"{A_NS}t")
                    if extra_t is not None:
                        extra_t.text = ""


def update_slide_xml(
    xml_bytes: bytes,
    shape_map: dict[str, list],
    table_rows: list[list[str]] | None = None,
) -> bytes:
    root = ET.fromstring(xml_bytes)
    for sp in root.findall(f".//{P_NS}sp"):
        nv = sp.find(f"{P_NS}nvSpPr/{P_NS}cNvPr")
        if nv is None:
            continue
        name = nv.attrib.get("name", "")
        if name in shape_map:
            set_shape_paragraphs(sp, shape_map[name])

    if table_rows is not None:
        tbl = root.find(f".//{A_NS}tbl")
        if tbl is not None:
            trs = tbl.findall(f"{A_NS}tr")
            for ri, tr in enumerate(trs):
                if ri >= len(table_rows):
                    break
                tcs = tr.findall(f"{A_NS}tc")
                for ci, tc in enumerate(tcs):
                    if ci >= len(table_rows[ri]):
                        break
                    ps = [p for p in tc.findall(f".//{A_NS}p") if p.findall(f"{A_NS}r")]
                    if ps:
                        runs = ps[0].findall(f"{A_NS}r")
                        if runs:
                            t_el = runs[0].find(f"{A_NS}t")
                            if t_el is not None:
                                t_el.text = table_rows[ri][ci]
                            for extra_r in runs[1:]:
                                et = extra_r.find(f"{A_NS}t")
                                if et is not None:
                                    et.text = ""
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def update_notes_xml(xml_bytes: bytes, note_text: str) -> bytes:
    root = ET.fromstring(xml_bytes)
    for sp in root.findall(f".//{P_NS}sp"):
        nv = sp.find(f"{P_NS}nvSpPr/{P_NS}cNvPr")
        if nv is not None and "Notes Placeholder" in nv.attrib.get("name", ""):
            set_shape_paragraphs(sp, [note_text])
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


# Mapeamento dos 5 slides objetivos baseados nos moldes oficiais (2, 4, 11, 5, 12)
PITCH_SLIDES = [
    # -------------------------------------------------------------------------
    # SLIDE 1 — 1. INTRODUÇÃO CONTEXTUALIZANDO O TEMA
    # -------------------------------------------------------------------------
    {
        "src_slide": 2,
        "shapes": {
            "TextBox 1": ["Página 1    |    1. Introdução"],
            "TextBox 2": [["1. Introdução: ", "Chat PISA — RAG Híbrido"]],
            "TextBox 3": [
                "Como consultar manuais técnicos do PISA (OCDE) em inglês com precisão, em português e sem alucinação?"
            ],
            "TextBox 6": [
                "O problema",
                "Manuais do PISA trazem dezenas de páginas em inglês com conceitos e rubricas.",
                "A busca comum por palavra-chave falha em dúvidas conceituais.",
            ],
            "TextBox 9": [
                "Limitação de LLMs abertos",
                "Chatbots genéricos alucinam e misturam edições do PISA (2018 vs. 2022).",
                "Na pesquisa acadêmica, toda resposta precisa indicar a página exata.",
            ],
            "TextBox 12": [
                "Solução: Chat PISA RAG",
                "Sistema web que responde em português usando apenas o manual oficial.",
                "Cita o trecho [Cxx] e destaca o parágrafo original ao lado.",
            ],
            "TextBox 14": [
                "MINERAÇÃO DE TEXTO 2026.2 · PPGIA/UFRPE — JOSÉ EDSON SEBASTIÃO (PROF. DR. RAFAEL FERREIRA LEITE DE MELLO)",
                "Projeto integrado à dissertação de mestrado sobre pensamento criativo e resiliência educacional no PISA 2022.",
            ],
        },
        "note": (
            "Slide 1 (Introdução): Contextualizar o problema de consultar manuais técnicos do PISA em inglês "
            "sem sofrer com alucinações de LLMs abertos, apresentando o Chat PISA RAG."
        ),
    },
    # -------------------------------------------------------------------------
    # SLIDE 2 — 2. BANCO DE DADOS USADO
    # -------------------------------------------------------------------------
    {
        "src_slide": 4,
        "shapes": {
            "TextBox 1": ["Página 2    |    2. Banco de Dados"],
            "TextBox 2": [["2. Banco de dados ", "e indexação bilíngue"]],
            "TextBox 3": [
                "Documento oficial PISA 2021 Creative Thinking Framework (OCDE) processado, segmentado e traduzido."
            ],
            "TextBox 6": ["56"],
            "TextBox 7": ["páginas oficiais (PDF)"],
            "TextBox 10": ["224"],
            "TextBox 11": ["trechos (chunks)"],
            "TextBox 14": ["1.000"],
            "TextBox 15": ["caracteres por trecho"],
            "TextBox 18": ["150"],
            "TextBox 19": ["caracteres de overlap"],
            "TextBox 22": ["768"],
            "TextBox 23": ["dimensões do vetor"],
            "TextBox 26": ["PT + EN"],
            "TextBox 27": ["base bilíngue indexada"],
            "TextBox 29": ["Preparação da base"],
            "TextBox 31": ["Extração do texto por página via PyMuPDF (Python / Colab)"],
            "TextBox 33": ["Divisão em trechos de 1.000 caracteres respeitando parágrafos"],
            "TextBox 35": ["Vetorização com gemini-embedding-001 normalizado (768d, L2)"],
            "TextBox 37": ["Síntese em português (c.pt) adicionada aos 224 trechos"],
            "TextBox 39": ["Índice JSON estático (1,75 MB) + atualização via GitHub Actions"],
            "Rounded Rectangle 40": ["Rastreabilidade por página"],
            "Rounded Rectangle 41": ["Busca cross-lingue PT → EN"],
            "Rounded Rectangle 42": ["Controle de versão SHA-256"],
            "Rounded Rectangle 43": ["Domínio 100% fechado"],
        },
        "note": (
            "Slide 2 (Banco de dados): Apresentar o corpus oficial da OCDE (56 páginas, 224 chunks de 1.000 caracteres "
            "com overlap de 150, embeddings de 768 dimensões e enriquecimento bilíngue PT+EN)."
        ),
    },
    # -------------------------------------------------------------------------
    # SLIDE 3 — 3. ALGORITMOS DESENVOLVIDOS
    # -------------------------------------------------------------------------
    {
        "src_slide": 11,
        "shapes": {
            "TextBox 1": ["Página 3    |    3. Algoritmos Desenvolvidos"],
            "TextBox 2": [["3. Algoritmos ", "desenvolvidos (RAG Híbrido)"]],
            "TextBox 3": [
                "Pipeline prototipado no Google Colab e implementado na aplicação web combinando busca lexical e semântica."
            ],
            "TextBox 5": ["Busca Esparsa (BM25)", "Okapi BM25 (k1=1,2; b=0,75) para siglas e termos exatos."],
            "TextBox 7": ["Busca Densa (Vetorial)", "Similaridade de cosseno em embeddings de 768 dimensões."],
            "TextBox 9": ["Fusão Híbrida (RRF)", "Reciprocal Rank Fusion (k=60) unindo top-30 denso e esparso."],
            "TextBox 11": ["Geração com Citação", "Resposta em português ancorada nos top-6 trechos [Cxx]."],
            "TextBox 13": [
                "Por que usar busca híbrida (Dense + BM25)?",
                "Os embeddings conectam perguntas em português ao texto original em inglês, enquanto o BM25 garante precisão exata para siglas, códigos de variáveis (ESCS, ICTRES) e termos técnicos.",
            ],
            "TextBox 15": [
                "Interface Editorial e Modo Zero-Key",
                "Leitor do documento à esquerda e chat à direita: clicar em qualquer citação [C96] rola até a página original e destaca o trecho usado, sem exigir chave de API do visitante.",
            ],
            "Rounded Rectangle 16": ["App online: https://joseedsonamorim.github.io/Chat-PISA-RAG/"],
        },
        "note": (
            "Slide 3 (Algoritmos): Explicar os 4 módulos desenvolvidos: BM25 esparso, Embeddings densos 768d, "
            "fusão Reciprocal Rank Fusion (RRF k=60) e geração ancorada com citações clicáveis [Cxx]."
        ),
    },
    # -------------------------------------------------------------------------
    # SLIDE 4 — 4. RESULTADOS
    # -------------------------------------------------------------------------
    {
        "src_slide": 5,
        "shapes": {
            "TextBox 1": ["Página 4    |    4. Resultados"],
            "TextBox 2": [["4. Resultados ", "experimentais (k = 6)"]],
            "TextBox 3": [
                "Avaliação separada da recuperação com consultas em português sobre o manual em inglês (evaluate_rag.py)."
            ],
            "TextBox 6": [
                [
                    "Resultado principal: ",
                    "A busca densa e o RAG Híbrido (RRF) atingiram 100% de revocação (HitRate@6 = 1,000), superando a barreira de idioma do BM25 puro.",
                ]
            ],
        },
        "table": [
            ["Métrica / Critério Avaliado", "BM25 (Esparso)", "Dense / Hybrid RRF"],
            ["HitRate@6 (revocação no top-6)", "0,667", "1,000 (100% de acerto)"],
            ["Precision@6 (densidade útil)", "0,194", "0,639 (Dense) / 0,528 (RRF)"],
            ["MRR@6 (posição do 1º acerto)", "0,389", "0,917 (Dense) / 0,833 (RRF)"],
            ["Pergunta em PT → Manual em EN", "Falhou em 2 de 6 consultas", "Alinhamento semântico total"],
            ["Busca por siglas e termos exatos", "Forte (match literal)", "Preservada pela fusão RRF"],
            ["Perguntas fora do manual", "Score zero / abstenção", "Recusa segura (0 alucinação)"],
            ["Tempo de resposta na interface", "< 0,5 s (no navegador)", "< 0,5 s (local) / ~1,5 s (LLM)"],
        ],
        "note": (
            "Slide 4 (Resultados): Mostrar a comparação objetiva entre BM25 puro (HitRate@6 = 0,667) e "
            "Dense / Hybrid RRF (HitRate@6 = 1,000; MRR@6 = 0,917 / 0,833)."
        ),
    },
    # -------------------------------------------------------------------------
    # SLIDE 5 — 5. CONCLUSÕES E LIÇÕES APRENDIDAS
    # -------------------------------------------------------------------------
    {
        "src_slide": 12,
        "shapes": {
            "TextBox 1": ["Página 5    |    5. Conclusões e Lições Aprendidas"],
            "TextBox 2": [["5. Conclusões ", "e lições aprendidas"]],
            "TextBox 3": [
                "Síntese das entregas concluídas no projeto e aprendizados práticos na disciplina de Mineração de Texto."
            ],
            "TextBox 4": ["Principais conclusões"],
            "TextBox 6": ["1. RAG Híbrido (RRF) garantiu 100% de revocação (HitRate@6 = 1,000) em consultas PT → EN."],
            "TextBox 8": ["2. Citações clicáveis [Cxx] com destaque na página original eliminaram alucinações."],
            "TextBox 10": ["3. Arquitetura web estática no GitHub Pages permitiu acesso público rápido (< 0,5 s)."],
            "TextBox 12": [
                "CÓDIGO E APLICAÇÃO NO AR",
                "GitHub: github.com/joseedsonamorim/Chat-PISA-RAG  |  Web: joseedsonamorim.github.io/Chat-PISA-RAG",
            ],
            "TextBox 14": [
                "Lição 1: A qualidade da busca define o RAG",
                "Nos testes iniciais no Colab, os erros vinham da busca entre idiomas (PT → EN), não do gerador. Combinar embeddings, sínteses em português e fusão RRF resolveu a limitação.",
            ],
            "TextBox 16": [
                "Lição 2: Busca responsável e simplicidade",
                "Declarar a versão do documento (Third Draft 2019), abster-se quando a resposta não está no manual e operar em modo Zero-Key tornam a ferramenta confiável para a pesquisa acadêmica.",
                "Próximo passo: integrar tabelas agregadas de resiliência criativa do PISA 2022.",
            ],
        },
        "note": (
            "Slide 5 (Conclusões e lições aprendidas): Fechar destacando as 3 conclusões principais e as 2 grandes "
            "lições aprendidas (qualidade da recuperação cross-lingue e busca responsável sem expor chaves de API)."
        ),
    },
]


def build() -> None:
    if not TEMPLATE_PPTX.exists():
        raise FileNotFoundError(f"Template not found: {TEMPLATE_PPTX}")

    n_slides = len(PITCH_SLIDES)
    with zipfile.ZipFile(TEMPLATE_PPTX, "r") as zin:
        entries = {name: zin.read(name) for name in zin.namelist()}

    new_entries: dict[str, bytes] = {}
    for name, data in entries.items():
        if name.startswith(
            (
                "ppt/slides/",
                "ppt/notesSlides/",
                "ppt/charts/",
                "ppt/embeddings/",
            )
        ):
            continue
        new_entries[name] = data

    slide_rids = []
    for idx, cfg in enumerate(PITCH_SLIDES, start=1):
        src = cfg["src_slide"]
        s_xml = update_slide_xml(
            entries[f"ppt/slides/slide{src}.xml"],
            cfg["shapes"],
            cfg.get("table"),
        )
        new_entries[f"ppt/slides/slide{idx}.xml"] = s_xml

        ET.register_namespace("", NS["rel"])
        s_rels = ET.fromstring(entries[f"ppt/slides/_rels/slide{src}.xml.rels"])
        for rel in s_rels.findall(f"{{{NS['rel']}}}Relationship"):
            if rel.attrib.get("Target", "").startswith("../notesSlides/"):
                rel.attrib["Target"] = f"../notesSlides/notesSlide{idx}.xml"
        new_entries[f"ppt/slides/_rels/slide{idx}.xml.rels"] = ET.tostring(
            s_rels, encoding="utf-8", xml_declaration=True
        )

        n_xml = update_notes_xml(entries[f"ppt/notesSlides/notesSlide{src}.xml"], cfg["note"])
        new_entries[f"ppt/notesSlides/notesSlide{idx}.xml"] = n_xml

        n_rels = ET.fromstring(entries[f"ppt/notesSlides/_rels/notesSlide{src}.xml.rels"])
        for rel in n_rels.findall(f"{{{NS['rel']}}}Relationship"):
            if rel.attrib.get("Target", "").startswith("../slides/"):
                rel.attrib["Target"] = f"../slides/slide{idx}.xml"
        new_entries[f"ppt/notesSlides/_rels/notesSlide{idx}.xml.rels"] = ET.tostring(
            n_rels, encoding="utf-8", xml_declaration=True
        )
        slide_rids.append((idx, f"rId{10 + idx}", str(255 + idx)))

    ET.register_namespace("", NS["rel"])
    pres_rels = ET.fromstring(entries["ppt/_rels/presentation.xml.rels"])
    for rel in list(pres_rels):
        if rel.attrib.get("Type", "").endswith("/slide"):
            pres_rels.remove(rel)
    for idx, rid, _ in slide_rids:
        ET.SubElement(
            pres_rels,
            f"{{{NS['rel']}}}Relationship",
            {
                "Id": rid,
                "Type": "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide",
                "Target": f"slides/slide{idx}.xml",
            },
        )
    new_entries["ppt/_rels/presentation.xml.rels"] = ET.tostring(
        pres_rels, encoding="utf-8", xml_declaration=True
    )

    pres_xml = ET.fromstring(entries["ppt/presentation.xml"])
    sld_lst = pres_xml.find(f"{P_NS}sldIdLst")
    for child in list(sld_lst):
        sld_lst.remove(child)
    for _, rid, sid in slide_rids:
        ET.SubElement(sld_lst, f"{P_NS}sldId", {"id": sid, f"{R_NS}id": rid})
    new_entries["ppt/presentation.xml"] = ET.tostring(
        pres_xml, encoding="utf-8", xml_declaration=True
    )

    ET.register_namespace("", NS["ct"])
    ct_root = ET.fromstring(entries["[Content_Types].xml"])
    for el in list(ct_root):
        pname = el.attrib.get("PartName", "")
        if pname.startswith(("/ppt/slides/", "/ppt/notesSlides/", "/ppt/charts/")):
            ct_root.remove(el)
    for idx in range(1, n_slides + 1):
        ET.SubElement(
            ct_root,
            f"{{{NS['ct']}}}Override",
            {
                "PartName": f"/ppt/slides/slide{idx}.xml",
                "ContentType": "application/vnd.openxmlformats-officedocument.presentationml.slide+xml",
            },
        )
        ET.SubElement(
            ct_root,
            f"{{{NS['ct']}}}Override",
            {
                "PartName": f"/ppt/notesSlides/notesSlide{idx}.xml",
                "ContentType": "application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml",
            },
        )
    new_entries["[Content_Types].xml"] = ET.tostring(
        ct_root, encoding="utf-8", xml_declaration=True
    )

    first_out = OUT_TARGETS[0]
    with zipfile.ZipFile(first_out, "w", zipfile.ZIP_DEFLATED) as zout:
        for name, data in new_entries.items():
            zout.writestr(name, data)

    for target in OUT_TARGETS[1:]:
        if target.parent.exists():
            shutil.copy2(first_out, target)

    # Sync script into nested tracked repo as well
    nested_script = ROOT / "Chat PISA RAG" / "scripts" / "build_pitch_pptx.py"
    if nested_script.parent.exists():
        shutil.copy2(Path(__file__), nested_script)

    print(f"Generated {first_out} ({first_out.stat().st_size} bytes) with {n_slides} slides.")


if __name__ == "__main__":
    build()
