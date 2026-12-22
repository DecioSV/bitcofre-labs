#!/usr/bin/env python3
"""Gera MANUAL-IOS.pdf a partir de MANUAL-IOS.md, com índice
clicável, links internos, marcadores e número de página.

Uso: python3 tools/gerar-manual-pdf.py   (precisa de reportlab)
O PDF já vai pronto no pacote; isto é só para regenerar.
"""
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

def gerar_manual_pdf(origem: Path | None = None,
                     destino: Path | None = None,
                     titulo_pdf: str = "BitCofre LABS — Manual do Usuário",
                     rotulo_rodape: str = "manual para leigos") -> Path | None:
    """Manual PDF com índice clicável, links internos e marcadores.

    O índice é montado a partir dos títulos ## e ### do Markdown,
    com número de página (multiBuild faz as passadas necessárias).
    Cada item do índice é um link interno para o título da seção;
    os mesmos títulos viram marcadores (bookmarks) no painel do
    leitor de PDF. Ao fim de cada seção principal vai um link
    discreto "Voltar ao índice".
    """
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib.units import cm
        from reportlab.platypus import (PageBreak, Paragraph,
                                        SimpleDocTemplate, Spacer)
        from reportlab.platypus.tableofcontents import TableOfContents
    except ImportError as erro:
        print(f"AVISO: reportlab indisponível ({erro}); "
              "manual PDF não gerado.")
        return None

    estilos = {
        "h1": ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=18,
                             leading=22, spaceAfter=10),
        "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=13,
                             leading=16, spaceBefore=14, spaceAfter=6,
                             keepWithNext=1),
        "h3": ParagraphStyle("h3", fontName="Helvetica-Bold", fontSize=11.5,
                             leading=14, spaceBefore=10, spaceAfter=4,
                             keepWithNext=1),
        "p": ParagraphStyle("p", fontName="Helvetica", fontSize=11,
                            leading=15, spaceAfter=6),
        "li": ParagraphStyle("li", fontName="Helvetica", fontSize=11,
                             leading=15, leftIndent=14, bulletIndent=4,
                             spaceAfter=3),
        "code": ParagraphStyle("code", fontName="Courier", fontSize=10,
                               leading=13, leftIndent=14, spaceAfter=6),
        "quote": ParagraphStyle("quote", fontName="Helvetica-Oblique",
                                fontSize=11, leading=15, leftIndent=14,
                                spaceAfter=6),
        "voltar": ParagraphStyle("voltar", fontName="Helvetica",
                                 fontSize=9, leading=12, alignment=2,
                                 spaceBefore=8, spaceAfter=2),
        "indice-nota": ParagraphStyle("indice-nota", fontName="Helvetica",
                                      fontSize=10, leading=13,
                                      spaceAfter=6),
    }
    estilos_indice = [
        ParagraphStyle("indice-1", fontName="Helvetica-Bold", fontSize=11,
                       leading=15, leftIndent=0, firstLineIndent=0,
                       spaceBefore=4),
        ParagraphStyle("indice-2", fontName="Helvetica", fontSize=10.5,
                       leading=14, leftIndent=16, firstLineIndent=0),
    ]

    def limpar(texto: str) -> str:
        texto = (texto.replace("&", "&amp;").replace("<", "&lt;")
                 .replace(">", "&gt;"))
        texto = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", texto)
        texto = re.sub(r"(?<!\*)\*([^*]+?)\*(?!\*)", r"<i>\1</i>", texto)
        texto = re.sub(r"`(.+?)`", r"<font face='Courier'>\1</font>", texto)
        return texto

    def texto_puro(texto: str) -> str:
        return re.sub(r"[*`]", "", texto).strip()

    usados: dict[str, int] = {}

    def ancora(texto: str) -> str:
        import unicodedata
        base = unicodedata.normalize("NFKD", texto_puro(texto))
        base = base.encode("ascii", "ignore").decode("ascii").lower()
        base = re.sub(r"[^a-z0-9]+", "-", base).strip("-") or "secao"
        usados[base] = usados.get(base, 0) + 1
        return base if usados[base] == 1 else f"{base}-{usados[base]}"

    class Titulo(Paragraph):
        """Parágrafo-título que vira destino de link e marcador."""

        def __init__(self, texto, estilo, chave, nivel_marcador,
                     nivel_indice):
            super().__init__(limpar(texto), estilo)
            self.chave = chave
            self.texto_puro = texto_puro(texto)
            self.nivel_marcador = nivel_marcador
            self.nivel_indice = nivel_indice

    class ManualPDF(SimpleDocTemplate):
        def afterFlowable(self, flowable):
            if isinstance(flowable, Titulo):
                self.canv.bookmarkPage(flowable.chave)
                if flowable.nivel_marcador is not None:
                    self.canv.addOutlineEntry(
                        flowable.texto_puro, flowable.chave,
                        flowable.nivel_marcador, False)
                if flowable.nivel_indice is not None:
                    self.notify("TOCEntry", (flowable.nivel_indice,
                                             flowable.texto_puro,
                                             self.page, flowable.chave))

    def rodape(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillGray(0.45)
        canvas.drawCentredString(
            A4[0] / 2, 1.2 * cm,
            f"BitCofre LABS — {rotulo_rodape} • página {doc.page}")
        canvas.restoreState()

    fluxo, paragrafo, citacao, em_codigo = [], [], [], False
    indice_inserido = False
    secao_principal_aberta = False

    def despejar():
        if paragrafo:
            fluxo.append(Paragraph(limpar(" ".join(paragrafo)),
                                   estilos["p"]))
            paragrafo.clear()
        if citacao:
            fluxo.append(Paragraph(limpar(" ".join(citacao)),
                                   estilos["quote"]))
            citacao.clear()

    def inserir_indice():
        nonlocal indice_inserido
        indice_inserido = True
        fluxo.append(Titulo("Índice", estilos["h2"], "indice", 0, None))
        fluxo.append(Paragraph(
            "Clique num item para ir direto à seção. O número à "
            "direita é a página.", estilos["indice-nota"]))
        indice = TableOfContents()
        indice.levelStyles = estilos_indice
        indice.dotsMinLevel = 0
        fluxo.append(indice)
        fluxo.append(PageBreak())

    def voltar_ao_indice():
        fluxo.append(Paragraph(
            '<a href="#indice" color="#1E6B3A">↑ Voltar ao índice</a>',
            estilos["voltar"]))

    for linha in (origem or RAIZ / "MANUAL.md").read_text(
            encoding="utf-8").splitlines():
        if linha.strip().startswith("```"):
            despejar()
            em_codigo = not em_codigo
            continue
        if em_codigo:
            fluxo.append(Paragraph(
                limpar(linha).replace(" ", "&nbsp;"), estilos["code"]))
        elif linha.startswith("# "):
            despejar()
            fluxo.append(Titulo(linha[2:], estilos["h1"],
                                ancora(linha[2:]), None, None))
        elif linha.startswith("## "):
            despejar()
            if not indice_inserido:
                inserir_indice()
            elif secao_principal_aberta:
                voltar_ao_indice()
            secao_principal_aberta = True
            fluxo.append(Titulo(linha[3:], estilos["h2"],
                                ancora(linha[3:]), 0, 0))
        elif linha.startswith("### "):
            despejar()
            fluxo.append(Titulo(linha[4:], estilos["h3"],
                                ancora(linha[4:]), 1, 1))
        elif linha.startswith("> "):
            if paragrafo:
                despejar()
            citacao.append(linha[2:].strip())
        elif re.match(r"^\s*[-*] ", linha) or re.match(r"^\s*\d+\. ", linha):
            despejar()
            texto = re.sub(r"^\s*(?:[-*]|\d+\.) ", "", linha)
            fluxo.append(Paragraph(limpar(texto), estilos["li"],
                                   bulletText="•"))
        elif linha.strip() == "":
            despejar()
            fluxo.append(Spacer(1, 4))
        elif linha.startswith(("Produção:", "Idealização",
                               "Ferramentas usadas:")):
            despejar()
            fluxo.append(Paragraph(limpar(linha.strip()), estilos["p"]))
        else:
            if citacao:
                despejar()
            paragrafo.append(linha.strip())
    despejar()
    if not indice_inserido:
        inserir_indice()
    elif secao_principal_aberta:
        voltar_ao_indice()
    destino = destino or RAIZ / "MANUAL.pdf"
    ManualPDF(
        str(destino), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
        topMargin=2 * cm, bottomMargin=2 * cm,
        title=titulo_pdf,
        author="Seu Bit LABS").multiBuild(
            fluxo, onFirstPage=rodape, onLaterPages=rodape)
    return destino



if __name__ == "__main__":
    destino = gerar_manual_pdf(
        origem=RAIZ / "MANUAL-IOS.md",
        destino=RAIZ / "MANUAL-IOS.pdf",
        titulo_pdf="BitCofre LABS para iPhone — Manual do Usuário",
        rotulo_rodape="manual para iPhone")
    print("manual:", destino)
