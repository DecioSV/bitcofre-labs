#!/usr/bin/env python3
"""Demonstração de ponta a ponta do BitCofre LABS — SÓ DADOS FICTÍCIOS.

Cria (se ainda não existir) o arquivo ``cofre-teste-ficticio.bitcofre.json``
ao lado deste script, com perguntas, respostas e entradas inventadas e
descartáveis, e prova, sem interação:

1. criar o cofre de teste e fechar;
2. reabrir com as três respostas certas;
3. errar uma resposta em cada posição — a mensagem é sempre a mesma
   e nunca revela qual resposta errou;
4. normalização: maiúsculas, acentos e espaços extras não importam;
5. CRUD de entradas fictícias com PIN (numa cópia temporária, para o
   cofre de teste ficar limpinho), busca sem acento/caixa e sem PIN;
   backup único cifrado, restauração certa e errada sem tocar no atual;
6. gerador de senhas;
7. bloqueio por timeout de sessão e atraso progressivo (relógio falso);
8. o arquivo do cofre não contém respostas nem senhas em texto puro
   e tem permissão 0600.

Uso (na pasta do projeto, com o venv criado — ver README):

    .venv/bin/python teste_ponta_a_ponta.py
    .venv/bin/python teste_ponta_a_ponta.py --recriar-apenas-teste

A segunda forma apaga SOMENTE o cofre de teste fictício (e o .bak dele)
e cria um novo. Nunca toca em nenhum outro cofre.

ATENÇÃO: as perguntas/respostas abaixo são públicas de propósito, para
teste. NUNCA use estas respostas (nem parecidas) num cofre de verdade.
"""

from __future__ import annotations

import argparse
import os
import shutil
import stat
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from bitcofre import generator, vault as vault_mod  # noqa: E402
from bitcofre.session import DelayPolicy, Session  # noqa: E402

PASTA = Path(__file__).resolve().parent
COFRE_TESTE = PASTA / "cofre-teste-ficticio.bitcofre.json"

PERGUNTAS_TESTE = [
    "[TESTE] Qual é a cor fictícia do café de mentira?",
    "[TESTE] Qual é o nome do robô imaginário de teste?",
    "[TESTE] Qual é a palavra mágica descartável de teste?",
]
RESPOSTAS_TESTE = [
    "azul de mentira",
    "Robô Zé Teste",
    "abracadabra-teste",
]
# As mesmas respostas com caixa/acentos/espaços diferentes: têm de abrir.
RESPOSTAS_VARIANTES = [
    "  AZUL   de   MENTIRA ",
    "robo ze teste",
    "ABRACADABRA-TESTE",
]

ENTRADAS_TESTE = [
    {
        "titulo": "exemplo-teste",
        "usuario": "usuario-teste",
        "senha": "senha-ficticia-123",
        "url": "https://example.invalid",
        "notas": "Entrada fictícia de teste. Não é conta de verdade.",
    },
    {
        "titulo": "banco-de-mentira-teste",
        "usuario": "cliente-ficticio",
        "senha": "outra-senha-ficticia-456",
        "url": "https://example.invalid/banco",
        "notas": "Banco imaginário, só para testar busca e edição.",
    },
    {
        "titulo": "email-descartavel-teste",
        "usuario": "teste@example.invalid",
        "senha": "senha-descartavel-789",
        "url": "https://example.invalid/email",
        "notas": "E-mail de mentira em domínio .invalid (não existe).",
    },
]


def ok(texto: str) -> None:
    print(f"  [OK] {texto}")


def criar_cofre_teste() -> None:
    cofre = vault_mod.create_vault(COFRE_TESTE, PERGUNTAS_TESTE, RESPOSTAS_TESTE)
    try:
        for entrada in ENTRADAS_TESTE:
            cofre.data.add(**entrada)
        # Sem .bak: é a criação do cofre de teste, não há versão anterior
        # que valha guardar (o .bak seria o cofre ainda vazio).
        cofre.save(backup=False)
    finally:
        cofre.lock()
    ok(f"cofre de teste criado e fechado: {COFRE_TESTE.name} "
       f"({len(ENTRADAS_TESTE)} entradas fictícias)")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Teste de ponta a ponta do BitCofre LABS (só dados fictícios).")
    parser.add_argument(
        "--recriar-apenas-teste", action="store_true",
        help="apaga só o cofre-teste-ficticio (e o .bak) e cria um novo")
    args = parser.parse_args()

    print("BitCofre LABS — teste de ponta a ponta (SÓ DADOS FICTÍCIOS)")
    print("Versão funcional, ainda sem auditoria externa independente.\n")

    if args.recriar_apenas_teste:
        for caminho in (COFRE_TESTE,
                        COFRE_TESTE.with_suffix(COFRE_TESTE.suffix + ".bak")):
            if caminho.exists():
                caminho.unlink()
                print(f"  (apagado para recriar: {caminho.name})")

    # 1. Criar (ou reaproveitar) o cofre de teste.
    if COFRE_TESTE.exists():
        print(f"  (cofre de teste já existe, reaproveitando: {COFRE_TESTE.name})")
    else:
        criar_cofre_teste()

    # 2. Reabrir com as três respostas certas.
    cofre = vault_mod.open_vault(COFRE_TESTE, RESPOSTAS_TESTE)
    titulos = [e["titulo"] for e in cofre.data.entries]
    assert titulos == [e["titulo"] for e in ENTRADAS_TESTE], titulos
    cofre.lock()
    ok(f"reabriu com as 3 respostas certas; entradas: {', '.join(titulos)}")

    # 3. Errar uma resposta em cada posição: mesma mensagem genérica.
    mensagens = set()
    for posicao in range(3):
        erradas = list(RESPOSTAS_TESTE)
        erradas[posicao] = "resposta-errada-de-teste"
        try:
            vault_mod.open_vault(COFRE_TESTE, erradas)
        except vault_mod.VaultOpenError as exc:
            mensagens.add(str(exc))
        else:
            raise AssertionError(f"abriu com a resposta {posicao + 1} errada!")
    assert len(mensagens) == 1, mensagens
    ok(f"erro em qualquer posição dá a mesma mensagem, sem revelar qual: "
       f"“{mensagens.pop()}”")

    # 4. Normalização: caixa, acentos e espaços extras.
    cofre = vault_mod.open_vault(COFRE_TESTE, RESPOSTAS_VARIANTES)
    assert len(cofre.data.entries) == len(ENTRADAS_TESTE)
    cofre.lock()
    ok("normalização funciona: 'AZUL de MENTIRA', 'robo ze teste' e "
       "'ABRACADABRA-TESTE' abrem o mesmo cofre")

    # 5. CRUD + busca, numa cópia temporária (o cofre de teste fica limpo).
    with tempfile.TemporaryDirectory(prefix="bitcofre-teste-") as tmp:
        copia = Path(tmp) / "copia-teste.bitcofre.json"
        shutil.copyfile(COFRE_TESTE, copia)
        cofre = vault_mod.open_vault(copia, RESPOSTAS_TESTE)
        nova = cofre.data.add(
            titulo="entrada-temporária-teste", usuario="ninguem",
            senha="temporaria-ficticia", url="https://example.invalid/temp",
            notas="Nasce, é editada e é excluída neste teste.",
            pin="246810-ficticio")
        assert cofre.data.search("246810") == []  # PIN fora da busca
        cofre.data.update(nova["id"], notas="Nota editada no teste.")
        achadas = cofre.data.search("BANCO")
        assert [e["titulo"] for e in achadas] == ["banco-de-mentira-teste"]
        # Busca sem acento e em maiúsculas acha o título acentuado.
        achadas = cofre.data.search("TEMPORARIA")
        assert [e["titulo"] for e in achadas] == ["entrada-temporária-teste"]
        # Backup único: exportar, errar sem tocar, restaurar certo.
        backup = cofre.export_backup(Path(tmp))
        assert backup.name == vault_mod.BACKUP_FILENAME
        assert "246810-ficticio" not in backup.read_text(encoding="utf-8")
        antes = copia.read_bytes()
        try:
            vault_mod.restore_backup(
                backup, copia,
                [RESPOSTAS_TESTE[0], "errada", RESPOSTAS_TESTE[2]])
        except vault_mod.VaultOpenError:
            pass
        else:
            raise AssertionError("restaurau com resposta errada!")
        assert copia.read_bytes() == antes
        cofre.data.delete(nova["id"])
        cofre.save()
        cofre.lock()
        vault_mod.restore_backup(backup, copia, RESPOSTAS_TESTE)
        cofre = vault_mod.open_vault(copia, RESPOSTAS_TESTE)
        assert [e["titulo"] for e in cofre.data.entries] == \
            titulos + ["entrada-temporária-teste"]
        assert cofre.data.entries[-1]["pin"] == "246810-ficticio"
        cofre.lock()
    ok("CRUD fictício com PIN, backup único e restauração conferida "
       "funcionam numa cópia; o cofre de teste continua com as 3 entradas")

    # 6. Gerador de senhas (mostra só o tamanho, não guarda em lugar nenhum).
    senha_gerada = generator.generate(length=20)
    assert len(senha_gerada) == 20
    assert any(c.isupper() for c in senha_gerada)
    assert any(c.islower() for c in senha_gerada)
    assert any(c.isdigit() for c in senha_gerada)
    ok(f"gerador criou uma senha de {len(senha_gerada)} caracteres com "
       "maiúsculas, minúsculas, dígitos e símbolos (não foi guardada)")

    # 7. Timeout de sessão e atraso progressivo, com relógio falso.
    agora = [1000.0]
    sessao = Session(timeout_minutes=5, clock=lambda: agora[0])
    sessao.unlock()
    agora[0] += 4 * 60
    assert not sessao.expired()
    agora[0] += 2 * 60  # 6 minutos parado: passou do limite de 5
    assert sessao.expired()
    esperas: list[float] = []
    atraso = DelayPolicy(base_seconds=2, max_seconds=60,
                         sleeper=esperas.append)
    assert [atraso.register_failure() for _ in range(3)] == [2, 4, 8]
    atraso.register_success()
    assert atraso.failures == 0
    ok("bloqueio por inatividade (5 min) e atraso progressivo após erros "
       "(2s, 4s, 8s...) funcionam")

    # 8. Nada em texto puro no arquivo; permissão 0600.
    texto = COFRE_TESTE.read_text(encoding="utf-8")
    for segredo in RESPOSTAS_TESTE + [e["senha"] for e in ENTRADAS_TESTE]:
        assert segredo not in texto, f"segredo em texto puro no arquivo: {segredo}"
    if os.name == "posix":
        modo = stat.S_IMODE(COFRE_TESTE.stat().st_mode)
        assert modo == 0o600, oct(modo)
        ok("arquivo do cofre sem respostas/senhas em texto puro, permissão 0600")
    else:
        ok("arquivo do cofre sem respostas/senhas em texto puro")

    print("\nTudo certo: o cofre abriu, fechou, errou sem revelar, "
          "normalizou, editou, buscou, gerou senha e bloqueou por timeout.")
    print(f"\nPara brincar na mão (só com estes dados fictícios):")
    print(f"  .venv/bin/python main.py --cofre {COFRE_TESTE.name}")
    print("Perguntas e respostas de teste (públicas, descartáveis):")
    for pergunta, resposta in zip(PERGUNTAS_TESTE, RESPOSTAS_TESTE):
        print(f"  {pergunta}\n    -> {resposta}")
    print("\nLembrete: comece com dados de teste, migre senhas reais "
          "aos poucos e mantenha backup do cofre cifrado, Patrão.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
