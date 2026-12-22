"""Diferenças de plataforma (Linux × Windows) num lugar só.

Só biblioteca padrão: este módulo é importado antes das janelas e
das bibliotecas de criptografia.

- Dados do usuário: Linux em ``~/.local/share/bitcofre-labs``
  (respeitando ``XDG_DATA_HOME``), Windows em
  ``%APPDATA%\\BitCofreLABS``. A variável ``BITCOFRE_HOME`` vence
  nas duas plataformas (testes e uso avançado). O formato do
  cofre é o mesmo nas duas: um backup feito numa abre na outra.
- Recursos (assets): rodando dos fontes, a pasta ``assets`` ao
  lado do pacote; congelado pelo PyInstaller (BitCofreLABS.exe),
  a pasta temporária de extração ``sys._MEIPASS``.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

NOME_PASTA_WINDOWS = "BitCofreLABS"
NOME_PASTA_LINUX = "bitcofre-labs"


def eh_windows(sistema: str | None = None) -> bool:
    return (sistema or sys.platform).startswith("win")


def congelado() -> bool:
    """True no executável gerado pelo PyInstaller (arquivo único)."""
    return bool(getattr(sys, "frozen", False))


def pasta_dados_padrao(ambiente: dict | None = None,
                       sistema: str | None = None,
                       casa: Path | None = None) -> Path:
    """Pasta de dados do usuário (cofre + preferências).

    Nunca é a pasta do programa: atualizar ou desinstalar o
    BitCofre não apaga nem sobrescreve o cofre.
    """
    env = os.environ if ambiente is None else ambiente
    override = env.get("BITCOFRE_HOME")
    if override:
        return Path(override).expanduser()
    if eh_windows(sistema):
        appdata = env.get("APPDATA")
        base = (Path(appdata).expanduser() if appdata
                else (casa or Path.home()) / "AppData" / "Roaming")
        return base / NOME_PASTA_WINDOWS
    xdg = env.get("XDG_DATA_HOME")
    base = (Path(xdg).expanduser() if xdg
            else (casa or Path.home()) / ".local" / "share")
    return base / NOME_PASTA_LINUX


def pasta_recursos() -> Path:
    """Raiz dos arquivos que acompanham o programa (assets etc.)."""
    if congelado():
        return Path(getattr(sys, "_MEIPASS",
                            Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parent.parent


def pasta_assets() -> Path:
    return pasta_recursos() / "assets"
