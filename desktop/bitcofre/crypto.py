"""Criptografia do BitCofre LABS — só bibliotecas consagradas.

- Derivação da chave: Argon2id (biblioteca argon2-cffi), a partir das
  três respostas combinadas. As respostas em si nunca são guardadas.
- Cifra autenticada: AES-256-GCM (biblioteca cryptography), com nonce
  aleatório novo a cada salvamento e o cabeçalho do arquivo como dados
  associados (AAD), para adulteração no cabeçalho também ser detectada.

NUNCA há criptografia caseira aqui: se as bibliotecas não estiverem
instaladas, criar/abrir cofre é recusado com explicação — sem
substituto improvisado.
"""

from __future__ import annotations

import re
import unicodedata

# Parâmetros Argon2id de produção: 64 MiB, 3 passadas.
# Ficam gravados no cabeçalho do cofre, para poderem evoluir depois.
DEFAULT_KDF_PARAMS = {
    "time_cost": 3,
    "memory_cost_kib": 64 * 1024,
    "parallelism": 2,
    "hash_len": 32,          # chave AES-256
    "version": 19,           # Argon2 versão 1.3
}
SALT_LEN = 16
NONCE_LEN = 12               # padrão recomendado para AES-GCM

_DOMAIN = b"bitcofre-labs-v1\x00"


class CryptoUnavailable(RuntimeError):
    """Bibliotecas de criptografia não instaladas."""


def crypto_available() -> tuple[bool, str]:
    """(disponível?, explicação). Não instala nada, só verifica."""
    missing = []
    try:
        import argon2.low_level  # noqa: F401
    except ImportError:
        missing.append("argon2-cffi")
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: F401
    except ImportError:
        missing.append("cryptography")
    if missing:
        return False, (
            "Faltam bibliotecas de criptografia: " + ", ".join(missing) + ". "
            "Sem elas o BitCofre não cria nem abre cofre (nada de "
            "criptografia caseira). Veja o README para instalar num "
            "ambiente virtual, se o Patrão aprovar."
        )
    return True, ""


# Sequências de escape de terminal (setas, Home/End, teclas de função):
# CSI (ESC [ ... letra) e SS3 (ESC O letra). Num campo mascarado elas
# não aparecem na tela, mas entrariam na resposta se não forem removidas.
_ESCAPE_RE = re.compile(r"\x1b(?:\[[0-9;?]*[ -/]*[@-~]|O[@-~]|.)", re.DOTALL)


def clean_typed_secret(text: str) -> str:
    """Limpa o que foi digitado/colado num campo mascarado.

    Um terminal pode entregar caracteres invisíveis junto da resposta:
    Backspace que o terminal não reconhece como apagar (\\x08/\\x7f
    literais), setas (sequências ESC), ou colagem com caracteres de
    largura zero/BOM. Sem esta limpeza, duas digitações visivelmente
    iguais "não conferem" sem o usuário ver o porquê.

    - \\x08 e \\x7f apagam o caractere anterior, como o usuário quis.
    - Sequências de escape (setas etc.) são descartadas.
    - Demais controles (Cc) e formatação invisível (Cf: zero-width,
      BOM) são descartados. Espaços de verdade ficam.
    """
    text = _ESCAPE_RE.sub("", str(text))
    out: list[str] = []
    for ch in text:
        if ch in ("\x08", "\x7f"):
            if out:
                out.pop()
        elif unicodedata.category(ch) in ("Cc", "Cf") and not ch.isspace():
            continue
        else:
            out.append(ch)
    return "".join(out)


def normalize_answer(answer: str) -> str:
    """Normaliza uma resposta para comparação via derivação da chave.

    Maiúsculas/minúsculas, acentos e espaços extras não importam:
    "  São   PAULO " e "sao paulo" viram a mesma coisa. Pontuação e
    as palavras em si continuam importando. Caracteres invisíveis de
    terminal/colagem também não importam (ver clean_typed_secret) —
    vale igual na criação, na repetição e no desbloqueio.
    """
    decomposed = unicodedata.normalize("NFKD", clean_typed_secret(answer))
    without_accents = "".join(
        c for c in decomposed if not unicodedata.combining(c)
    )
    return " ".join(without_accents.casefold().split())


def combine_answers(answers: list[str]) -> bytes:
    """Combina as três respostas normalizadas sem ambiguidade.

    Cada resposta entra com o seu comprimento na frente, então
    ("ab", "c", "d") nunca se confunde com ("a", "bc", "d").
    """
    if len(answers) != 3:
        raise ValueError("O cofre exige exatamente três respostas.")
    parts = [_DOMAIN]
    for answer in answers:
        encoded = normalize_answer(answer).encode("utf-8")
        if not encoded:
            raise ValueError("Resposta vazia não vale: responda às três perguntas.")
        parts.append(len(encoded).to_bytes(4, "big"))
        parts.append(encoded)
    return b"".join(parts)


def derive_key(answers: list[str], salt: bytes, params: dict) -> bytearray:
    """Argon2id sobre as três respostas combinadas -> chave de 32 bytes."""
    ok, why = crypto_available()
    if not ok:
        raise CryptoUnavailable(why)
    from argon2.low_level import Type, hash_secret_raw

    key = hash_secret_raw(
        secret=combine_answers(answers),
        salt=salt,
        time_cost=int(params["time_cost"]),
        memory_cost=int(params["memory_cost_kib"]),
        parallelism=int(params["parallelism"]),
        hash_len=int(params["hash_len"]),
        type=Type.ID,
        version=int(params.get("version", 19)),
    )
    return bytearray(key)  # bytearray para poder apagar da memória ao bloquear


def encrypt(key: bytearray, plaintext: bytes, nonce: bytes, aad: bytes) -> bytes:
    ok, why = crypto_available()
    if not ok:
        raise CryptoUnavailable(why)
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    return AESGCM(bytes(key)).encrypt(nonce, plaintext, aad)


def decrypt(key: bytearray, ciphertext: bytes, nonce: bytes, aad: bytes) -> bytes:
    """Levanta ValueError genérico se a chave estiver errada ou o
    arquivo tiver sido adulterado — sem dizer o que falhou."""
    ok, why = crypto_available()
    if not ok:
        raise CryptoUnavailable(why)
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    try:
        return AESGCM(bytes(key)).decrypt(nonce, ciphertext, aad)
    except InvalidTag as exc:
        raise ValueError("chave ou arquivo inválido") from exc


def wipe(key: bytearray | None) -> None:
    """Apaga a chave da memória, no melhor esforço do Python.

    Honestidade: o Python pode ter feito cópias internas; isto reduz a
    exposição, não é garantia absoluta. Ver limites no README.
    """
    if key is not None:
        for i in range(len(key)):
            key[i] = 0
