"""Verificação de dependências na abertura gráfica do BitCofre LABS.

Este módulo usa só a biblioteca padrão e NÃO importa o Qt nem as
bibliotecas de criptografia: ele roda antes da janela, justamente
para o caso de alguma dependência ainda não estar instalada.

Comportamento (o mesmo estilo da casa, como no DB Studio):
- Se estiver tudo instalado, não mostra nada e o programa abre
  direto (sem internet, sem espera).
- Se faltar alguma dependência, explica em português o que falta,
  mostra o comando exato de instalação e só instala depois da
  confirmação do Patrão. Nada é instalado sem ele ver e confirmar.
- Nunca usa ``pip`` com ``sudo`` e nunca força ``pip`` num Python
  gerenciado pelo sistema (PEP 668, caso do Debian): nesse caso o
  caminho é o pacote ``apt`` do Debian. Num ambiente virtual (venv)
  usa o ``pip`` do próprio ambiente com o ``requirements.txt`` do
  projeto (versões de criptografia fixadas).
- Se o Patrão recusar ou a instalação falhar, encerra com mensagem
  amigável explicando como instalar manualmente, sem traceback.
  A interface de terminal (``--cli``) continua disponível.

As dependências conferidas são as declaradas no ``requirements.txt``
da raiz do projeto: PySide6-Essentials (janelas), argon2-cffi
(Argon2id) e cryptography (AES-256-GCM). Para a criptografia,
confere presença e importação de verdade — a versão exata fixada
vale para a instalação via venv; pelo ``apt`` do Debian, a versão
do sistema também serve, porque quem manda é a biblioteca
consagrada, não o número dela.

Para pular a verificação (desenvolvimento/testes), defina a variável
de ambiente ``BITCOFRE_SEM_VERIFICAR=1``.
"""
from __future__ import annotations

import importlib
import importlib.metadata
import importlib.util
import os
import re
import shutil
import site
import subprocess
import sys
import sysconfig
from dataclasses import dataclass, field
from pathlib import Path

from . import plataforma

PYTHON_MINIMO = (3, 11)


@dataclass
class Requisito:
    """Uma dependência direta declarada no requirements.txt."""

    nome: str                 # nome no pip, ex.: PySide6-Essentials
    especificacao: str = ""   # ex.: >=6.5 (vazia = presença basta)
    modulo: str = ""          # módulo importável, ex.: PySide6
    modulo_teste: str = ""    # submódulo que precisa abrir de verdade
    pacote_debian: str = ""   # ex.: python3-pyside6.qtwidgets
    descricao: str = ""

    @property
    def rotulo(self) -> str:
        texto = self.nome + self.especificacao
        if self.descricao:
            texto += f" — {self.descricao}"
        return texto


REQUISITOS = [
    Requisito(
        "PySide6-Essentials", ">=6.5", modulo="PySide6",
        modulo_teste="PySide6.QtWidgets",
        pacote_debian="python3-pyside6.qtwidgets",
        descricao="a biblioteca das janelas (Qt)"),
    Requisito(
        "argon2-cffi", "", modulo="argon2",
        modulo_teste="argon2.low_level",
        pacote_debian="python3-argon2",
        descricao="Argon2id, que deriva a chave das três respostas"),
    Requisito(
        "cryptography", "", modulo="cryptography",
        modulo_teste="cryptography.hazmat.primitives.ciphers.aead",
        pacote_debian="python3-cryptography",
        descricao="AES-256-GCM, que cifra as entradas"),
]


@dataclass
class Problema:
    requisito: Requisito
    tipo: str        # "ausente", "versao_antiga" ou "erro_importacao"
    detalhe: str = ""

    def descrever(self) -> str:
        if self.tipo == "ausente":
            return f"falta instalar: {self.requisito.rotulo}"
        if self.tipo == "versao_antiga":
            return (f"versão antiga instalada: {self.requisito.nome} "
                    f"{self.detalhe} (o BitCofre pede "
                    f"{self.requisito.nome}{self.requisito.especificacao})")
        return (f"{self.requisito.nome} está instalado, mas não abriu "
                f"({self.detalhe})")


@dataclass
class PlanoInstalacao:
    comando: list[str] | None   # None = só instruções manuais
    explicacao: str
    manual: str = field(default="")


def raiz_do_projeto() -> Path:
    return Path(__file__).resolve().parent.parent


# ----------------------------------------------------------------------
# Versões
# ----------------------------------------------------------------------

def _tupla_versao(versao: str) -> tuple[int, ...]:
    numeros = []
    for parte in re.split(r"[.\-+_]", versao.strip()):
        casamento = re.match(r"(\d+)", parte)
        numeros.append(int(casamento.group(1)) if casamento else 0)
    return tuple(numeros) or (0,)


def versao_atende(instalada: str, especificacao: str) -> bool:
    """Confere especificações simples: >=, >, ==, ~=, <=, <, !=."""
    if not especificacao:
        return True
    atual = _tupla_versao(instalada)
    for regra in especificacao.split(","):
        casamento = re.match(r"^(>=|<=|==|~=|!=|>|<)\s*(.+)$", regra.strip())
        if not casamento:
            continue
        operador, alvo_texto = casamento.groups()
        alvo = _tupla_versao(alvo_texto)
        tamanho = max(len(atual), len(alvo))
        a = atual + (0,) * (tamanho - len(atual))
        b = alvo + (0,) * (tamanho - len(alvo))
        if operador == ">=" and not a >= b:
            return False
        if operador == ">" and not a > b:
            return False
        if operador == "<=" and not a <= b:
            return False
        if operador == "<" and not a < b:
            return False
        if operador == "==" and not a == b:
            return False
        if operador == "!=" and not a != b:
            return False
        if operador == "~=" and not (a >= b and a[:max(1, len(alvo) - 1)]
                                     == b[:max(1, len(alvo) - 1)]):
            return False
    return True


def versao_instalada(requisito: Requisito) -> str | None:
    """Versão instalada do requisito, ou None se não estiver instalado.

    Procura primeiro nos metadados das distribuições (pip e pacotes do
    Debian que registram metadados) e depois no __version__ do módulo
    (o pacote python3-pyside6.qtwidgets do Debian é encontrado assim).
    """
    for nome in {requisito.nome, requisito.modulo}:
        try:
            return importlib.metadata.version(nome)
        except importlib.metadata.PackageNotFoundError:
            pass
    if importlib.util.find_spec(requisito.modulo) is None:
        return None
    try:
        modulo = importlib.import_module(requisito.modulo)
    except Exception:
        return ""  # está lá, mas não importa; verificar() detalha
    return str(getattr(modulo, "__version__", "") or "")


def _erro_de_importacao(modulo: str) -> str:
    try:
        importlib.import_module(modulo)
        return ""
    except Exception as erro:  # ImportError e cia.
        return f"{type(erro).__name__}: {erro}"


def verificar(requisitos: list[Requisito] | None = None,
              versao_fn=versao_instalada) -> list[Problema]:
    """Lista o que falta ou não abre (vazia = tudo certo)."""
    problemas = []
    for requisito in (REQUISITOS if requisitos is None else requisitos):
        versao = versao_fn(requisito)
        if versao is None:
            problemas.append(Problema(requisito, "ausente"))
            continue
        if versao and not versao_atende(versao, requisito.especificacao):
            problemas.append(Problema(requisito, "versao_antiga", versao))
            continue
        # Presente: precisa abrir de verdade (o Qt via pip, por
        # exemplo, importa o pacote mas não as janelas sem as
        # bibliotecas gráficas do sistema).
        detalhe = _erro_de_importacao(requisito.modulo_teste or requisito.modulo)
        if detalhe:
            problemas.append(Problema(requisito, "erro_importacao", detalhe))
    return problemas


# ----------------------------------------------------------------------
# Como instalar neste ambiente
# ----------------------------------------------------------------------

def em_ambiente_virtual() -> bool:
    return sys.prefix != getattr(sys, "base_prefix", sys.prefix)


def python_gerenciado_pelo_sistema() -> bool:
    """True no Python do Debian/Ubuntu (PEP 668): pip nele é proibido."""
    if em_ambiente_virtual():
        return False
    stdlib = Path(sysconfig.get_path("stdlib"))
    return (stdlib / "EXTERNALLY-MANAGED").exists()


def _instrucoes_manuais(problemas: list[Problema]) -> str:
    if plataforma.eh_windows():
        return "\n".join([
            "Para instalar manualmente no Windows, o caminho fácil é",
            "o INSTALAR-WINDOWS.bat do pacote: ele prepara tudo e",
            "cria o BitCofreLABS.exe com atalhos, sem administrador.",
            "Ou, num ambiente virtual (venv), na pasta do BitCofre:",
            "    py -3 -m venv .venv",
            "    .venv\\Scripts\\pip install -r requirements.txt",
            "    .venv\\Scripts\\python main.py",
            "Sem as dependências gráficas, a versão de terminal "
            "continua:  py -3 main.py --cli",
        ])
    pacotes_apt = sorted({p.requisito.pacote_debian for p in problemas
                           if p.requisito.pacote_debian})
    linhas = ["Para instalar manualmente, escolha um dos caminhos:"]
    if pacotes_apt:
        linhas.append("  No Debian (pacotes do sistema):")
        linhas.append(f"    sudo apt install {' '.join(pacotes_apt)}")
    linhas.append("  Num ambiente virtual (venv), na pasta do BitCofre:")
    linhas.append("    python3 -m venv .venv")
    linhas.append("    .venv/bin/pip install -r requirements.txt")
    linhas.append("    .venv/bin/python main.py")
    linhas.append("Sem as dependências gráficas, a versão de terminal "
                  "continua:  python3 main.py --cli")
    return "\n".join(linhas)


def plano_instalacao(problemas: list[Problema]) -> PlanoInstalacao:
    """Decide o comando de instalação certo para este ambiente."""
    manual = _instrucoes_manuais(problemas)
    requisitos_txt = raiz_do_projeto() / "requirements.txt"

    if em_ambiente_virtual():
        if importlib.util.find_spec("pip") is None:
            return PlanoInstalacao(
                None,
                "Este ambiente virtual não tem o pip, então não consigo "
                "instalar automaticamente.",
                manual)
        if requisitos_txt.exists():
            comando = [sys.executable, "-m", "pip", "install",
                       "-r", str(requisitos_txt)]
        else:
            comando = [sys.executable, "-m", "pip", "install"] + [
                p.requisito.nome + p.requisito.especificacao
                for p in problemas]
        return PlanoInstalacao(
            comando,
            "Vou instalar no ambiente virtual atual, com o pip dele "
            "(sem sudo, sem tocar no Python do sistema).",
            manual)

    if plataforma.eh_windows():
        # Fora de venv no Windows: pip só para o usuário atual
        # (--user), sem administrador e sem tocar no Python dos
        # outros usuários. O caminho recomendado continua sendo o
        # INSTALAR-WINDOWS.bat, que gera o .exe isolado.
        if importlib.util.find_spec("pip") is None:
            return PlanoInstalacao(
                None,
                "Este Python não tem o pip, então não consigo "
                "instalar automaticamente.",
                manual)
        if requisitos_txt.exists():
            comando = [sys.executable, "-m", "pip", "install",
                       "--user", "-r", str(requisitos_txt)]
        else:
            comando = [sys.executable, "-m", "pip", "install",
                       "--user"] + [
                p.requisito.nome + p.requisito.especificacao
                for p in problemas]
        return PlanoInstalacao(
            comando,
            "Vou instalar só para o seu usuário do Windows "
            "(pip --user, sem administrador).",
            manual)

    # Fora de venv no Linux: o caminho é o pacote oficial do Debian,
    # junto as bibliotecas gráficas do Qt. Nunca pip com sudo, nunca
    # pip forçado no Python do sistema.
    pacotes_apt = sorted({p.requisito.pacote_debian for p in problemas
                           if p.requisito.pacote_debian})
    if pacotes_apt and shutil.which("apt"):
        return PlanoInstalacao(
            ["sudo", "apt", "install", "-y", *pacotes_apt],
            "Este é o Python do sistema (Debian), onde o pip não deve "
            "mexer. O caminho certo é o pacote oficial do Debian. O "
            "comando pede a sua senha de administrador (sudo) — é o "
            "apt instalando, nunca o pip com sudo.",
            manual)
    return PlanoInstalacao(
        None,
        "Não achei um caminho seguro de instalação automática aqui; "
        "não vou forçar o pip no Python do sistema.",
        manual)


# ----------------------------------------------------------------------
# Conversa com o usuário (sem Qt: o Qt pode ser justamente o que falta)
# ----------------------------------------------------------------------

def perguntar(mensagem: str) -> bool | None:
    """Pergunta sim/não. None = não há como perguntar (sem terminal)."""
    if sys.stdin.isatty():
        try:
            resposta = input(f"{mensagem} [s/N] ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            return False
        return resposta in ("s", "sim", "y", "yes")
    # Aberto pelo atalho, sem terminal: tenta uma janelinha do sistema.
    if plataforma.eh_windows():
        try:
            import ctypes
            # MB_YESNO | MB_ICONQUESTION; IDYES = 6.
            resposta = ctypes.windll.user32.MessageBoxW(
                None, mensagem, "BitCofre LABS", 0x04 | 0x20)
            return resposta == 6
        except Exception:
            return None
    if shutil.which("zenity"):
        resultado = subprocess.run(
            ["zenity", "--question", "--title=BitCofre LABS",
             f"--text={mensagem}", "--ok-label=Instalar",
             "--cancel-label=Agora não"])
        return resultado.returncode == 0
    if shutil.which("kdialog"):
        resultado = subprocess.run(
            ["kdialog", "--title", "BitCofre LABS", "--yesno", mensagem])
        return resultado.returncode == 0
    return None


def _executar(comando: list[str]) -> int:
    """Roda o comando mostrando a saída (senha do sudo, progresso)."""
    try:
        return subprocess.run(comando).returncode
    except OSError:
        return 1


def _recarregar_caminhos() -> None:
    """Depois de instalar, faz este processo enxergar o pacote novo."""
    try:
        usuario = site.getusersitepackages()
    except Exception:
        usuario = ""
    if usuario and usuario not in sys.path and Path(usuario).exists():
        sys.path.append(usuario)
    importlib.invalidate_caches()


# ----------------------------------------------------------------------
# Ponto de entrada chamado pelo main.py
# ----------------------------------------------------------------------

def garantir_dependencias(requisitos: list[Requisito] | None = None,
                          verificar_fn=verificar,
                          plano_fn=plano_instalacao,
                          perguntar_fn=perguntar,
                          executar_fn=_executar,
                          imprimir=print) -> bool:
    """True = pode abrir a janela. False = encerra com explicação."""
    if os.environ.get("BITCOFRE_SEM_VERIFICAR") == "1":
        return True
    if plataforma.congelado():
        # BitCofreLABS.exe: as bibliotecas vão dentro do arquivo
        # único; nada para verificar nem instalar.
        return True
    if sys.version_info < PYTHON_MINIMO:
        imprimir("O BitCofre LABS precisa do Python "
                 f"{PYTHON_MINIMO[0]}.{PYTHON_MINIMO[1]} ou mais novo; "
                 f"este é o {sys.version.split()[0]}.")
        return False

    problemas = verificar_fn(requisitos)
    if not problemas:
        return True  # caminho feliz: abre direto, sem incomodar

    imprimir("O BitCofre LABS ainda não pode abrir a janela: "
             "falta uma dependência.")
    for problema in problemas:
        imprimir(f"  - {problema.descrever()}")
    plano = plano_fn(problemas)
    imprimir(plano.explicacao)

    if plano.comando is None:
        imprimir(plano.manual)
        return False

    imprimir("Comando que será executado:")
    imprimir("  " + " ".join(plano.comando))
    resposta = perguntar_fn("Posso instalar agora?")
    if resposta is None:
        imprimir("Não consegui perguntar (sem terminal aberto), então "
                 "não instalei nada.")
        imprimir(plano.manual)
        return False
    if not resposta:
        imprimir("Tudo bem, não instalei nada.")
        imprimir(plano.manual)
        return False

    imprimir("Instalando…")
    codigo = executar_fn(plano.comando)
    _recarregar_caminhos()
    restantes = verificar_fn(requisitos)
    if codigo == 0 and not restantes:
        imprimir("Pronto, dependência instalada. Abrindo o BitCofre…")
        return True

    imprimir("A instalação não resolveu. Não se preocupe: nada foi "
             "quebrado.")
    for problema in restantes:
        imprimir(f"  - {problema.descrever()}")
    imprimir(plano.manual)
    return False
