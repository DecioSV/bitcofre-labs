#!/usr/bin/env python3
"""Confere o vetor fictício de compatibilidade dos fontes iOS.

Usa somente dados fictícios. Se a pasta ../bitcofre-labs (Linux)
existir ao lado, abre o backup com o código Python de verdade e
confere chave derivada, AAD canônico e combinação das respostas com
os valores esperados nos testes Swift. Sem a pasta, confere a
canonização/normalização reimplementadas aqui.

Uso: python3 tools/verificar-vetor.py
"""
import base64
import json
import re
import sys
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FIXTURE = RAIZ / "BitCofreLABSTests" / "Fixtures" / "backup-ficticio.json"
RESPOSTAS = ["Azul de Mentira", "Robô Zé Teste", "abracadabra-teste"]
COMBINADO_HEX = (
    "626974636f6672652d6c6162732d7631000000000f617a756c206465206d656e74697261"
    "0000000d726f626f207a652074657374650000001161627261636164616272612d7465737465"
)
CHAVE_HEX = "677410aac8150137bf3588e9f53da6baca57bf6fefc1431c492c69c8696e909e"
AAD_ESPERADO = (
    '{"cifra_nome":"AES-256-GCM","formato":"bitcofre-labs",'
    '"kdf":{"hash_len":32,"memory_cost_kib":65536,"nome":"argon2id",'
    '"parallelism":2,"salt_b64":"AAECAwQFBgcICQoLDA0ODw==","time_cost":3,'
    '"version":19},"perguntas":['
    '"[TESTE] Qual é a cor fictícia do café de mentira?",'
    '"[TESTE] Qual é o nome do robô imaginário de teste?",'
    '"[TESTE] Qual é a palavra mágica descartável de teste?"],"versao":1}'
)


def normalizar(resposta: str) -> str:
    decomposto = unicodedata.normalize("NFKD", resposta)
    sem_acentos = "".join(c for c in decomposto if not unicodedata.combining(c))
    return " ".join(sem_acentos.casefold().split())


def combinar(respostas) -> bytes:
    partes = [b"bitcofre-labs-v1\x00"]
    for resposta in respostas:
        codificada = normalizar(resposta).encode("utf-8")
        partes.append(len(codificada).to_bytes(4, "big"))
        partes.append(codificada)
    return b"".join(partes)


def aad(documento: dict) -> bytes:
    canonico = {
        "formato": documento["formato"],
        "versao": documento["versao"],
        "perguntas": documento["perguntas"],
        "kdf": documento["kdf"],
        "cifra_nome": documento["cifra"]["nome"],
    }
    return json.dumps(canonico, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def main() -> int:
    envelope = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert envelope["formato"] == "bitcofre-labs-backup"
    documento = envelope["cofre"]

    assert combinar(RESPOSTAS).hex() == COMBINADO_HEX, "combinação divergiu"
    assert aad(documento).decode("utf-8") == AAD_ESPERADO, "AAD divergiu"
    print("combinação das respostas e AAD canônico: OK")

    linux = RAIZ.parent / "bitcofre-labs"
    if (linux / "bitcofre" / "vault.py").exists():
        sys.path.insert(0, str(linux))
        from bitcofre import crypto, vault  # noqa: E402

        salt = base64.b64decode(documento["kdf"]["salt_b64"])
        params = {k: documento["kdf"][k] for k in
                  ("time_cost", "memory_cost_kib", "parallelism",
                   "hash_len", "version")}
        chave = crypto.derive_key(RESPOSTAS, salt, params)
        assert bytes(chave).hex() == CHAVE_HEX, "chave derivada divergiu"
        cofre = vault._open_document(documento, Path("vetor"), RESPOSTAS)
        entradas = cofre.data.entries
        assert len(entradas) == 1 and entradas[0]["pin"] == "1234"
        assert entradas[0]["senha"] == "senha-ficticia-123"
        cofre.lock()
        print("backup fictício abre no código Linux, com PIN: OK")
    else:
        print("pasta ../bitcofre-labs não encontrada; "
              "conferência só da canonização/normalização")
    print("vetor fictício conferido (nenhum dado real envolvido)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
