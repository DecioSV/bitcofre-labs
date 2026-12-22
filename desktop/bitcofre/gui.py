"""Interface gráfica do BitCofre LABS (PySide6), estilo Seu Bit.

Logo ao abrir pela primeira vez — ainda sem cofre definitivo — a
primeira tela já pede as novas chaves: as três perguntas e respostas
definitivas do Patrão, direto, sem caçar menu. Se só existir o cofre
fictício de teste, ele continua acessível sem apagar nada, e o
caminho principal é criar o definitivo. Nas aberturas seguintes, a
tela pede as três respostas para desbloquear.

O núcleo é o mesmo provado no terminal: Argon2id + AES-256-GCM
(bitcofre/crypto.py), mesmo formato de arquivo (bitcofre/vault.py) —
cofre criado na CLI abre aqui e vice-versa. Sem login nem
sincronização automática: o backup único cifrado é exportado para
arquivo/pasta escolhida pelo usuário (ex.: pasta local do Google
Drive) e restaurado pedindo as três respostas. Respostas nunca em
texto puro; área de transferência limpa
após o uso; bloquear limpa os segredos da tela e da memória da
interface (no melhor esforço do Python).

Produção: Seu Bit LABS
Idealização e execução: Décio Soares
Ferramentas usadas: Inkscape; Gimp; Python e; IA
"""
from __future__ import annotations

import copy
import os
import sys
from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QColor, QDesktopServices, QFont, QIcon, QPainter, QPen, QPixmap,
)
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame,
    QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem,
    QMainWindow, QMessageBox, QPlainTextEdit, QPushButton, QRadioButton,
    QScrollArea, QSizePolicy, QSpinBox, QSplitter, QStackedWidget,
    QTabWidget,
    QVBoxLayout, QWidget,
)

from . import (
    __version__, crypto, generator, plataforma, prefs as prefs_mod,
)
from .cli import default_data_dir
from .geometria import geometria_restaurada
from .session import DelayPolicy, Session
from .theme import ICONS
from .vault import (
    BACKUP_FILENAME, GENERIC_OPEN_ERROR, Vault, VaultError, VaultExists,
    VaultOpenError, create_vault, open_vault, read_backup_header,
    read_header, restore_backup,
)

CREDITOS = (
    "Produção: Seu Bit LABS\n"
    "Idealização e execução: Décio Soares\n"
    "Ferramentas usadas: Inkscape; Gimp; Python e; IA"
)

AVISO_HONESTO = (
    "Versão funcional completa, ainda sem auditoria externa "
    "independente. Comece com dados fictícios de teste, migre senhas "
    "reais aos poucos e mantenha backup do cofre cifrado."
)

NOME_COFRE_TESTE = "cofre-teste-ficticio.bitcofre.json"

# Convite discreto ao canal: só abre no clique, sem rede ao iniciar.
URL_CANAL_SEU_BIT = "https://www.youtube.com/@SeuBit-DSV"
TEXTO_CONVITE_CANAL = "☕ Conheça o canal Seu Bit"
TEXTO_CONVITE_SOBRE = (
    "☕ Conheça o canal Seu Bit\n"
    "youtube.com/@SeuBit-DSV"
)

# Texto do Sobre, redação aprovada — não trocar. Os blocos abaixo,
# unidos por uma linha em branco, são exatamente o texto exibido
# no diálogo do botão Sobre e na aba Sobre em Configurações.
BLOCOS_SOBRE = (
    "BitCofre LABS",
    f"Versão {__version__}",
    "Cofre local de senhas e PINs do Seu Bit LABS.\n"
    "Suas senhas ficam cifradas no seu aparelho e o backup também "
    "sai cifrado. Para restaurar, só as três respostas abrem.",
    "Créditos\n"
    "Produção: Seu Bit LABS\n"
    "Idealização e execução: Décio Soares\n"
    "Ferramentas usadas: Inkscape; Gimp; Python e; IA.",
    TEXTO_CONVITE_SOBRE,
    "Sem prazo, sem pressão, só café e confusão.",
    "Aviso: em razão de se tratar de uma criação particular, este "
    "programa ainda não passou por auditoria externa independente. "
    "Teste primeiro com dados fictícios e migre suas senhas reais "
    "aos poucos, mantendo o backup cifrado em lugar seguro.",
)
TEXTO_SOBRE = "\n\n".join(BLOCOS_SOBRE)

# Paleta oficial do BitCofre LABS / Seu Bit.
GRAFITE = "#1E2430"
VERDE_BIT = "#2ECC71"
AMBAR_CAFE = "#F2B705"
OFF_WHITE = "#F7F3E9"


def _pasta_assets() -> Path:
    # Fontes: assets/ ao lado do pacote. Congelado (.exe do
    # PyInstaller): assets/ dentro da extração temporária.
    return plataforma.pasta_assets()


def folha_de_estilo(prefs: dict) -> str:
    """Visual Seu Bit: grafite/verde Bit/âmbar Café/off-white."""
    claro = prefs["aparencia"]["tema"] == "claro"
    alto = prefs["aparencia"]["contraste"] == "alto"
    if claro:
        fundo, painel, campo = OFF_WHITE, "#FFFDF6", "#FFFFFF"
        texto, suave, borda = GRAFITE, "#4A5262", "#C9C2AE"
    else:
        fundo, painel, campo = GRAFITE, "#262E3D", "#141922"
        texto, suave, borda = OFF_WHITE, "#B9C0CC", "#3A4457"
    peso = "700" if alto else "400"
    return f"""
    QMainWindow, QDialog {{ background: {fundo}; color: {texto}; }}
    QWidget {{ color: {texto}; font-size: 11pt; font-weight: {peso}; }}
    QLabel#TituloGrande {{ font-size: 19pt; font-weight: 800; color: {VERDE_BIT if not claro else '#177245'}; }}
    QLabel#Titulo {{ font-size: 14pt; font-weight: 700; }}
    QLabel#Subtitulo {{ color: {suave}; }}
    QLabel#Aviso {{ color: {AMBAR_CAFE if not claro else '#8A6100'}; font-weight: 700; }}
    QLabel#Erro {{ color: #E74C3C; font-weight: 700; }}
    QLabel#Ok {{ color: {VERDE_BIT if not claro else '#177245'}; font-weight: 700; }}
    QFrame#Cartao {{ background: {painel}; border: 1px solid {borda}; border-radius: 12px; }}
    QFrame#AvisoCaixa {{ background: {painel}; border: 2px solid {AMBAR_CAFE}; border-radius: 12px; }}
    QLineEdit, QPlainTextEdit, QSpinBox, QComboBox {{
        background: {campo}; color: {texto}; border: 1px solid {borda};
        border-radius: 8px; padding: 7px 9px; selection-background-color: {VERDE_BIT};
        selection-color: {GRAFITE};
    }}
    QLineEdit:focus, QPlainTextEdit:focus {{ border: 2px solid {VERDE_BIT}; }}
    QPushButton {{
        background: {painel}; color: {texto}; border: 1px solid {borda};
        border-radius: 9px; padding: 8px 14px; font-weight: 600;
    }}
    QPushButton:hover {{ border-color: {VERDE_BIT}; }}
    QPushButton:disabled {{ color: {suave}; }}
    QPushButton#BotaoPrincipal {{
        background: {VERDE_BIT}; color: {GRAFITE}; border: none;
        font-weight: 800; padding: 10px 18px;
    }}
    QPushButton#BotaoPrincipal:disabled {{ background: {borda}; color: {suave}; }}
    QPushButton#BotaoPerigo {{ border-color: #E74C3C; color: #E74C3C; }}
    QPushButton#ConviteCanal {{
        background: transparent; border: none; padding: 4px 2px;
        color: {VERDE_BIT if not claro else '#177245'}; font-weight: 700;
        text-align: right;
    }}
    QPushButton#ConviteCanal:hover {{ text-decoration: underline; }}
    QListWidget {{
        background: {painel}; border: 1px solid {borda}; border-radius: 10px;
        padding: 4px;
    }}
    QListWidget::item {{ padding: 8px; border-radius: 6px; }}
    QListWidget::item:selected {{ background: {VERDE_BIT}; color: {GRAFITE}; font-weight: 700; }}
    QTabWidget::pane {{ border: 1px solid {borda}; border-radius: 10px; background: {painel}; }}
    QTabBar::tab {{ background: {fundo}; color: {texto}; padding: 8px 14px;
        border: 1px solid {borda}; border-bottom: none;
        border-top-left-radius: 8px; border-top-right-radius: 8px; }}
    QTabBar::tab:selected {{ background: {painel}; color: {VERDE_BIT if not claro else '#177245'}; font-weight: 700; }}
    QScrollArea {{ border: none; background: {fundo}; }}
    QScrollArea > QWidget {{ background: {fundo}; }}
    QScrollArea > QWidget > QWidget {{ background: {fundo}; }}
    QStackedWidget {{ background: {fundo}; }}
    QCheckBox, QRadioButton {{ spacing: 8px; }}
    QCheckBox::indicator, QRadioButton::indicator {{
        width: 18px; height: 18px; border: 2px solid {borda};
        border-radius: 5px; background: {campo};
    }}
    QRadioButton::indicator {{ border-radius: 10px; }}
    QCheckBox::indicator:checked, QRadioButton::indicator:checked {{
        background: {VERDE_BIT}; border-color: {VERDE_BIT};
    }}
    """


class IconeWidget(QWidget):
    """Um dos três ícones do BitCofre, desenhado na paleta oficial."""

    def __init__(self, icone: str = "chave-bit", tamanho: int = 64,
                 parent=None):
        super().__init__(parent)
        self.icone = icone if icone in ICONS else "chave-bit"
        self.setFixedSize(tamanho, tamanho)

    def definir_icone(self, icone: str) -> None:
        self.icone = icone if icone in ICONS else "chave-bit"
        self.update()

    def paintEvent(self, _evento) -> None:  # noqa: N802 (Qt)
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        s = float(min(self.width(), self.height()))
        grafite, verde = QColor(GRAFITE), QColor(VERDE_BIT)
        ambar, off = QColor(AMBAR_CAFE), QColor(OFF_WHITE)
        # Fundo grafite arredondado, como o ícone do aplicativo.
        pintor.setPen(Qt.NoPen)
        pintor.setBrush(grafite)
        pintor.drawRoundedRect(1, 1, s - 2, s - 2, s * 0.18, s * 0.18)
        if self.icone == "terminal-seguro":
            pintor.setPen(QPen(verde, max(2.0, s * 0.045)))
            pintor.setBrush(QColor("#141922"))
            pintor.drawRoundedRect(s * 0.14, s * 0.20, s * 0.72, s * 0.60,
                                   s * 0.08, s * 0.08)
            fonte = QFont("monospace")
            fonte.setPixelSize(max(10, int(s * 0.30)))
            fonte.setBold(True)
            pintor.setFont(fonte)
            pintor.setPen(verde)
            pintor.drawText(int(s * 0.22), int(s * 0.58), ">_")
            pintor.setPen(ambar)
            fonte.setPixelSize(max(8, int(s * 0.20)))
            pintor.setFont(fonte)
            pintor.drawText(int(s * 0.24), int(s * 0.76), "****")
        elif self.icone == "cadeado-pixel":
            bloco = s / 8
            pintor.setBrush(off)
            for x, y in ((2, 1), (3, 0), (4, 0), (5, 1), (2, 2), (5, 2)):
                pintor.drawRect(int(x * bloco), int(y * bloco + bloco * 0.4),
                                int(bloco), int(bloco))
            pintor.setBrush(verde)
            pintor.drawRect(int(bloco), int(3.4 * bloco),
                            int(6 * bloco), int(3.6 * bloco))
            pintor.setBrush(grafite)
            pintor.drawRect(int(3.5 * bloco), int(4.4 * bloco),
                            int(bloco), int(bloco))
            pintor.drawRect(int(3.75 * bloco), int(5.4 * bloco),
                            int(bloco * 0.5), int(1.2 * bloco))
            pintor.setBrush(ambar)
            pintor.drawRect(int(4.25 * bloco), int(5.9 * bloco),
                            int(bloco * 0.7), int(bloco * 0.45))
        else:  # chave-bit: cadeado minimalista, o padrão escolhido
            pintor.setPen(QPen(off, max(3.0, s * 0.07),
                               Qt.SolidLine, Qt.RoundCap))
            pintor.setBrush(Qt.NoBrush)
            pintor.drawArc(int(s * 0.30), int(s * 0.12),
                           int(s * 0.40), int(s * 0.42), 0, 180 * 16)
            pintor.drawLine(int(s * 0.30), int(s * 0.33),
                            int(s * 0.30), int(s * 0.48))
            pintor.drawLine(int(s * 0.70), int(s * 0.33),
                            int(s * 0.70), int(s * 0.48))
            pintor.setPen(Qt.NoPen)
            pintor.setBrush(verde)
            pintor.drawRoundedRect(int(s * 0.18), int(s * 0.44),
                                   int(s * 0.64), int(s * 0.44),
                                   s * 0.08, s * 0.08)
            pintor.setBrush(grafite)
            pintor.drawEllipse(int(s * 0.43), int(s * 0.55),
                               int(s * 0.14), int(s * 0.14))
            pintor.drawRect(int(s * 0.475), int(s * 0.64),
                            int(s * 0.05), int(s * 0.16))
            pintor.setBrush(ambar)
            pintor.drawRect(int(s * 0.525), int(s * 0.70),
                            int(s * 0.09), int(s * 0.05))
            pintor.drawRect(int(s * 0.525), int(s * 0.77),
                            int(s * 0.07), int(s * 0.05))
        pintor.end()


class CampoSegredo(QWidget):
    """Campo mascarado com mostrar/ocultar e contagem de caracteres.

    A contagem é só o tamanho (normalizado, para respostas): ajuda a
    enxergar se entrou caractere a mais ou a menos sem mostrar o
    conteúdo — a lição do campo mascarado do terminal.
    """

    def __init__(self, normalizar: bool = True, parent=None):
        super().__init__(parent)
        self.normalizar = normalizar
        self.campo = QLineEdit()
        self.campo.setEchoMode(QLineEdit.Password)
        self.campo.setPlaceholderText("digite aqui (fica escondido)")
        self.botao_mostrar = QPushButton("Mostrar")
        self.botao_mostrar.setCheckable(True)
        self.botao_mostrar.setToolTip("Mostrar ou esconder o que foi digitado")
        self.contagem = QLabel("0 caracteres")
        self.contagem.setObjectName("Subtitulo")
        linha = QHBoxLayout(self)
        linha.setContentsMargins(0, 0, 0, 0)
        linha.addWidget(self.campo, 1)
        linha.addWidget(self.botao_mostrar)
        linha.addWidget(self.contagem)
        self.campo.textChanged.connect(self._atualizar_contagem)
        self.botao_mostrar.toggled.connect(self._alternar_visibilidade)

    def _alternar_visibilidade(self, mostrar: bool) -> None:
        self.campo.setEchoMode(QLineEdit.Normal if mostrar
                               else QLineEdit.Password)
        self.botao_mostrar.setText("Ocultar" if mostrar else "Mostrar")

    def _atualizar_contagem(self, _texto: str = "") -> None:
        self.contagem.setText(f"{len(self.valor_normalizado())} caracteres")

    def texto(self) -> str:
        return crypto.clean_typed_secret(self.campo.text())

    def valor_normalizado(self) -> str:
        if self.normalizar:
            return crypto.normalize_answer(self.campo.text())
        return crypto.clean_typed_secret(self.campo.text())

    def definir_texto(self, texto: str) -> None:
        self.campo.setText(texto)

    def limpar(self) -> None:
        self.campo.clear()
        self.botao_mostrar.setChecked(False)


class FormularioPerguntas(QWidget):
    """As três perguntas/respostas com confirmação e avisos.

    Usado na primeira abertura (novas chaves definitivas) e na troca
    de perguntas com o cofre aberto.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.perguntas: list[QLineEdit] = []
        self.respostas: list[CampoSegredo] = []
        self.repeticoes: list[CampoSegredo] = []
        self.retornos: list[QLabel] = []
        for i in (1, 2, 3):
            cartao = QFrame()
            cartao.setObjectName("Cartao")
            dentro = QVBoxLayout(cartao)
            rotulo = QLabel(f"Pergunta {i} de 3")
            rotulo.setObjectName("Titulo")
            dentro.addWidget(rotulo)
            pergunta = QLineEdit()
            pergunta.setPlaceholderText(
                "Ex.: Qual é a frase que só eu sei sobre o café?")
            dentro.addWidget(pergunta)
            dentro.addWidget(QLabel("Resposta (fica escondida):"))
            resposta = CampoSegredo()
            dentro.addWidget(resposta)
            dentro.addWidget(QLabel("Repita a resposta:"))
            repeticao = CampoSegredo()
            dentro.addWidget(repeticao)
            retorno = QLabel("")
            retorno.setWordWrap(True)
            dentro.addWidget(retorno)
            layout.addWidget(cartao)
            self.perguntas.append(pergunta)
            self.respostas.append(resposta)
            self.repeticoes.append(repeticao)
            self.retornos.append(retorno)
            for campo in (pergunta, resposta.campo, repeticao.campo):
                campo.textChanged.connect(self.atualizar_retornos)
        aviso = QLabel(
            "Antes de continuar, confirme: as perguntas ficam "
            "visíveis no desbloqueio, não há recuperação se eu "
            "esquecer uma resposta, e as respostas precisam ser "
            "fortes e nada óbvias.")
        aviso.setWordWrap(True)
        layout.addWidget(aviso)
        self.entendi = QCheckBox("Entendi os avisos acima.")
        layout.addWidget(self.entendi)

    def atualizar_retornos(self, _texto: str = "") -> None:
        for resposta, repeticao, retorno in zip(
                self.respostas, self.repeticoes, self.retornos):
            primeira = resposta.valor_normalizado()
            segunda = repeticao.valor_normalizado()
            if not primeira and not segunda:
                retorno.setText("")
                retorno.setObjectName("Subtitulo")
            elif primeira == segunda:
                retorno.setText(
                    f"✓ As duas digitações conferem "
                    f"({len(primeira)} caracteres).")
                retorno.setObjectName("Ok")
            else:
                retorno.setText(
                    f"As duas digitações não conferem (primeira: "
                    f"{len(primeira)} caracteres; repetição: "
                    f"{len(segunda)}). Confira e tente de novo.")
                retorno.setObjectName("Erro")
            retorno.style().unpolish(retorno)
            retorno.style().polish(retorno)

    def valido(self) -> bool:
        if not self.entendi.isChecked():
            return False
        for pergunta, resposta, repeticao in zip(
                self.perguntas, self.respostas, self.repeticoes):
            primeira = resposta.valor_normalizado()
            if not pergunta.text().strip() or not primeira:
                return False
            if primeira != repeticao.valor_normalizado():
                return False
        return True

    def valores(self) -> tuple[list[str], list[str]]:
        perguntas = [p.text().strip() for p in self.perguntas]
        respostas = [r.texto() for r in self.respostas]
        return perguntas, respostas

    def limpar_segredos(self) -> None:
        for campo in self.respostas + self.repeticoes:
            campo.limpar()
        self.entendi.setChecked(False)
        self.atualizar_retornos()


def _rolavel(conteudo: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(conteudo)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    return area


def _caixa_aviso(textos: list[str]) -> QFrame:
    caixa = QFrame()
    caixa.setObjectName("AvisoCaixa")
    layout = QVBoxLayout(caixa)
    for texto in textos:
        rotulo = QLabel(texto)
        rotulo.setWordWrap(True)
        layout.addWidget(rotulo)
    return caixa


def _conteudo_sobre(abrir_canal) -> QWidget:
    """Conteúdo único do Sobre: aba em Configurações e diálogo do
    botão visível no cabeçalho mostram exatamente o mesmo texto
    aprovado (BLOCOS_SOBRE). O convite é o único elemento
    clicável e só abre o canal no clique."""
    pagina = QWidget()
    layout = QVBoxLayout(pagina)
    layout.setSpacing(12)
    elementos = []
    for indice, bloco in enumerate(BLOCOS_SOBRE):
        if bloco == TEXTO_CONVITE_SOBRE:
            convite = QPushButton(bloco)
            convite.setObjectName("ConviteCanal")
            convite.setToolTip(
                "Abre o canal Seu Bit no navegador padrão, só ao "
                "clicar: " + URL_CANAL_SEU_BIT)
            convite.setCursor(Qt.PointingHandCursor)
            convite.clicked.connect(abrir_canal)
            layout.addWidget(convite, 0, Qt.AlignLeft)
            elementos.append(convite)
            pagina.convite_canal = convite
            continue
        rotulo = QLabel(bloco)
        rotulo.setWordWrap(True)
        if indice == 0:
            rotulo.setObjectName("Titulo")
        layout.addWidget(rotulo)
        elementos.append(rotulo)
    layout.addStretch(1)
    pagina.elementos_sobre = elementos
    return pagina


class DialogoSobre(QDialog):
    """Sobre, aberto pelo botão visível no cabeçalho da janela."""

    def __init__(self, janela: "JanelaPrincipal", parent=None):
        super().__init__(parent or janela)
        self.janela = janela
        self.setWindowTitle("Sobre — BitCofre LABS")
        self.setMinimumSize(380, 420)
        self.resize(520, 560)
        layout = QVBoxLayout(self)
        self.conteudo = _conteudo_sobre(janela.abrir_canal_seu_bit)
        self.convite_canal = self.conteudo.convite_canal
        layout.addWidget(_rolavel(self.conteudo), 1)
        botoes = QHBoxLayout()
        botoes.addStretch(1)
        fechar = QPushButton("Fechar")
        fechar.setObjectName("BotaoPrincipal")
        fechar.clicked.connect(self.accept)
        botoes.addWidget(fechar)
        layout.addLayout(botoes)


class DialogoEntrada(QDialog):
    """Adicionar/editar uma entrada do cofre."""

    def __init__(self, janela: "JanelaPrincipal", entrada: dict | None = None,
                 senha_inicial: str = "", parent=None):
        super().__init__(parent or janela)
        self.janela = janela
        self.entrada_id = entrada["id"] if entrada else None
        self.setWindowTitle("Editar entrada" if entrada else "Nova entrada")
        self.setMinimumSize(420, 380)
        layout = QVBoxLayout(self)
        titulo = QLabel(self.windowTitle())
        titulo.setObjectName("Titulo")
        layout.addWidget(titulo)

        layout.addWidget(QLabel("Título (obrigatório):"))
        self.titulo = QLineEdit(entrada["titulo"] if entrada else "")
        self.titulo.setPlaceholderText("Ex.: Banco, e-mail, site da loja…")
        layout.addWidget(self.titulo)
        layout.addWidget(QLabel("Usuário:"))
        self.usuario = QLineEdit(entrada["usuario"] if entrada else "")
        layout.addWidget(self.usuario)
        layout.addWidget(QLabel("Senha (fica escondida):"))
        self.senha = CampoSegredo(normalizar=False)
        self.senha.definir_texto(
            entrada["senha"] if entrada else senha_inicial)
        layout.addWidget(self.senha)
        linha_gerar = QHBoxLayout()
        linha_gerar.addStretch(1)
        botao_gerar = QPushButton("Gerar senha forte")
        botao_gerar.clicked.connect(self._gerar)
        linha_gerar.addWidget(botao_gerar)
        layout.addLayout(linha_gerar)
        layout.addWidget(QLabel("PIN (se o site pedir; fica escondido):"))
        self.pin = CampoSegredo(normalizar=False)
        self.pin.definir_texto(entrada.get("pin", "") if entrada else "")
        layout.addWidget(self.pin)
        layout.addWidget(QLabel("URL (endereço do site):"))
        self.url = QLineEdit(entrada["url"] if entrada else "")
        layout.addWidget(self.url)
        layout.addWidget(QLabel("Notas:"))
        self.notas = QPlainTextEdit(entrada["notas"] if entrada else "")
        self.notas.setMinimumHeight(70)
        layout.addWidget(self.notas)
        self.erro = QLabel("")
        self.erro.setObjectName("Erro")
        self.erro.setWordWrap(True)
        layout.addWidget(self.erro)
        botoes = QHBoxLayout()
        botoes.addStretch(1)
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        salvar = QPushButton("Salvar no cofre")
        salvar.setObjectName("BotaoPrincipal")
        salvar.clicked.connect(self._salvar)
        botoes.addWidget(cancelar)
        botoes.addWidget(salvar)
        layout.addLayout(botoes)

    def _gerar(self) -> None:
        gerada = generator.generate_from_prefs(self.janela.prefs["gerador"])
        self.senha.definir_texto(gerada)
        self.senha.botao_mostrar.setChecked(True)

    def dados(self) -> dict:
        return {
            "titulo": self.titulo.text().strip(),
            "usuario": self.usuario.text(),
            "senha": self.senha.texto(),
            "pin": self.pin.texto(),
            "url": self.url.text().strip(),
            "notas": self.notas.toPlainText(),
        }

    def _salvar(self) -> None:
        if not self.titulo.text().strip():
            self.erro.setText("A entrada precisa de um título.")
            return
        ok, mensagem = self.janela.salvar_entrada(
            self.dados(), self.entrada_id)
        if ok:
            self.accept()
        else:
            self.erro.setText(mensagem)


class DialogoRestaurarBackup(QDialog):
    """Restaurar backup único: pede somente as três respostas."""

    def __init__(self, janela: "JanelaPrincipal", origem: Path,
                 perguntas: list[str], parent=None):
        super().__init__(parent or janela)
        self.janela = janela
        self.origem = Path(origem)
        self.setWindowTitle("Restaurar backup — BitCofre LABS")
        self.setMinimumSize(460, 420)
        layout = QVBoxLayout(self)
        titulo = QLabel("Restaurar o backup cifrado")
        titulo.setObjectName("Titulo")
        layout.addWidget(titulo)
        aviso = QLabel(
            "Responda às três perguntas do backup. Se as respostas "
            "baterem, o backup substitui o cofre atual. Se não "
            "baterem, nada é alterado.")
        aviso.setWordWrap(True)
        layout.addWidget(aviso)
        self.respostas: list[CampoSegredo] = []
        for i, pergunta in enumerate(perguntas, start=1):
            rotulo = QLabel(f"{i}. {pergunta}")
            rotulo.setWordWrap(True)
            layout.addWidget(rotulo)
            campo = CampoSegredo()
            campo.campo.returnPressed.connect(self._restaurar)
            layout.addWidget(campo)
            self.respostas.append(campo)
        self.erro = QLabel("")
        self.erro.setObjectName("Erro")
        self.erro.setWordWrap(True)
        layout.addWidget(self.erro)
        botoes = QHBoxLayout()
        botoes.addStretch(1)
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        self.botao_restaurar = QPushButton("Conferir e restaurar")
        self.botao_restaurar.setObjectName("BotaoPrincipal")
        self.botao_restaurar.clicked.connect(self._restaurar)
        botoes.addWidget(cancelar)
        botoes.addWidget(self.botao_restaurar)
        layout.addLayout(botoes)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._contagem)

    def _contagem(self) -> None:
        espera = self.janela._espera_restauracao
        if espera <= 0:
            self._timer.stop()
            self.botao_restaurar.setEnabled(True)
            self.botao_restaurar.setText("Conferir e restaurar")
        else:
            self.botao_restaurar.setEnabled(False)
            self.botao_restaurar.setText(f"Aguarde {espera:.0f} s…")

    def _restaurar(self) -> None:
        respostas = [campo.texto() for campo in self.respostas]
        ok, mensagem = self.janela.restaurar_backup(self.origem, respostas)
        for campo in self.respostas:
            campo.limpar()
        if ok:
            self.accept()
            QMessageBox.information(self.janela, "BitCofre LABS", mensagem)
        else:
            self.erro.setText(mensagem)
            if self.janela._espera_restauracao > 0:
                self._contagem()
                self._timer.start(250)


class DialogoGerador(QDialog):
    """Gerador de senhas integrado, com copiar (e limpeza depois)."""

    def __init__(self, janela: "JanelaPrincipal", parent=None):
        super().__init__(parent or janela)
        self.janela = janela
        self.setWindowTitle("Gerador de senhas — BitCofre LABS")
        self.setMinimumSize(440, 420)
        ger = janela.prefs["gerador"]
        layout = QVBoxLayout(self)
        titulo = QLabel("Gerador de senhas")
        titulo.setObjectName("Titulo")
        layout.addWidget(titulo)
        layout.addWidget(QLabel(
            "Usa a aleatoriedade do sistema operacional (módulo "
            "secrets). A senha gerada não fica guardada em lugar "
            "nenhum, a menos que você peça para guardar no cofre."))
        linha = QHBoxLayout()
        linha.addWidget(QLabel("Comprimento:"))
        self.comprimento = QSpinBox()
        self.comprimento.setRange(8, 128)
        self.comprimento.setValue(int(ger["comprimento"]))
        linha.addWidget(self.comprimento)
        linha.addWidget(QLabel("caracteres"))
        linha.addStretch(1)
        layout.addLayout(linha)
        self.opcoes: dict[str, QCheckBox] = {}
        for chave, rotulo in (
                ("maiusculas", "Maiúsculas (ABC)"),
                ("minusculas", "Minúsculas (abc)"),
                ("digitos", "Dígitos (123)"),
                ("simbolos", "Símbolos (!@#)"),
                ("evitar_ambiguos",
                 "Evitar caracteres ambíguos (I, l, 1, O, 0)")):
            caixa = QCheckBox(rotulo)
            caixa.setChecked(bool(ger[chave]))
            self.opcoes[chave] = caixa
            layout.addWidget(caixa)
        self.resultado = QLineEdit()
        self.resultado.setReadOnly(True)
        self.resultado.setPlaceholderText("Clique em Gerar…")
        layout.addWidget(self.resultado)
        self.erro = QLabel("")
        self.erro.setObjectName("Erro")
        self.erro.setWordWrap(True)
        layout.addWidget(self.erro)
        botoes = QHBoxLayout()
        gerar = QPushButton("Gerar")
        gerar.setObjectName("BotaoPrincipal")
        gerar.clicked.connect(self.gerar)
        copiar = QPushButton("Copiar")
        copiar.clicked.connect(
            lambda: self.janela.copiar_texto(
                self.resultado.text(), "Senha gerada"))
        botoes.addWidget(gerar)
        botoes.addWidget(copiar)
        if janela.vault is not None:
            guardar = QPushButton("Guardar como entrada…")
            guardar.clicked.connect(self._guardar)
            botoes.addWidget(guardar)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.accept)
        botoes.addWidget(fechar)
        layout.addLayout(botoes)
        self.gerar()

    def opcoes_gerador(self) -> dict:
        opcoes = {"comprimento": self.comprimento.value()}
        for chave, caixa in self.opcoes.items():
            opcoes[chave] = caixa.isChecked()
        return opcoes

    def gerar(self) -> str:
        opcoes = self.opcoes_gerador()
        try:
            senha = generator.generate_from_prefs(opcoes)
        except ValueError as exc:
            self.erro.setText(str(exc))
            return ""
        self.erro.setText("")
        self.resultado.setText(senha)
        # Lembra as opções para a próxima vez (sem guardar a senha).
        self.janela.prefs["gerador"].update(opcoes)
        self.janela.salvar_prefs()
        return senha

    def _guardar(self) -> None:
        if not self.resultado.text():
            self.gerar()
        dialogo = DialogoEntrada(
            self.janela, senha_inicial=self.resultado.text(), parent=self)
        if dialogo.exec() == QDialog.Accepted:
            self.accept()


class DialogoTrocarPerguntas(QDialog):
    """Trocar as três perguntas/respostas com o cofre aberto."""

    def __init__(self, janela: "JanelaPrincipal", parent=None):
        super().__init__(parent or janela)
        self.janela = janela
        self.setWindowTitle("Trocar perguntas e respostas")
        self.setMinimumSize(480, 520)
        conteudo = QWidget()
        layout = QVBoxLayout(conteudo)
        titulo = QLabel("Novas perguntas e respostas")
        titulo.setObjectName("Titulo")
        layout.addWidget(titulo)
        layout.addWidget(_caixa_aviso([
            "As entradas continuam as mesmas; muda só a chave. A "
            "partir da troca, o cofre abre com as respostas NOVAS — "
            "as antigas deixam de valer (a cópia .bak de segurança, "
            "se ligada, ainda abre com as antigas).",
            "As perguntas novas ficam visíveis no desbloqueio e não "
            "há recuperação se uma resposta for esquecida.",
        ]))
        self.formulario = FormularioPerguntas()
        layout.addWidget(self.formulario)
        self.erro = QLabel("")
        self.erro.setObjectName("Erro")
        self.erro.setWordWrap(True)
        layout.addWidget(self.erro)
        botoes = QHBoxLayout()
        botoes.addStretch(1)
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        trocar = QPushButton("Trocar as chaves")
        trocar.setObjectName("BotaoPrincipal")
        trocar.setEnabled(False)
        trocar.clicked.connect(self._trocar)
        botoes.addWidget(cancelar)
        botoes.addWidget(trocar)
        layout.addLayout(botoes)
        self.botao_trocar = trocar
        for campo in (self.formulario.perguntas
                      + [c.campo for c in self.formulario.respostas]
                      + [c.campo for c in self.formulario.repeticoes]):
            campo.textChanged.connect(self._atualizar_botao)
        self.formulario.entendi.toggled.connect(self._atualizar_botao)
        externo = QVBoxLayout(self)
        externo.addWidget(_rolavel(conteudo))

    def _atualizar_botao(self, _valor=None) -> None:
        self.botao_trocar.setEnabled(self.formulario.valido())

    def _trocar(self) -> None:
        perguntas, respostas = self.formulario.valores()
        ok, mensagem = self.janela.trocar_perguntas(perguntas, respostas)
        if ok:
            self.formulario.limpar_segredos()
            self.accept()
        else:
            self.erro.setText(mensagem)


class DialogoConfiguracoes(QDialog):
    """Configurações: aparência, segurança, gerador, cofre, sobre.

    Edita uma cópia; só grava no Salvar. As preferências nunca
    guardam segredo (o módulo prefs recusa chave que pareça segredo).
    """

    def __init__(self, janela: "JanelaPrincipal", parent=None):
        super().__init__(parent or janela)
        self.janela = janela
        self.rascunho = copy.deepcopy(janela.prefs)
        self.setWindowTitle("Configurações — BitCofre LABS")
        self.setMinimumSize(520, 480)
        layout = QVBoxLayout(self)
        abas = QTabWidget()
        abas.addTab(_rolavel(self._aba_aparencia()), "Aparência")
        abas.addTab(_rolavel(self._aba_seguranca()), "Segurança da sessão")
        abas.addTab(_rolavel(self._aba_gerador()), "Gerador de senhas")
        abas.addTab(_rolavel(self._aba_cofre()), "Cofre local")
        abas.addTab(_rolavel(self._aba_sobre()), "Sobre")
        layout.addWidget(abas, 1)
        botoes = QHBoxLayout()
        restaurar = QPushButton("Restaurar padrão")
        restaurar.clicked.connect(self._restaurar)
        botoes.addWidget(restaurar)
        botoes.addStretch(1)
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        salvar = QPushButton("Salvar")
        salvar.setObjectName("BotaoPrincipal")
        salvar.clicked.connect(self._salvar)
        botoes.addWidget(cancelar)
        botoes.addWidget(salvar)
        layout.addLayout(botoes)

    # -- abas ---------------------------------------------------------
    def _aba_aparencia(self) -> QWidget:
        ap = self.rascunho["aparencia"]
        pagina = QWidget()
        layout = QVBoxLayout(pagina)
        layout.addWidget(QLabel("Ícone do BitCofre (prévia dos três):"))
        self.radios_icone: dict[str, QRadioButton] = {}
        linha = QHBoxLayout()
        for icone_id, dados in ICONS.items():
            coluna = QVBoxLayout()
            coluna.addWidget(IconeWidget(icone_id, 64),
                             alignment=Qt.AlignCenter)
            radio = QRadioButton(dados["nome"] + (
                " (padrão)" if icone_id == "chave-bit" else ""))
            radio.setChecked(ap["icone"] == icone_id)
            self.radios_icone[icone_id] = radio
            coluna.addWidget(radio, alignment=Qt.AlignCenter)
            linha.addLayout(coluna)
        layout.addLayout(linha)
        layout.addWidget(QLabel("Tema:"))
        self.tema = QComboBox()
        self.tema.addItem("Grafite (fundo escuro)", "grafite")
        self.tema.addItem("Claro (fundo off-white)", "claro")
        self.tema.setCurrentIndex(
            0 if ap["tema"] == "grafite" else 1)
        layout.addWidget(self.tema)
        layout.addWidget(QLabel("Contraste:"))
        self.contraste = QComboBox()
        self.contraste.addItem("Normal", "normal")
        self.contraste.addItem("Alto", "alto")
        self.contraste.setCurrentIndex(
            0 if ap["contraste"] == "normal" else 1)
        layout.addWidget(self.contraste)
        self.banner = QCheckBox(
            "Mostrar o banner ao abrir na versão de terminal (--cli)")
        self.banner.setChecked(bool(ap["banner_ao_abrir"]))
        layout.addWidget(self.banner)
        layout.addStretch(1)
        return pagina

    def _spin(self, valor: int, minimo: int, maximo: int,
              sufixo: str = "") -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(minimo, maximo)
        spin.setValue(int(valor))
        if sufixo:
            spin.setSuffix(sufixo)
        return spin

    def _aba_seguranca(self) -> QWidget:
        seg = self.rascunho["seguranca_sessao"]
        pagina = QWidget()
        layout = QVBoxLayout(pagina)
        layout.addWidget(QLabel(
            "Bloquear sozinho após inatividade (0 = nunca):"))
        self.timeout = self._spin(seg["timeout_minutos"], 0, 240, " min")
        layout.addWidget(self.timeout)
        layout.addWidget(QLabel(
            "Atraso após erro de abertura (dobra a cada erro):"))
        self.atraso_base = self._spin(
            seg["atraso_base_segundos"], 0, 30, " s")
        layout.addWidget(self.atraso_base)
        layout.addWidget(QLabel("Teto do atraso progressivo:"))
        self.atraso_maximo = self._spin(
            seg["atraso_maximo_segundos"], 0, 600, " s")
        layout.addWidget(self.atraso_maximo)
        layout.addWidget(QLabel(
            "Limpar a área de transferência depois de copiar "
            "(0 = não limpar sozinho):"))
        self.limpar_area = self._spin(
            seg["limpar_area_transferencia_segundos"], 0, 300, " s")
        layout.addWidget(self.limpar_area)
        layout.addWidget(QLabel(
            "Tempo que uma senha mostrada fica visível:"))
        self.mostrar_valor = self._spin(
            seg["mostrar_valor_segundos"], 3, 60, " s")
        layout.addWidget(self.mostrar_valor)
        self.confirmar = QCheckBox(
            "Confirmar ações como excluir entrada")
        self.confirmar.setChecked(
            bool(self.rascunho["terminal"]["confirmar_acoes"]))
        layout.addWidget(self.confirmar)
        layout.addWidget(_caixa_aviso([
            "Honestidade: o atraso vale nesta janela do programa. "
            "Contra uma cópia do arquivo atacada por fora, a defesa "
            "é o Argon2id (64 MiB, 3 passadas) e respostas fortes.",
        ]))
        layout.addStretch(1)
        return pagina

    def _aba_gerador(self) -> QWidget:
        ger = self.rascunho["gerador"]
        pagina = QWidget()
        layout = QVBoxLayout(pagina)
        layout.addWidget(QLabel("Comprimento padrão:"))
        self.ger_comprimento = self._spin(ger["comprimento"], 8, 128,
                                          " caracteres")
        layout.addWidget(self.ger_comprimento)
        self.ger_opcoes: dict[str, QCheckBox] = {}
        for chave, rotulo in (
                ("maiusculas", "Maiúsculas (ABC)"),
                ("minusculas", "Minúsculas (abc)"),
                ("digitos", "Dígitos (123)"),
                ("simbolos", "Símbolos (!@#)"),
                ("evitar_ambiguos",
                 "Evitar caracteres ambíguos (I, l, 1, O, 0)")):
            caixa = QCheckBox(rotulo)
            caixa.setChecked(bool(ger[chave]))
            self.ger_opcoes[chave] = caixa
            layout.addWidget(caixa)
        layout.addStretch(1)
        return pagina

    def _aba_cofre(self) -> QWidget:
        janela = self.janela
        pagina = QWidget()
        layout = QVBoxLayout(pagina)
        for texto in (
                f"Pasta de dados: {janela.data_dir}",
                f"Arquivo do cofre: {janela.vault_path} "
                f"({'existe' if janela.vault_path.exists() else 'ainda não existe'})",
                f"Preferências: {janela.prefs_path} (sem segredos)",
                "Backup: único e cifrado, exportado para arquivo/pasta "
                "escolhida por você. Sem login nem sincronização "
                "automática nesta versão.",
                "Atualizar o programa nunca sobrescreve o cofre: ele "
                "mora na sua pasta de dados, separado dos fontes."):
            rotulo = QLabel(texto)
            rotulo.setWordWrap(True)
            layout.addWidget(rotulo)
        self.backup = QCheckBox(
            "Cópia .bak antes de salvar (também cifrada)")
        self.backup.setChecked(bool(
            self.rascunho["cofre_local"]["backup_antes_de_salvar"]))
        layout.addWidget(self.backup)
        botoes = QHBoxLayout()
        exportar = QPushButton("Exportar backup cifrado…")
        exportar.clicked.connect(janela.exportar_com_dialogo)
        importar = QPushButton("Restaurar backup cifrado…")
        importar.clicked.connect(janela.restaurar_com_dialogo)
        botoes.addWidget(exportar)
        botoes.addWidget(importar)
        layout.addLayout(botoes)
        layout.addStretch(1)
        return pagina

    def _aba_sobre(self) -> QWidget:
        return _conteudo_sobre(self.janela.abrir_canal_seu_bit)

    # -- salvar ---------------------------------------------------------
    def _restaurar(self) -> None:
        padrao = prefs_mod.default_prefs()
        # Geometria da janela e caminho do cofre não são "padrão de
        # fábrica" para apagar: preserva os atuais.
        padrao["janela"] = copy.deepcopy(self.janela.prefs["janela"])
        padrao["cofre_local"]["caminho"] = \
            self.janela.prefs["cofre_local"]["caminho"]
        self.janela.aplicar_prefs(padrao)
        self.accept()

    def _salvar(self) -> None:
        r = self.rascunho
        for icone_id, radio in self.radios_icone.items():
            if radio.isChecked():
                r["aparencia"]["icone"] = icone_id
        r["aparencia"]["tema"] = self.tema.currentData()
        r["aparencia"]["contraste"] = self.contraste.currentData()
        r["aparencia"]["banner_ao_abrir"] = self.banner.isChecked()
        seg = r["seguranca_sessao"]
        seg["timeout_minutos"] = self.timeout.value()
        seg["atraso_base_segundos"] = self.atraso_base.value()
        seg["atraso_maximo_segundos"] = self.atraso_maximo.value()
        seg["limpar_area_transferencia_segundos"] = self.limpar_area.value()
        seg["mostrar_valor_segundos"] = self.mostrar_valor.value()
        r["terminal"]["confirmar_acoes"] = self.confirmar.isChecked()
        r["gerador"]["comprimento"] = self.ger_comprimento.value()
        for chave, caixa in self.ger_opcoes.items():
            r["gerador"][chave] = caixa.isChecked()
        r["cofre_local"]["backup_antes_de_salvar"] = self.backup.isChecked()
        self.janela.aplicar_prefs(r)
        self.accept()


class JanelaPrincipal(QMainWindow):
    """Janela do BitCofre: criar chaves / desbloquear / cofre aberto."""

    def __init__(self, data_dir: Path, vault_path: Path | None = None,
                 prefs_path: Path | None = None,
                 kdf_params: dict | None = None, parent=None):
        super().__init__(parent)
        self.data_dir = Path(data_dir)
        self.prefs_path = (Path(prefs_path) if prefs_path
                           else self.data_dir / "preferencias.json")
        self.prefs = prefs_mod.load_prefs(self.prefs_path)
        self.caminho_definitivo = (
            self.data_dir / self.prefs["cofre_local"]["arquivo"])
        self.cofre_explicito = vault_path is not None
        if vault_path is not None:
            self.vault_path = Path(vault_path)
        elif self.prefs["cofre_local"]["caminho"]:
            self.vault_path = Path(
                self.prefs["cofre_local"]["caminho"]).expanduser()
        else:
            self.vault_path = self.caminho_definitivo
        self.kdf_params = kdf_params  # só testes usam parâmetros rápidos
        self.vault: Vault | None = None
        seg = self.prefs["seguranca_sessao"]
        self.session = Session(seg["timeout_minutos"])
        self.delay = DelayPolicy(seg["atraso_base_segundos"],
                                 seg["atraso_maximo_segundos"])
        self._espera_desbloqueio = 0.0
        self._espera_restauracao = 0.0
        self._copiado: str | None = None
        self._ultima_atividade = 0.0

        self.setWindowTitle("BitCofre LABS — Seu Bit LABS")
        icone_app = _pasta_assets() / "bitcofre-labs.png"
        if icone_app.exists():
            self.setWindowIcon(QIcon(str(icone_app)))
        # Mínimo pequeno, painéis com rolagem: nunca estourar o monitor.
        self.setMinimumSize(520, 420)

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.addWidget(self._cabecalho())
        self.paginas = QStackedWidget()
        self.pagina_criar = self._montar_pagina_criar()
        self.pagina_desbloquear = self._montar_pagina_desbloquear()
        self.pagina_cofre = self._montar_pagina_cofre()
        self.paginas.addWidget(self.pagina_criar)
        self.paginas.addWidget(self.pagina_desbloquear)
        self.paginas.addWidget(self.pagina_cofre)
        layout.addWidget(self.paginas, 1)
        self.rodape = QLabel("")
        self.rodape.setObjectName("Subtitulo")
        self.rodape.setWordWrap(True)
        layout.addWidget(self.rodape)
        self.setCentralWidget(central)

        self.aplicar_estilo()
        self._restaurar_geometria()
        self.decidir_pagina_inicial()

        # Bloqueio por inatividade + contagem do atraso de desbloqueio.
        self._relogio = QTimer(self)
        self._relogio.timeout.connect(self._a_cada_segundo)
        self._relogio.start(1000)
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

    def abrir_canal_seu_bit(self) -> bool:
        """Abre o canal só no clique; nada de rede ao iniciar."""
        return QDesktopServices.openUrl(QUrl(URL_CANAL_SEU_BIT))

    def abrir_sobre(self) -> int:
        """Diálogo Sobre do botão do cabeçalho (mesmo conteúdo da
        aba Sobre em Configurações)."""
        self._dialogo_sobre = DialogoSobre(self)
        return self._dialogo_sobre.exec()

    # -- construção das telas ------------------------------------------
    def _cabecalho(self) -> QWidget:
        cabecalho = QFrame()
        cabecalho.setObjectName("Cartao")
        linha = QHBoxLayout(cabecalho)
        self.icone_cabecalho = IconeWidget(
            self.prefs["aparencia"]["icone"], 64)
        linha.addWidget(self.icone_cabecalho)
        textos = QVBoxLayout()
        titulo = QLabel("BITCOFRE LABS")
        titulo.setObjectName("TituloGrande")
        titulo.setWordWrap(True)
        textos.addWidget(titulo)
        subtitulo = QLabel(
            "Cofre local com backup único cifrado. Seu Bit LABS — "
            f"versão {__version__}")
        subtitulo.setObjectName("Subtitulo")
        subtitulo.setWordWrap(True)
        textos.addWidget(subtitulo)
        self.convite_canal = QPushButton(TEXTO_CONVITE_CANAL)
        self.convite_canal.setObjectName("ConviteCanal")
        self.convite_canal.setToolTip(
            "Abre o canal Seu Bit no navegador padrão, só ao clicar: "
            + URL_CANAL_SEU_BIT)
        self.convite_canal.setCursor(Qt.PointingHandCursor)
        self.convite_canal.clicked.connect(self.abrir_canal_seu_bit)
        textos.addWidget(self.convite_canal, 0, Qt.AlignLeft)
        linha.addLayout(textos, 1)
        # Coluna da direita: retrato e o botão Sobre sempre visível
        # na tela principal (a aba Sobre em Configurações continua).
        coluna = QVBoxLayout()
        seu_bit = _pasta_assets() / "seu-bit.png"
        if seu_bit.exists():
            retrato = QLabel()
            pixmap = QPixmap(str(seu_bit)).scaledToHeight(
                72, Qt.SmoothTransformation)
            retrato.setPixmap(pixmap)
            retrato.setToolTip("Seu Bit, O Patrão")
            coluna.addWidget(retrato, 0, Qt.AlignHCenter)
        self.botao_sobre = QPushButton("Sobre")
        self.botao_sobre.setObjectName("BotaoSobre")
        self.botao_sobre.setToolTip(
            "Versão, créditos e limites honestos do BitCofre LABS")
        self.botao_sobre.setCursor(Qt.PointingHandCursor)
        # Nunca espremido/cortado em janela estreita: largura fixa
        # no tamanho natural do rótulo "Sobre".
        self.botao_sobre.setSizePolicy(
            QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.botao_sobre.setMinimumWidth(
            self.botao_sobre.sizeHint().width())
        self.botao_sobre.clicked.connect(self.abrir_sobre)
        coluna.addWidget(self.botao_sobre)
        linha.addLayout(coluna)
        return cabecalho

    def _montar_pagina_criar(self) -> QWidget:
        conteudo = QWidget()
        layout = QVBoxLayout(conteudo)
        titulo = QLabel("Vamos criar suas novas chaves, Patrão")
        titulo.setObjectName("TituloGrande")
        titulo.setWordWrap(True)
        layout.addWidget(titulo)
        intro = QLabel(
            "Logo ao abrir pela primeira vez, o BitCofre pede suas "
            "novas chaves: crie as três perguntas e as três respostas "
            "definitivas. São elas que abrem o cofre — maiúsculas, "
            "acentos e espaços extras não importam.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.nota_teste = QLabel("")
        self.nota_teste.setWordWrap(True)
        self.nota_teste.setObjectName("Aviso")
        layout.addWidget(self.nota_teste)
        layout.addWidget(_caixa_aviso([
            "⚠ As PERGUNTAS ficam visíveis na tela de desbloqueio. "
            "Quem vir as perguntas pode tentar adivinhar: escolha "
            "respostas fortes e nada óbvias (nada de data de "
            "nascimento, nome do cachorro ou time do coração).",
            "⚠ NÃO existe recuperação: esqueceu uma resposta, o "
            "cofre não abre. Nem o programa, nem ninguém, consegue "
            "recuperar.",
            AVISO_HONESTO,
        ]))
        self.formulario_criar = FormularioPerguntas()
        layout.addWidget(self.formulario_criar)
        self.erro_criar = QLabel("")
        self.erro_criar.setObjectName("Erro")
        self.erro_criar.setWordWrap(True)
        layout.addWidget(self.erro_criar)
        self.botao_criar = QPushButton("Criar meu cofre com estas chaves")
        self.botao_criar.setObjectName("BotaoPrincipal")
        self.botao_criar.setEnabled(False)
        self.botao_criar.clicked.connect(self._criar_clicado)
        layout.addWidget(self.botao_criar)
        # Grade 2x2 (não fileira única): em janela estreita os
        # botões não cortam o conteúdo da página.
        secundarios = QGridLayout()
        self.botao_abrir_teste = QPushButton(
            "Abrir o cofre fictício de teste")
        self.botao_abrir_teste.clicked.connect(self._abrir_cofre_teste)
        secundarios.addWidget(self.botao_abrir_teste, 0, 0)
        outro = QPushButton("Abrir outro arquivo de cofre…")
        outro.clicked.connect(self._abrir_outro_arquivo)
        secundarios.addWidget(outro, 0, 1)
        importar = QPushButton("Restaurar backup cifrado…")
        importar.clicked.connect(self.restaurar_com_dialogo)
        secundarios.addWidget(importar, 1, 0)
        config = QPushButton("Configurações")
        config.clicked.connect(self.abrir_configuracoes)
        secundarios.addWidget(config, 1, 1)
        secundarios.setColumnStretch(0, 1)
        secundarios.setColumnStretch(1, 1)
        for botao in (self.botao_abrir_teste, outro, importar,
                      config):
            botao.setMinimumWidth(0)
            botao.setSizePolicy(QSizePolicy.Ignored,
                                QSizePolicy.Fixed)
        layout.addLayout(secundarios)
        layout.addStretch(1)
        formulario = self.formulario_criar
        for campo in (formulario.perguntas
                      + [c.campo for c in formulario.respostas]
                      + [c.campo for c in formulario.repeticoes]):
            campo.textChanged.connect(self._atualizar_botao_criar)
        formulario.entendi.toggled.connect(self._atualizar_botao_criar)
        return _rolavel(conteudo)

    def _montar_pagina_desbloquear(self) -> QWidget:
        conteudo = QWidget()
        layout = QVBoxLayout(conteudo)
        titulo = QLabel("Cofre fechado — responda às três perguntas")
        titulo.setObjectName("TituloGrande")
        titulo.setWordWrap(True)
        layout.addWidget(titulo)
        self.rotulo_arquivo = QLabel("")
        self.rotulo_arquivo.setObjectName("Subtitulo")
        self.rotulo_arquivo.setWordWrap(True)
        layout.addWidget(self.rotulo_arquivo)
        self.perguntas_desbloqueio: list[QLabel] = []
        self.respostas_desbloqueio: list[CampoSegredo] = []
        for i in (1, 2, 3):
            cartao = QFrame()
            cartao.setObjectName("Cartao")
            dentro = QVBoxLayout(cartao)
            pergunta = QLabel(f"{i}. …")
            pergunta.setObjectName("Titulo")
            pergunta.setWordWrap(True)
            dentro.addWidget(pergunta)
            resposta = CampoSegredo()
            resposta.campo.returnPressed.connect(
                self._desbloquear_clicado)
            dentro.addWidget(resposta)
            layout.addWidget(cartao)
            self.perguntas_desbloqueio.append(pergunta)
            self.respostas_desbloqueio.append(resposta)
        self.erro_desbloqueio = QLabel("")
        self.erro_desbloqueio.setObjectName("Erro")
        self.erro_desbloqueio.setWordWrap(True)
        layout.addWidget(self.erro_desbloqueio)
        self.botao_desbloquear = QPushButton("Abrir o cofre")
        self.botao_desbloquear.setObjectName("BotaoPrincipal")
        self.botao_desbloquear.clicked.connect(self._desbloquear_clicado)
        layout.addWidget(self.botao_desbloquear)
        secundarios = QHBoxLayout()
        self.botao_criar_definitivo = QPushButton(
            "Criar meu cofre definitivo com novas chaves")
        self.botao_criar_definitivo.clicked.connect(
            self._ir_para_criar_definitivo)
        secundarios.addWidget(self.botao_criar_definitivo)
        outro = QPushButton("Usar outro arquivo de cofre…")
        outro.clicked.connect(self._abrir_outro_arquivo)
        secundarios.addWidget(outro)
        gerador = QPushButton("Gerador de senhas")
        gerador.clicked.connect(self.abrir_gerador)
        secundarios.addWidget(gerador)
        config = QPushButton("Configurações")
        config.clicked.connect(self.abrir_configuracoes)
        secundarios.addWidget(config)
        secundarios.addStretch(1)
        layout.addLayout(secundarios)
        layout.addStretch(1)
        return _rolavel(conteudo)

    def _montar_pagina_cofre(self) -> QWidget:
        pagina = QWidget()
        layout = QVBoxLayout(pagina)
        # Barra em grade: em janela estreita os botões quebram em
        # linhas em vez de ficarem cortados dos dois lados.
        barra = QHBoxLayout()
        self.titulo_cofre = QLabel("Cofre aberto")
        self.titulo_cofre.setObjectName("Titulo")
        barra.addWidget(self.titulo_cofre)
        barra.addStretch(1)
        layout.addLayout(barra)
        grade = QGridLayout()
        acoes = (
            ("Nova entrada", self.nova_entrada),
            ("Gerador de senhas", self.abrir_gerador),
            ("Bloquear agora", lambda: self.bloquear("manual")),
            ("Trocar perguntas", self.abrir_trocar_perguntas),
            ("Exportar backup", self.exportar_com_dialogo),
            ("Restaurar backup", self.restaurar_com_dialogo),
            ("Configurações", self.abrir_configuracoes),
        )
        for i, (rotulo, acao) in enumerate(acoes):
            botao = QPushButton(rotulo)
            if rotulo == "Bloquear agora":
                botao.setObjectName("BotaoPrincipal")
            botao.clicked.connect(acao)
            grade.addWidget(botao, i // 3, i % 3)
        layout.addLayout(grade)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText(
            "Buscar por título, usuário ou URL (acentos não importam)…")
        self.busca.textChanged.connect(self._atualizar_lista)
        layout.addWidget(self.busca)
        divisor = QSplitter(Qt.Horizontal)
        self.lista = QListWidget()
        self.lista.setMinimumWidth(180)
        self.lista.currentItemChanged.connect(self._mostrar_detalhe)
        self.lista.itemDoubleClicked.connect(
            lambda _item: self.editar_entrada_selecionada())
        divisor.addWidget(self.lista)
        divisor.addWidget(_rolavel(self._montar_detalhe()))
        divisor.setStretchFactor(0, 2)
        divisor.setStretchFactor(1, 3)
        layout.addWidget(divisor, 1)
        return pagina

    def _montar_detalhe(self) -> QWidget:
        detalhe = QWidget()
        layout = QVBoxLayout(detalhe)
        self.det_titulo = QLabel("Selecione uma entrada")
        self.det_titulo.setObjectName("Titulo")
        self.det_titulo.setWordWrap(True)
        layout.addWidget(self.det_titulo)
        self.det_usuario = QLabel("")
        self.det_usuario.setWordWrap(True)
        layout.addWidget(self.det_usuario)
        linha_senha = QHBoxLayout()
        self.det_senha = QLabel("")
        self.det_senha.setWordWrap(True)
        linha_senha.addWidget(self.det_senha, 1)
        self.botao_mostrar_senha = QPushButton("Mostrar")
        self.botao_mostrar_senha.clicked.connect(self._alternar_senha)
        linha_senha.addWidget(self.botao_mostrar_senha)
        self.botao_copiar_senha = QPushButton("Copiar senha")
        self.botao_copiar_senha.clicked.connect(
            lambda: self.copiar_texto(self._senha_selecionada(), "Senha"))
        linha_senha.addWidget(self.botao_copiar_senha)
        layout.addLayout(linha_senha)
        linha_pin = QHBoxLayout()
        self.det_pin = QLabel("")
        self.det_pin.setWordWrap(True)
        linha_pin.addWidget(self.det_pin, 1)
        self.botao_mostrar_pin = QPushButton("Mostrar PIN")
        self.botao_mostrar_pin.clicked.connect(self._alternar_pin)
        linha_pin.addWidget(self.botao_mostrar_pin)
        self.botao_copiar_pin = QPushButton("Copiar PIN")
        self.botao_copiar_pin.clicked.connect(
            lambda: self.copiar_texto(self._pin_selecionado(), "PIN"))
        linha_pin.addWidget(self.botao_copiar_pin)
        layout.addLayout(linha_pin)
        self.det_url = QLabel("")
        self.det_url.setWordWrap(True)
        layout.addWidget(self.det_url)
        self.det_notas = QLabel("")
        self.det_notas.setWordWrap(True)
        layout.addWidget(self.det_notas)
        self.det_datas = QLabel("")
        self.det_datas.setObjectName("Subtitulo")
        self.det_datas.setWordWrap(True)
        layout.addWidget(self.det_datas)
        botoes = QHBoxLayout()
        copiar_usuario = QPushButton("Copiar usuário")
        copiar_usuario.clicked.connect(
            lambda: self.copiar_texto(
                self._entrada_selecionada().get("usuario", "")
                if self._entrada_selecionada() else "", "Usuário"))
        botoes.addWidget(copiar_usuario)
        editar = QPushButton("Editar")
        editar.clicked.connect(self.editar_entrada_selecionada)
        botoes.addWidget(editar)
        excluir = QPushButton("Excluir")
        excluir.setObjectName("BotaoPerigo")
        excluir.clicked.connect(self.excluir_entrada_selecionada)
        botoes.addWidget(excluir)
        botoes.addStretch(1)
        layout.addLayout(botoes)
        layout.addStretch(1)
        self._senha_visivel = False
        self._pin_visivel = False
        self._timer_senha = QTimer(self)
        self._timer_senha.setSingleShot(True)
        self._timer_senha.timeout.connect(self._esconder_senha)
        return detalhe


    # -- estado e navegação ---------------------------------------------
    @property
    def pagina_atual(self) -> str:
        atual = self.paginas.currentWidget()
        if atual is self.pagina_criar:
            return "criar"
        if atual is self.pagina_desbloquear:
            return "desbloquear"
        return "cofre"

    def _eh_cofre_teste(self, caminho: Path | None = None) -> bool:
        caminho = Path(caminho or self.vault_path)
        return caminho.name == NOME_COFRE_TESTE

    def _localizar_cofre_teste(self) -> Path | None:
        candidatos = [
            self.data_dir / NOME_COFRE_TESTE,
            plataforma.pasta_recursos() / NOME_COFRE_TESTE,
            Path.home() / "BitCofre LABS" / "bitcofre-labs"
            / NOME_COFRE_TESTE,
            Path.cwd() / NOME_COFRE_TESTE,
        ]
        for candidato in candidatos:
            if candidato.exists() and candidato.resolve() != \
                    self.caminho_definitivo.resolve():
                return candidato
        return None

    def decidir_pagina_inicial(self) -> None:
        """Primeira abertura sem cofre definitivo: pede as novas chaves."""
        if self.vault is not None:
            self._mostrar_cofre()
            return
        definitivo_existe = self.caminho_definitivo.exists()
        if self.cofre_explicito and self.vault_path.exists():
            self._mostrar_desbloqueio()
        elif definitivo_existe:
            if not self.vault_path.exists():
                self.vault_path = self.caminho_definitivo
            self._mostrar_desbloqueio()
        elif self.vault_path.exists() and not self._eh_cofre_teste():
            # Cofre escolhido antes (caminho nas preferências).
            self._mostrar_desbloqueio()
        else:
            # Sem cofre definitivo: a primeira tela pede as novas
            # chaves, mesmo que exista o fictício de teste.
            self.vault_path = self.caminho_definitivo
            self._mostrar_criar()

    def _mostrar_criar(self) -> None:
        teste = self._localizar_cofre_teste()
        self.botao_abrir_teste.setVisible(teste is not None)
        if teste is not None:
            self.nota_teste.setText(
                "Você já tem o cofre fictício de teste guardado — ele "
                "continua onde está, sem apagar nada. Aqui criamos o "
                "seu cofre definitivo, com as novas chaves. Se "
                "preferir, abra o de teste pelo botão no fim da tela.")
        else:
            self.nota_teste.setText("")
        self.paginas.setCurrentWidget(self.pagina_criar)
        self._atualizar_rodape("criando as novas chaves")

    def _mostrar_desbloqueio(self) -> None:
        eh_teste = self._eh_cofre_teste()
        self.rotulo_arquivo.setText(
            f"Arquivo: {self.vault_path}"
            + ("  (cofre fictício de teste)" if eh_teste else ""))
        self.botao_criar_definitivo.setVisible(
            eh_teste and not self.caminho_definitivo.exists())
        try:
            cabecalho = read_header(self.vault_path)
            perguntas = cabecalho["perguntas"]
            self.erro_desbloqueio.setText("")
        except VaultOpenError:
            perguntas = ["…", "…", "…"]
            self.erro_desbloqueio.setText(GENERIC_OPEN_ERROR)
        for rotulo, pergunta in zip(self.perguntas_desbloqueio, perguntas):
            rotulo.setText(pergunta)
        for campo in self.respostas_desbloqueio:
            campo.limpar()
        self.paginas.setCurrentWidget(self.pagina_desbloquear)
        self._atualizar_rodape("cofre fechado")
        if self.respostas_desbloqueio:
            self.respostas_desbloqueio[0].campo.setFocus()

    def _mostrar_cofre(self) -> None:
        self.paginas.setCurrentWidget(self.pagina_cofre)
        self._atualizar_lista()
        self._atualizar_rodape("cofre aberto")

    def _atualizar_rodape(self, estado: str) -> None:
        entradas = (f" · {len(self.vault.data.entries)} entrada(s)"
                    if self.vault is not None else "")
        self.rodape.setText(
            f"BitCofre LABS {__version__} · {estado}{entradas} · "
            "local, backup único cifrado · " + AVISO_HONESTO)

    def _ir_para_criar_definitivo(self) -> None:
        self.vault_path = self.caminho_definitivo
        self._mostrar_criar()

    def _abrir_cofre_teste(self) -> None:
        teste = self._localizar_cofre_teste()
        if teste is not None:
            self.vault_path = teste
            self._mostrar_desbloqueio()

    def _abrir_outro_arquivo(self) -> None:
        caminho, _ = QFileDialog.getOpenFileName(
            self, "Abrir arquivo de cofre do BitCofre",
            str(self.data_dir),
            "Cofre BitCofre (*.bitcofre.json);;Todos os arquivos (*)")
        if not caminho:
            return
        escolhido = Path(caminho)
        try:
            read_header(escolhido)
        except VaultOpenError:
            QMessageBox.warning(
                self, "BitCofre LABS",
                "Esse arquivo não parece um cofre do BitCofre. "
                "Nada foi alterado.")
            return
        self.vault_path = escolhido
        if not self._eh_cofre_teste(escolhido):
            self.prefs["cofre_local"]["caminho"] = str(escolhido)
            self.salvar_prefs()
        self._mostrar_desbloqueio()

    # -- criar / desbloquear / bloquear ---------------------------------
    def _atualizar_botao_criar(self, _valor=None) -> None:
        self.botao_criar.setEnabled(self.formulario_criar.valido())

    def _criar_clicado(self) -> None:
        perguntas, respostas = self.formulario_criar.valores()
        ok, mensagem = self.criar_cofre(perguntas, respostas)
        if not ok:
            self.erro_criar.setText(mensagem)

    def criar_cofre(self, perguntas: list[str],
                    respostas: list[str]) -> tuple[bool, str]:
        """Cria o cofre definitivo com as novas chaves (nunca sobrescreve)."""
        if self.vault_path.exists():
            return False, ("Já existe um cofre neste lugar; ele não "
                           "foi tocado. Abra o existente ou escolha "
                           "outro arquivo.")
        ok, motivo = crypto.crypto_available()
        if not ok:
            return False, motivo
        self._ocupado("Criando o cofre e derivando a chave (Argon2id)…")
        try:
            self.vault = create_vault(
                self.vault_path, perguntas, respostas,
                kdf_params=self.kdf_params)
        except (VaultError, crypto.CryptoUnavailable, OSError) as exc:
            return False, f"Não deu para criar o cofre: {exc}"
        finally:
            self._livre()
        self.formulario_criar.limpar_segredos()
        self.erro_criar.setText("")
        if not self._eh_cofre_teste():
            self.prefs["cofre_local"]["caminho"] = (
                "" if self.vault_path == self.caminho_definitivo
                else str(self.vault_path))
            self.salvar_prefs()
        self.session.unlock()
        self.delay.register_success()
        self._mostrar_cofre()
        return True, "Cofre criado e já aberto. Guarde as três respostas na memória."

    def _desbloquear_clicado(self) -> None:
        respostas = [c.texto() for c in self.respostas_desbloqueio]
        ok, mensagem = self.desbloquear(respostas)
        if not ok:
            self.erro_desbloqueio.setText(mensagem)

    def desbloquear(self, respostas: list[str]) -> tuple[bool, str]:
        """Tenta abrir; erro é genérico e o atraso progressivo é visível."""
        if self._espera_desbloqueio > 0:
            return False, (f"Aguarde {self._espera_desbloqueio:.0f} s "
                           "antes da próxima tentativa…")
        if any(not crypto.normalize_answer(r) for r in respostas):
            return False, "Responda às três perguntas para abrir o cofre."
        ok, motivo = crypto.crypto_available()
        if not ok:
            return False, motivo
        self._ocupado("Derivando a chave (Argon2id) e abrindo o cofre…")
        try:
            self.vault = open_vault(self.vault_path, respostas)
        except VaultOpenError:
            self.delay.failures += 1
            espera = self.delay.delay_for(self.delay.failures)
            self._espera_desbloqueio = espera
            self._atualizar_botao_desbloqueio()
            mensagem = GENERIC_OPEN_ERROR
            if espera > 0:
                mensagem += (f" Aguarde {espera:.0f} s antes da "
                             "próxima tentativa (atraso progressivo).")
            return False, mensagem
        except (crypto.CryptoUnavailable, OSError) as exc:
            return False, f"Não deu para abrir o cofre: {exc}"
        finally:
            self._livre()
        for campo in self.respostas_desbloqueio:
            campo.limpar()
        self.erro_desbloqueio.setText("")
        self.delay.register_success()
        self._espera_desbloqueio = 0.0
        self.session.unlock()
        self._mostrar_cofre()
        return True, "Cofre aberto. Bem-vindo, Patrão."

    def _atualizar_botao_desbloqueio(self) -> None:
        esperando = self._espera_desbloqueio > 0
        self.botao_desbloquear.setEnabled(not esperando)
        self.botao_desbloquear.setText(
            f"Aguarde {self._espera_desbloqueio:.0f} s…"
            if esperando else "Abrir o cofre")

    def bloquear(self, motivo: str = "manual") -> None:
        """Bloqueia: apaga chave, segredos da tela e área de transferência."""
        if self.vault is not None:
            self.vault.lock()
            self.vault = None
        self.session.lock()
        self._esconder_senha()
        self._limpar_area_transferencia_se_nossa()
        self.busca.clear()
        self.lista.clear()
        self._limpar_detalhe()
        self.formulario_criar.limpar_segredos()
        if self.vault_path.exists():
            self._mostrar_desbloqueio()
        else:
            self._mostrar_criar()
        if motivo == "inatividade":
            self.erro_desbloqueio.setText(
                "Sessão bloqueada por inatividade. Abra o cofre de novo.")
        elif motivo == "manual":
            self.erro_desbloqueio.setText("Cofre bloqueado.")

    def _ocupado(self, mensagem: str) -> None:
        self.rodape.setText(mensagem)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QApplication.processEvents()

    def _livre(self) -> None:
        QApplication.restoreOverrideCursor()

    # -- entradas ---------------------------------------------------------
    def _salvar_cofre(self) -> tuple[bool, str]:
        assert self.vault is not None
        try:
            self.vault.save(
                backup=self.prefs["cofre_local"]["backup_antes_de_salvar"])
        except (OSError, crypto.CryptoUnavailable) as exc:
            return False, f"Não deu para salvar o cofre: {exc}"
        self.session.touch()
        return True, ""

    def salvar_entrada(self, dados: dict,
                       entry_id: str | None = None) -> tuple[bool, str]:
        if self.vault is None:
            return False, "O cofre está fechado."
        try:
            if entry_id:
                self.vault.data.update(entry_id, **dados)
            else:
                self.vault.data.add(
                    dados.get("titulo", ""), dados.get("usuario", ""),
                    dados.get("senha", ""), dados.get("url", ""),
                    dados.get("notas", ""), pin=dados.get("pin", ""))
        except VaultError as exc:
            return False, str(exc)
        ok, mensagem = self._salvar_cofre()
        if ok:
            self._atualizar_lista()
            self._atualizar_rodape("cofre aberto")
        return ok, mensagem

    def excluir_entrada(self, entry_id: str) -> tuple[bool, str]:
        if self.vault is None:
            return False, "O cofre está fechado."
        try:
            self.vault.data.delete(entry_id)
        except VaultError as exc:
            return False, str(exc)
        ok, mensagem = self._salvar_cofre()
        if ok:
            self._atualizar_lista()
            self._atualizar_rodape("cofre aberto")
        return ok, mensagem

    def _atualizar_lista(self, _texto: str = "") -> None:
        selecionado = None
        atual = self.lista.currentItem()
        if atual is not None:
            selecionado = atual.data(Qt.UserRole)
        self.lista.clear()
        if self.vault is None:
            return
        termo = self.busca.text() if hasattr(self, "busca") else ""
        for entrada in self.vault.data.search(termo):
            rotulo = entrada["titulo"]
            if entrada.get("usuario"):
                rotulo += f" — {entrada['usuario']}"
            item = QListWidgetItem(rotulo)
            item.setData(Qt.UserRole, entrada["id"])
            self.lista.addItem(item)
            if entrada["id"] == selecionado:
                self.lista.setCurrentItem(item)
        if self.lista.currentItem() is None and self.lista.count():
            self.lista.setCurrentRow(0)
        self.titulo_cofre.setText(
            f"Cofre aberto — {len(self.vault.data.entries)} entrada(s)")
        if self.lista.count() == 0:
            self._limpar_detalhe(
                "Nenhuma entrada encontrada. Use “Nova entrada”.")

    def _entrada_selecionada(self) -> dict | None:
        if self.vault is None:
            return None
        item = self.lista.currentItem()
        if item is None:
            return None
        return self.vault.data.get(item.data(Qt.UserRole))

    def _senha_selecionada(self) -> str:
        entrada = self._entrada_selecionada()
        return entrada.get("senha", "") if entrada else ""

    def _pin_selecionado(self) -> str:
        entrada = self._entrada_selecionada()
        return entrada.get("pin", "") if entrada else ""

    def _limpar_detalhe(self, mensagem: str = "Selecione uma entrada") -> None:
        self._esconder_senha()
        self.det_titulo.setText(mensagem)
        self.det_usuario.setText("")
        self.det_senha.setText("")
        if hasattr(self, "det_pin"):
            self.det_pin.setText("")
        self.det_url.setText("")
        self.det_notas.setText("")
        self.det_datas.setText("")

    def _mostrar_detalhe(self, _atual=None, _anterior=None) -> None:
        entrada = self._entrada_selecionada()
        if entrada is None:
            self._limpar_detalhe()
            return
        self._esconder_senha()
        self.det_titulo.setText(entrada["titulo"])
        self.det_usuario.setText(
            f"Usuário: {entrada['usuario']}" if entrada["usuario"]
            else "Usuário: (vazio)")
        self.det_senha.setText(
            "Senha: " + ("•" * min(12, len(entrada["senha"]))
                         if entrada["senha"] else "(vazia)"))
        pin = entrada.get("pin", "")
        self.det_pin.setText(
            "PIN: " + ("•" * min(12, len(pin)) if pin else "(vazio)"))
        self.det_url.setText(
            f"URL: {entrada['url']}" if entrada["url"] else "URL: (vazia)")
        self.det_notas.setText(
            f"Notas: {entrada['notas']}" if entrada["notas"]
            else "Notas: (vazias)")
        self.det_datas.setText(
            f"Criada em {entrada.get('criado_em', '')} · "
            f"atualizada em {entrada.get('atualizado_em', '')}")

    def _alternar_senha(self) -> None:
        if self._senha_visivel:
            self._esconder_senha()
            return
        entrada = self._entrada_selecionada()
        if entrada is None or not entrada["senha"]:
            return
        self._esconder_senha()
        self._senha_visivel = True
        self.det_senha.setText(f"Senha: {entrada['senha']}")
        self.botao_mostrar_senha.setText("Ocultar")
        segundos = int(self.prefs["seguranca_sessao"]
                       ["mostrar_valor_segundos"])
        self._timer_senha.start(segundos * 1000)
        self.rodape.setText(
            f"Senha visível por {segundos} s — cuidado com quem "
            "estiver por perto.")

    def _alternar_pin(self) -> None:
        if self._pin_visivel:
            self._esconder_senha()
            return
        entrada = self._entrada_selecionada()
        if entrada is None or not entrada.get("pin"):
            return
        self._esconder_senha()
        self._pin_visivel = True
        self.det_pin.setText(f"PIN: {entrada['pin']}")
        self.botao_mostrar_pin.setText("Ocultar PIN")
        segundos = int(self.prefs["seguranca_sessao"]
                       ["mostrar_valor_segundos"])
        self._timer_senha.start(segundos * 1000)
        self.rodape.setText(
            f"PIN visível por {segundos} s — cuidado com quem "
            "estiver por perto.")

    def _esconder_senha(self) -> None:
        self._timer_senha.stop()
        self._senha_visivel = False
        self._pin_visivel = False
        if hasattr(self, "botao_mostrar_senha"):
            self.botao_mostrar_senha.setText("Mostrar")
        if hasattr(self, "botao_mostrar_pin"):
            self.botao_mostrar_pin.setText("Mostrar PIN")
        entrada = self._entrada_selecionada() \
            if hasattr(self, "lista") else None
        if entrada is not None and hasattr(self, "det_senha"):
            self.det_senha.setText(
                "Senha: " + ("•" * min(12, len(entrada["senha"]))
                             if entrada["senha"] else "(vazia)"))
            pin = entrada.get("pin", "")
            self.det_pin.setText(
                "PIN: " + ("•" * min(12, len(pin)) if pin else "(vazio)"))

    def nova_entrada(self) -> None:
        if self.vault is not None:
            DialogoEntrada(self).exec()

    def editar_entrada_selecionada(self) -> None:
        entrada = self._entrada_selecionada()
        if entrada is not None:
            DialogoEntrada(self, entrada=entrada).exec()
            self._mostrar_detalhe()

    def excluir_entrada_selecionada(self) -> None:
        entrada = self._entrada_selecionada()
        if entrada is None:
            return
        if self.prefs["terminal"]["confirmar_acoes"]:
            resposta = QMessageBox.question(
                self, "Excluir entrada",
                f"Excluir mesmo a entrada “{entrada['titulo']}”?\n"
                "Isso apaga a entrada do cofre (a cópia .bak anterior, "
                "se ligada, ainda a contém).")
            if resposta != QMessageBox.Yes:
                return
        ok, mensagem = self.excluir_entrada(entrada["id"])
        if not ok:
            QMessageBox.warning(self, "BitCofre LABS", mensagem)

    # -- área de transferência --------------------------------------------
    def copiar_texto(self, texto: str, rotulo: str = "Texto") -> bool:
        if not texto:
            self.rodape.setText(f"{rotulo}: nada para copiar.")
            return False
        QApplication.clipboard().setText(texto)
        self._copiado = texto
        segundos = int(self.prefs["seguranca_sessao"]
                       ["limpar_area_transferencia_segundos"])
        if segundos > 0:
            QTimer.singleShot(
                segundos * 1000, self._limpar_area_transferencia_se_nossa)
            self.rodape.setText(
                f"{rotulo} copiado. A área de transferência será "
                f"limpa em {segundos} s.")
        else:
            self.rodape.setText(f"{rotulo} copiado.")
        self.session.touch()
        return True

    def _limpar_area_transferencia_se_nossa(self) -> None:
        if self._copiado is not None and \
                QApplication.clipboard().text() == self._copiado:
            QApplication.clipboard().clear()
        self._copiado = None


    # -- trocar perguntas, backup único ------------------------------
    def abrir_trocar_perguntas(self) -> None:
        if self.vault is not None:
            DialogoTrocarPerguntas(self).exec()

    def trocar_perguntas(self, perguntas: list[str],
                         respostas: list[str]) -> tuple[bool, str]:
        if self.vault is None:
            return False, "Abra o cofre antes de trocar as perguntas."
        self._ocupado("Derivando a nova chave (Argon2id) e recifrando…")
        try:
            self.vault.change_questions(
                perguntas, respostas,
                backup=self.prefs["cofre_local"]["backup_antes_de_salvar"],
                kdf_params=self.kdf_params)
        except (VaultError, crypto.CryptoUnavailable, OSError) as exc:
            return False, f"Não deu para trocar as chaves: {exc}"
        finally:
            self._livre()
        self.session.touch()
        self.rodape.setText(
            "Chaves trocadas. Da próxima vez, o cofre abre com as "
            "respostas novas.")
        return True, "Chaves trocadas."

    def exportar(self, destino: Path) -> tuple[bool, str]:
        """Exporta o backup único; exige cofre aberto p/ conferir."""
        if self.vault is None:
            return False, ("Abra o cofre antes de exportar o backup, "
                           "para o programa conferir a integridade.")
        ok, mensagem = self._salvar_cofre()
        if not ok:
            return False, mensagem
        try:
            gravado = self.vault.export_backup(Path(destino))
        except (VaultError, OSError) as exc:
            return False, f"Não deu para exportar: {exc}"
        self.session.touch()
        return True, (f"Backup único cifrado exportado para {gravado}. "
                      "Só este backup mais recente vale no destino; "
                      "ele restaura com as mesmas três respostas.")

    def restaurar_backup(self, origem: Path,
                         respostas: list[str]) -> tuple[bool, str]:
        if self._espera_restauracao > 0:
            return False, (f"Aguarde {self._espera_restauracao:.0f} s "
                           "antes da próxima tentativa "
                           "(atraso progressivo).")
        destino = self.caminho_definitivo
        self._ocupado("Conferindo as três respostas contra o backup…")
        try:
            restore_backup(Path(origem), destino, respostas)
        except VaultOpenError as exc:
            self.delay.failures += 1
            espera = self.delay.delay_for(self.delay.failures)
            self._espera_restauracao = espera
            mensagem = str(exc)
            if espera > 0:
                mensagem += (f" Aguarde {espera:.0f} s antes da "
                             "próxima tentativa (atraso progressivo).")
            return False, mensagem
        except (VaultError, crypto.CryptoUnavailable, OSError) as exc:
            return False, f"Não deu para restaurar: {exc}"
        finally:
            self._livre()
        if self.vault is not None:
            self.vault.lock()
            self.vault = None
        self.session.lock()
        self.delay.register_success()
        self._espera_restauracao = 0.0
        self.vault_path = destino
        self.prefs["cofre_local"]["caminho"] = ""
        self.salvar_prefs()
        self._limpar_area_transferencia_se_nossa()
        self._mostrar_desbloqueio()
        return True, ("Backup restaurado. Abra o cofre com as três "
                      "respostas dele.")

    def exportar_com_dialogo(self) -> None:
        if self.vault is None:
            QMessageBox.information(
                self, "BitCofre LABS",
                "Abra o cofre antes de exportar o backup, para o "
                "programa conferir a integridade.")
            return
        destino, _ = QFileDialog.getSaveFileName(
            self, "Exportar o backup único cifrado",
            str(Path.home() / BACKUP_FILENAME),
            "Backup BitCofre (*.bitcofre.json)")
        if not destino:
            return
        if Path(destino).exists():
            resposta = QMessageBox.question(
                self, "Substituir o backup anterior?",
                "Já existe um backup neste lugar. O novo substitui "
                "o anterior e só o mais recente vale — sem cópia "
                ".bak do backup antigo. Continuar?")
            if resposta != QMessageBox.Yes:
                return
        ok, mensagem = self.exportar(Path(destino))
        (QMessageBox.information if ok else QMessageBox.warning)(
            self, "BitCofre LABS", mensagem)

    def restaurar_com_dialogo(self) -> None:
        origem, _ = QFileDialog.getOpenFileName(
            self, "Restaurar backup cifrado do BitCofre",
            str(Path.home() / BACKUP_FILENAME),
            "Backup BitCofre (*.bitcofre.json);;Todos os arquivos (*)")
        if not origem:
            return
        try:
            cabecalho = read_backup_header(Path(origem))
        except VaultOpenError:
            QMessageBox.warning(
                self, "BitCofre LABS",
                "Esse arquivo não parece um backup do BitCofre. "
                "Nada foi alterado.")
            return
        if self.caminho_definitivo.exists():
            resposta = QMessageBox.question(
                self, "Restaurar por cima do cofre atual?",
                "Se as três respostas baterem com o backup, ele "
                "substitui o cofre atual deste computador. Se não "
                "baterem, nada muda. Continuar?")
            if resposta != QMessageBox.Yes:
                return
        DialogoRestaurarBackup(
            self, Path(origem), cabecalho["perguntas"]).exec()

    # -- diálogos, preferências, estilo ------------------------------------
    def abrir_gerador(self) -> None:
        DialogoGerador(self).exec()

    def abrir_configuracoes(self) -> None:
        DialogoConfiguracoes(self).exec()

    def salvar_prefs(self) -> None:
        try:
            self.prefs = prefs_mod.save_prefs(self.prefs_path, self.prefs)
        except OSError:
            pass  # preferência não salva não pode derrubar o cofre

    def aplicar_prefs(self, novas: dict) -> None:
        # Preserva geometria/caminho atuais se o rascunho não os traz.
        novas = copy.deepcopy(novas)
        novas.setdefault("janela", copy.deepcopy(self.prefs["janela"]))
        self.prefs = prefs_mod.validate(novas)
        self.salvar_prefs()
        seg = self.prefs["seguranca_sessao"]
        self.session.timeout_seconds = seg["timeout_minutos"] * 60
        self.delay.base = seg["atraso_base_segundos"]
        self.delay.max = max(seg["atraso_base_segundos"],
                             seg["atraso_maximo_segundos"])
        self.icone_cabecalho.definir_icone(self.prefs["aparencia"]["icone"])
        self.aplicar_estilo()

    def aplicar_estilo(self) -> None:
        estilo = folha_de_estilo(self.prefs)
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(estilo)
        self.setStyleSheet(estilo)

    # -- geometria, inatividade, fechamento --------------------------------
    def _restaurar_geometria(self) -> None:
        tela = QApplication.primaryScreen()
        if tela is None:
            self.resize(880, 640)
            return
        area = tela.availableGeometry()
        jan = self.prefs["janela"]
        salva = None
        if jan["largura"] > 0 and jan["altura"] > 0:
            salva = (jan["x"], jan["y"], jan["largura"], jan["altura"])
        x, y, largura, altura = geometria_restaurada(
            salva, (area.x(), area.y(), area.width(), area.height()))
        self.setGeometry(x, y, largura, altura)
        if jan["maximizada"]:
            self.setWindowState(Qt.WindowMaximized)

    def _salvar_geometria(self) -> None:
        geometria = self.normalGeometry()
        self.prefs["janela"] = {
            "largura": geometria.width(),
            "altura": geometria.height(),
            "x": geometria.x(),
            "y": geometria.y(),
            "maximizada": self.isMaximized(),
        }
        self.salvar_prefs()

    def eventFilter(self, _objeto, evento) -> bool:  # noqa: N802 (Qt)
        if evento.type() in (QEvent.MouseButtonPress, QEvent.KeyPress,
                             QEvent.Wheel):
            self.session.touch()
        return super().eventFilter(_objeto, evento)

    def _a_cada_segundo(self) -> None:
        if self._espera_desbloqueio > 0:
            self._espera_desbloqueio = max(
                0.0, self._espera_desbloqueio - 1)
            self._atualizar_botao_desbloqueio()
            if self._espera_desbloqueio == 0:
                self.erro_desbloqueio.setText(
                    GENERIC_OPEN_ERROR + " Pode tentar de novo.")
        if self._espera_restauracao > 0:
            self._espera_restauracao = max(
                0.0, self._espera_restauracao - 1)
        if self.vault is not None and self.session.expired():
            self.bloquear("inatividade")

    def closeEvent(self, evento) -> None:  # noqa: N802 (Qt)
        self._salvar_geometria()
        if self.vault is not None:
            self.vault.lock()
            self.vault = None
        self.session.lock()
        self._limpar_area_transferencia_se_nossa()
        super().closeEvent(evento)


def executar(data_dir: Path | None = None,
             vault_path: Path | None = None,
             prefs_path: Path | None = None) -> int:
    """Abre a janela gráfica. As dependências já foram verificadas."""
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("BitCofre LABS")
    app.setOrganizationName("Seu Bit LABS")
    fonte = QFont()
    fonte.setPointSize(11)
    app.setFont(fonte)
    janela = JanelaPrincipal(
        data_dir=data_dir or default_data_dir(),
        vault_path=vault_path, prefs_path=prefs_path)
    janela.show()
    return app.exec()
