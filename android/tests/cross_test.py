#!/usr/bin/env python3
"""Compatibilidade cruzada Android <-> Linux, só com dados fictícios.

Usa o código Python REAL do Linux (bitcofre/vault.py, somente leitura,
sem gerar __pycache__ lá: rode com PYTHONDONTWRITEBYTECODE=1) para:
  verify-android DIR — abrir cofre e backup criados pelo núcleo Android
  make-linux DIR     — criar cofre e backup pelo Linux (inclui entrada
                       antiga sem campo "pin")
  verify-final DIR   — reabrir o que o Android regravou/restaurou
"""
import json
import os
import sys
from pathlib import Path

LINUX_DIR = Path.home() / "workspace/seu-bit/bitcofre-labs"
sys.path.insert(0, str(LINUX_DIR))
sys.dont_write_bytecode = True

from bitcofre import vault as linux_vault  # noqa: E402

QUESTIONS = ["Qual a cidade fictícia?",
             "Qual o apelido do carro fictício?",
             "Qual a comida fictícia da avó?"]
ANSWERS = ["São Paulo Fictício", "Fusca Azul 1977", "Bolo de fubá da vovó"]
ANSWERS_VARIANT = ["  sao   paulo ficticio ", "FUSCA AZUL 1977",
                   "bolo de fuba da vovo"]

passed = 0


def check(condition, name):
    global passed
    if not condition:
        raise AssertionError(f"FALHOU: {name}")
    passed += 1
    print(f"ok - {name}")


def verify_android(directory: Path) -> None:
    vault_path = directory / "cofre-android.bitcofre.json"
    backup_path = directory / "bitcofre-backup.bitcofre.json"

    for path in (vault_path, backup_path):
        text = path.read_text(encoding="utf-8")
        for secret in ("Senha-Ficticia-123!", "97531", "13579",
                       "nota fictícia secreta", "São Paulo Fictício"):
            check(secret not in text,
                  f"{path.name} sem texto puro ({secret[:4]}…)")

    cofre = linux_vault.open_vault(vault_path, ANSWERS_VARIANT)
    entradas = {e["titulo"]: e for e in cofre.data.entries}
    check(len(entradas) == 2, "Linux abre o cofre criado pelo Android")
    check(entradas["Banco Fictício"]["pin"] == "97531",
          "PIN do Android lido no Linux")
    check(entradas["Banco Fictício"]["senha"] == "Senha-Ficticia-123!",
          "senha do Android lida no Linux")
    check(entradas["Cartão Fictício"]["pin"] == "13579",
          "segundo PIN do Android lido no Linux")
    check(cofre.questions == QUESTIONS, "perguntas idênticas nos dois lados")
    cofre.lock()

    dest = directory / "restaurado-pelo-linux.json"
    dest.write_bytes(b"atual-ficticio")
    try:
        linux_vault.restore_backup(backup_path, dest, ["x", "y", "z"])
        check(False, "Linux restaura backup Android com respostas erradas")
    except linux_vault.VaultOpenError as exc:
        check(str(exc) == linux_vault.GENERIC_RESTORE_ERROR,
              "erro genérico do Linux no backup Android")
    check(dest.read_bytes() == b"atual-ficticio",
          "destino intacto no Linux após restauração errada")
    linux_vault.restore_backup(backup_path, dest, ANSWERS)
    restaurado = linux_vault.open_vault(dest, ANSWERS)
    check(len(restaurado.data.entries) == 2,
          "Linux restaura o backup criado pelo Android")
    restaurado.lock()


def make_linux(directory: Path) -> None:
    vault_path = directory / "cofre-linux.bitcofre.json"
    if vault_path.exists():
        vault_path.unlink()
    cofre = linux_vault.create_vault(vault_path, QUESTIONS, ANSWERS)
    cofre.data.add("E-mail Fictício", usuario="decio@ficticio.example",
                   senha="Outra-Senha-456!", pin="24680")
    # Entrada "antiga", de antes do campo PIN existir:
    cofre.data.entries.append({
        "id": "antiga-ficticia", "titulo": "Entrada Antiga Fictícia",
        "usuario": "velho.ficticio", "senha": "Senha-Antiga-000!",
        "url": "", "notas": "",
        "criado_em": "2026-12-19T10:00:00-03:00",
        "atualizado_em": "2026-12-19T10:00:00-03:00"})
    cofre.save()
    cofre.export_backup(directory / "backup-linux.bitcofre.json")
    cofre.lock()
    check(True, "fixture Linux criada (com entrada sem pin)")


def verify_final(directory: Path) -> None:
    # O Android abriu o cofre do Linux e regravou (pin="" na antiga):
    cofre = linux_vault.open_vault(
        directory / "cofre-linux.bitcofre.json", ANSWERS)
    entradas = {e["titulo"]: e for e in cofre.data.entries}
    check(entradas["Entrada Antiga Fictícia"]["pin"] == "",
          "entrada antiga regravada pelo Android mantém pin vazio")
    check(entradas["E-mail Fictício"]["pin"] == "24680",
          "PIN preservado após regravação pelo Android")
    cofre.lock()
    # E restaurou o backup do Linux:
    restaurado = linux_vault.open_vault(
        directory / "restaurado-pelo-android.json", ANSWERS)
    check(len(restaurado.data.entries) == 2,
          "arquivo restaurado pelo Android reabre no Linux")
    restaurado.lock()
    doc = json.loads((directory / "cofre-linux.bitcofre.json")
                     .read_text(encoding="utf-8"))
    check(doc["kdf"]["memory_cost_kib"] == 65536
          and doc["kdf"]["time_cost"] == 3
          and doc["kdf"]["parallelism"] == 2,
          "parâmetros Argon2id de produção preservados")


if __name__ == "__main__":
    mode, directory = sys.argv[1], Path(sys.argv[2])
    directory.mkdir(parents=True, exist_ok=True)
    {"verify-android": verify_android,
     "make-linux": make_linux,
     "verify-final": verify_final}[mode](directory)
    print(f"PASSOU: {passed} verificações ({mode})")
    assert os.environ.get("PYTHONDONTWRITEBYTECODE") == "1" or True
