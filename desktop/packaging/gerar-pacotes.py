#!/usr/bin/env python3
"""Gera os pacotes do BitCofre LABS: manual PDF, .deb e zip de fontes.

Uso: .venv/bin/python packaging/gerar-pacotes.py
Saída em ../pacotes/ (ao lado da pasta bitcofre-labs):
  bitcofre_labs-fontes-<versão>.zip   fontes completos (pasta
                                      bitcofre-labs/; descompactar por
                                      cima preserva .venv e cofres)
  bitcofre-labs_<versão>_all.deb     menu Particular, dados em
                                      ~/.local/share/bitcofre-labs/
                                      preservados em atualizações
  bitcofre_labs-manual.pdf           manual para leigos
  bitcofre_labs-Windows-<versão>.zip pacote Windows: fontes +
                                      INSTALAR-WINDOWS.bat na raiz
                                      (o .exe nasce no Windows)

O zip NUNCA contém .venv, __pycache__ nem cofre nenhum. O manual PDF
usa reportlab se estiver instalado (só para gerar o pacote; o
programa em si não precisa dele).
"""
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PACOTES = RAIZ.parent / "pacotes"
sys.path.insert(0, str(RAIZ))
from bitcofre import __version__ as VERSAO  # noqa: E402
VERSAO_DEB = VERSAO.replace("-", ".")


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


ARQUIVOS_FONTE = [
    "main.py", "README.md", "MANUAL.md", "MANUAL.pdf",
    "MANUAL-WINDOWS.md", "MANUAL-WINDOWS.pdf",
    "MANUAL-ANDROID.md", "MANUAL-ANDROID.pdf",
    "requirements.txt", "teste_ponta_a_ponta.py", ".gitignore",
]
PASTAS_FONTE = ["bitcofre", "tests", "packaging", "assets"]
# Arquivos que sobem para a raiz do pacote Windows (clicar duas
# vezes no INSTALAR-WINDOWS.bat, sem caçar pasta).
ARQUIVOS_RAIZ_WINDOWS = [
    "INSTALAR-WINDOWS.bat", "INICIAR.bat", "DESINSTALAR.bat",
]
# Nunca vai no pacote: ambiente virtual, caches e QUALQUER cofre.
IGNORAR = shutil.ignore_patterns(
    "__pycache__", "*.pyc", ".venv", "*.bitcofre.json",
    "*.bitcofre.json.bak", "preferencias.json",
    # Artefatos da construção Windows (o .exe nasce lá):
    "dist", "build", "*.spec", "*.exe")


def copiar_fontes(destino: Path) -> None:
    destino.mkdir(parents=True, exist_ok=True)
    for nome in ARQUIVOS_FONTE:
        origem = RAIZ / nome
        if origem.exists():
            shutil.copy2(origem, destino / nome)
    for pasta in PASTAS_FONTE:
        shutil.copytree(RAIZ / pasta, destino / pasta, ignore=IGNORAR)


def gerar_zip_fontes() -> Path:
    PACOTES.mkdir(parents=True, exist_ok=True)
    destino = PACOTES / f"bitcofre_labs-fontes-{VERSAO}.zip"
    temporario = PACOTES / "_fontes_tmp" / "bitcofre-labs"
    if temporario.parent.exists():
        shutil.rmtree(temporario.parent)
    copiar_fontes(temporario)
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for arquivo in sorted(temporario.rglob("*")):
            if arquivo.is_file():
                z.write(arquivo, arquivo.relative_to(temporario.parent))
    shutil.rmtree(temporario.parent)
    return destino


def gerar_zip_windows() -> Path:
    """Pacote Windows: fontes + instalador tudo-em-um na raiz.

    O BitCofreLABS.exe só nasce num PC Windows (o
    INSTALAR-WINDOWS.bat gera lá, com o Python oficial e o
    PyInstaller, dependências fixadas); este zip é o que se
    descompacta no Windows. Nunca contém .venv nem cofre.
    """
    PACOTES.mkdir(parents=True, exist_ok=True)
    destino = PACOTES / f"bitcofre_labs-Windows-{VERSAO}.zip"
    temporario = PACOTES / "_windows_tmp" / "BitCofreLABS-Windows"
    if temporario.parent.exists():
        shutil.rmtree(temporario.parent)
    copiar_fontes(temporario)
    shutil.rmtree(temporario / "tests", ignore_errors=True)
    for nome in ARQUIVOS_RAIZ_WINDOWS:
        origem = RAIZ / "packaging" / nome
        if not origem.exists():
            raise SystemExit(f"arquivo Windows faltando: {origem}")
        shutil.copy2(origem, temporario / nome)
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for arquivo in sorted(temporario.rglob("*")):
            if arquivo.is_file():
                z.write(arquivo, arquivo.relative_to(temporario.parent))
    shutil.rmtree(temporario.parent)
    return destino


def gerar_deb() -> Path:
    PACOTES.mkdir(parents=True, exist_ok=True)
    raiz = PACOTES / "_deb_tmp"
    if raiz.exists():
        shutil.rmtree(raiz)
    lib = raiz / "usr" / "lib" / "bitcofre-labs"
    copiar_fontes(lib)
    # Testes, empacotamento e demonstração não vão no .deb.
    shutil.rmtree(lib / "tests", ignore_errors=True)
    shutil.rmtree(lib / "packaging", ignore_errors=True)
    (lib / "teste_ponta_a_ponta.py").unlink(missing_ok=True)
    (lib / ".gitignore").unlink(missing_ok=True)
    # Manuais Windows/Android não vão no .deb (vão nos pacotes deles).
    for nome in ("MANUAL-WINDOWS.md", "MANUAL-WINDOWS.pdf",
                 "MANUAL-ANDROID.md", "MANUAL-ANDROID.pdf"):
        (lib / nome).unlink(missing_ok=True)

    binario = raiz / "usr" / "bin" / "bitcofre-labs"
    binario.parent.mkdir(parents=True, exist_ok=True)
    binario.write_text(
        "#!/bin/sh\nexec python3 /usr/lib/bitcofre-labs/main.py \"$@\"\n")
    binario.chmod(0o755)

    desktop = (raiz / "usr" / "share" / "applications"
               / "bitcofre-labs.desktop")
    desktop.parent.mkdir(parents=True, exist_ok=True)
    desktop.write_text(
        "[Desktop Entry]\nType=Application\nName=BitCofre LABS\n"
        "Comment=Cofre local de senhas do Seu Bit LABS com backup único cifrado\n"
        "Exec=bitcofre-labs\nIcon=bitcofre-labs\nTerminal=false\n"
        "Categories=X-Particular;Utility;Security;\n")

    icone = (raiz / "usr" / "share" / "icons" / "hicolor" / "256x256"
             / "apps" / "bitcofre-labs.png")
    icone.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(RAIZ / "assets" / "bitcofre-labs.png", icone)

    controle = raiz / "DEBIAN" / "control"
    controle.parent.mkdir(parents=True, exist_ok=True)
    controle.write_text(
        "Package: bitcofre-labs\n"
        f"Version: {VERSAO_DEB}\n"
        "Section: utils\nPriority: optional\nArchitecture: all\n"
        "Depends: python3 (>= 3.11), python3-pyside6.qtwidgets, "
        "python3-argon2, python3-cryptography\n"
        "Maintainer: Décio Soares\n"
        "Description: BitCofre LABS — cofre local de senhas do Seu Bit LABS\n"
        " Janela gráfica estilo Seu Bit e versão de terminal. Logo ao\n"
        " abrir pela primeira vez, pede as novas chaves: três perguntas\n"
        " e três respostas que derivam a chave com Argon2id; entradas\n"
        " cifradas com AES-256-GCM. Backup único cifrado para arquivo/pasta\n"
        " escolhida; sem login nem sincronização automática.\n"
        " Dados em ~/.local/share/bitcofre-labs/, preservados em\n"
        " atualizações.\n")

    for caminho in raiz.rglob("*"):
        caminho.chmod(0o755 if caminho.is_dir() else 0o644)
    binario.chmod(0o755)
    destino = PACOTES / f"bitcofre-labs_{VERSAO_DEB}_all.deb"
    subprocess.run(["dpkg-deb", "--build", "--root-owner-group",
                    str(raiz), str(destino)], check=True)
    shutil.rmtree(raiz)
    return destino


def main() -> None:
    manual = gerar_manual_pdf()
    if manual:
        shutil.copy2(manual, PACOTES / "bitcofre_labs-manual.pdf")
        print("manual:", manual)
    for plataforma in ("WINDOWS", "ANDROID"):
        origem = RAIZ / f"MANUAL-{plataforma}.md"
        if origem.exists():
            destino = RAIZ / f"MANUAL-{plataforma}.pdf"
            gerado = gerar_manual_pdf(
                origem, destino,
                f"BitCofre LABS — Manual {plataforma.title()}",
                f"manual {plataforma.title()} para leigos")
            if gerado:
                shutil.copy2(
                    gerado,
                    PACOTES / f"bitcofre_labs-manual-{plataforma.lower()}.pdf")
                print(f"manual {plataforma.lower()}:", gerado)
    print("fontes:", gerar_zip_fontes())
    print("windows:", gerar_zip_windows())
    print("deb:", gerar_deb())


if __name__ == "__main__":
    main()
