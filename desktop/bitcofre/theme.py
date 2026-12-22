"""Identidade visual do BitCofre LABS no terminal.

Paleta oficial:
  grafite    #1E2430
  verde Bit  #2ECC71
  âmbar Café #F2B705
  off-white  #F7F3E9

Usa ANSI truecolor quando o terminal suporta. Sem suporte, com
NO_COLOR definido ou com cores desligadas nas preferências, cai para
texto puro — o conteúdo continua o mesmo, só sem cor.
"""

from __future__ import annotations

import os
import sys

PALETTE = {
    "grafite": (0x1E, 0x24, 0x30),
    "verde_bit": (0x2E, 0xCC, 0x71),
    "ambar_cafe": (0xF2, 0xB7, 0x05),
    "off_white": (0xF7, 0xF3, 0xE9),
}

RESET = "\033[0m"
BOLD = "\033[1m"


def _fg(rgb: tuple[int, int, int]) -> str:
    return f"\033[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m"


def _bg(rgb: tuple[int, int, int]) -> str:
    return f"\033[48;2;{rgb[0]};{rgb[1]};{rgb[2]}m"


def truecolor_supported(stream=None, environ=None) -> bool:
    """True se dá para usar cor truecolor neste terminal."""
    env = os.environ if environ is None else environ
    if "NO_COLOR" in env:
        return False
    if env.get("TERM", "") in ("", "dumb"):
        return False
    stream = sys.stdout if stream is None else stream
    isatty = getattr(stream, "isatty", None)
    if not (callable(isatty) and isatty()):
        return False
    colorterm = env.get("COLORTERM", "").lower()
    return colorterm in ("truecolor", "24bit") or "256color" in env.get("TERM", "")


class Theme:
    """Aplica a paleta conforme tema/contraste/preferência de cores."""

    def __init__(self, tema: str = "grafite", contraste: str = "normal",
                 cores: str = "auto", stream=None, environ=None):
        self.tema = tema if tema in ("grafite", "claro") else "grafite"
        self.contraste = contraste if contraste in ("normal", "alto") else "normal"
        if cores == "nunca":
            self.color = False
        elif cores == "sempre":
            env = os.environ if environ is None else environ
            # NO_COLOR vence até o "sempre": é um pedido explícito do usuário.
            self.color = "NO_COLOR" not in env
        else:  # auto
            self.color = truecolor_supported(stream=stream, environ=environ)

    def _paint(self, text: str, fg=None, bg=None, bold: bool = False) -> str:
        if not self.color:
            return text
        codes = ""
        if bold or self.contraste == "alto":
            codes += BOLD
        if fg is not None:
            codes += _fg(PALETTE[fg])
        if bg is not None:
            codes += _bg(PALETTE[bg])
        return f"{codes}{text}{RESET}" if codes else text

    # Papéis de cor -------------------------------------------------
    def title(self, text: str) -> str:
        if self.tema == "claro":
            return self._paint(text, fg="grafite", bg="off_white", bold=True)
        return self._paint(text, fg="verde_bit", bg="grafite", bold=True)

    def accent(self, text: str) -> str:
        return self._paint(text, fg="ambar_cafe", bold=True)

    def ok(self, text: str) -> str:
        return self._paint(text, fg="verde_bit", bold=True)

    def text(self, text: str) -> str:
        if self.tema == "claro":
            return self._paint(text, fg="grafite")
        return self._paint(text, fg="off_white")

    def muted(self, text: str) -> str:
        # Sem cinza na paleta: texto puro (ou off-white sem negrito).
        return self.text(text) if self.contraste == "alto" else text


# ---------------------------------------------------------------------
# Ícones em arte ASCII/Unicode
# ---------------------------------------------------------------------

ICONS = {
    "cadeado-pixel": {
        "nome": "Cadeado Pixel Clássico",
        "unicode": [
            "   ▄████▄   ",
            "  ██    ██  ",
            "  ████████  ",
            "  ██ ▄▄ ██  ",
            "  ██ ▀▀ ██  ",
            "  ████████  ",
        ],
        "ascii": [
            "   .----.   ",
            "  /      \\  ",
            "  +------+  ",
            "  |  []  |  ",
            "  |  ||  |  ",
            "  +------+  ",
        ],
    },
    "chave-bit": {
        "nome": "Chave Bit",
        "unicode": [
            "    ╭──╮    ",
            "    │  │    ",
            "  ╭─┴──┴─╮  ",
            "  │  ●   │  ",
            "  │  │─● │  ",
            "  ╰──────╯  ",
        ],
        "ascii": [
            "    .--.    ",
            "    |  |    ",
            "  .-+--+-.  ",
            "  |  o   |  ",
            "  |  |-o |  ",
            "  '------'  ",
        ],
    },
    "terminal-seguro": {
        "nome": "Terminal Seguro",
        "unicode": [
            "  ╭────────╮ ",
            "  │ >_  ⚿ │ ",
            "  │ $ **** │ ",
            "  │ ✓ ok   │ ",
            "  ╰────────╯ ",
        ],
        "ascii": [
            "  .--------. ",
            "  | >_  [] | ",
            "  | $ **** | ",
            "  | [ok]   | ",
            "  '--------' ",
        ],
    },
}

DEFAULT_ICON = "chave-bit"


def icon_lines(icon_id: str, unicode_ok: bool = True) -> list[str]:
    icon = ICONS.get(icon_id, ICONS[DEFAULT_ICON])
    return list(icon["unicode" if unicode_ok else "ascii"])


def banner(theme: Theme, icon_id: str = DEFAULT_ICON,
           unicode_ok: bool = True, version: str = "") -> str:
    """Banner de abertura com identidade e paleta (ou texto puro)."""
    lines = icon_lines(icon_id, unicode_ok=unicode_ok)
    side = [
        "",
        "BITCOFRE LABS",
        "Cofre local, backup único cifrado.",
        "Comece com dados de teste; backup sempre.",
        f"Versão {version}" if version else "",
        "",
    ]
    out = []
    for i, art in enumerate(lines):
        text = side[i] if i < len(side) else ""
        if text == "BITCOFRE LABS":
            rendered = theme.title(f"  {text}  ")
        elif "dados de teste" in text:
            rendered = theme.accent(text)
        elif text:
            rendered = theme.text(text)
        else:
            rendered = ""
        out.append(f"{theme.ok(art)}  {rendered}".rstrip())
    return "\n".join(out)
