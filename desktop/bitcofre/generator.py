"""Gerador de senhas do BitCofre LABS.

Usa o módulo `secrets` da biblioteca padrão (aleatoriedade do sistema
operacional, própria para senhas). Garante pelo menos um caractere de
cada classe escolhida.
"""

from __future__ import annotations

import secrets
import string

CLASSES = {
    "maiusculas": string.ascii_uppercase,
    "minusculas": string.ascii_lowercase,
    "digitos": string.digits,
    "simbolos": "!@#$%&*()-_=+[]{};:,.?",
}
AMBIGUOS = set("Il1O0|`'\"")


def generate(length: int = 20, maiusculas: bool = True,
             minusculas: bool = True, digitos: bool = True,
             simbolos: bool = True, evitar_ambiguos: bool = True) -> str:
    if not 8 <= int(length) <= 128:
        raise ValueError("Comprimento deve ficar entre 8 e 128 caracteres.")
    chosen = {
        name: chars for name, chars in CLASSES.items()
        if {"maiusculas": maiusculas, "minusculas": minusculas,
            "digitos": digitos, "simbolos": simbolos}[name]
    }
    if not chosen:
        raise ValueError("Escolha pelo menos um tipo de caractere.")
    pools = {}
    for name, chars in chosen.items():
        pool = "".join(c for c in chars if c not in AMBIGUOS) \
            if evitar_ambiguos else chars
        pools[name] = pool
    alphabet = "".join(pools.values())
    rng = secrets.SystemRandom()
    # Um de cada classe escolhida, resto sorteado, depois embaralha.
    chars = [secrets.choice(pool) for pool in pools.values()]
    chars += [secrets.choice(alphabet) for _ in range(int(length) - len(chars))]
    rng.shuffle(chars)
    return "".join(chars)


def generate_from_prefs(gerador_prefs: dict) -> str:
    return generate(
        length=gerador_prefs.get("comprimento", 20),
        maiusculas=gerador_prefs.get("maiusculas", True),
        minusculas=gerador_prefs.get("minusculas", True),
        digitos=gerador_prefs.get("digitos", True),
        simbolos=gerador_prefs.get("simbolos", True),
        evitar_ambiguos=gerador_prefs.get("evitar_ambiguos", True),
    )
