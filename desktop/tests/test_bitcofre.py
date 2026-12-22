"""Testes do BitCofre LABS — SOMENTE dados fictícios.

Rodar (sem instalar nada, biblioteca padrão):
    python3 -m unittest discover -s tests -v

Os testes de criptografia de verdade (criar/abrir cofre) só rodam se
argon2-cffi e cryptography estiverem instalados; sem eles, são
pulados com aviso claro — nunca fingidos.
"""

import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bitcofre import crypto, generator, prefs as prefs_mod, theme as theme_mod
from bitcofre.session import DelayPolicy, Session
from bitcofre.vault import (
    GENERIC_OPEN_ERROR, VaultData, VaultExists, VaultOpenError,
    create_vault, open_vault, read_header,
)

CRYPTO_OK, CRYPTO_WHY = crypto.crypto_available()
# Parâmetros fracos SÓ para o teste rodar rápido; produção usa os padrões.
FAST_KDF = {"time_cost": 1, "memory_cost_kib": 8 * 1024, "parallelism": 1}

QUESTIONS = ["Qual o café fictício?", "Cidade inventada?", "Bicho de pelúcia?"]
ANSWERS = ["Café com Leite Fictício", "São Exemplo do Sul", "  Bolinha   Azul "]


class TestNormalization(unittest.TestCase):
    def test_maiusculas_acentos_espacos(self):
        self.assertEqual(crypto.normalize_answer("  São   PAULO "),
                         "sao paulo")
        self.assertEqual(crypto.normalize_answer("sao paulo"),
                         crypto.normalize_answer("SÃO  Paulo"))
        self.assertEqual(crypto.normalize_answer("Açaí"), "acai")

    def test_combinacao_sem_ambiguidade(self):
        self.assertNotEqual(crypto.combine_answers(["ab", "c", "d"]),
                            crypto.combine_answers(["a", "bc", "d"]))

    def test_invisiveis_de_terminal_e_colagem_nao_importam(self):
        # Relato real do Patrão (2026-12-19): digitar "azul de mentira"
        # e repetir dava "não conferem". Caracteres invisíveis que um
        # terminal/colagem pode entregar não podem mudar a resposta.
        base = crypto.normalize_answer("azul de mentira")
        variantes = [
            "azul de mentirx\x08a",      # Backspace ^H não reconhecido
            "azul de mentirx\x7fa",      # DEL literal idem
            "azul de mentira\x1b[D",     # seta esquerda no fim
            "\x1b[Hazul de mentira",     # Home no começo
            "azul de\u200b mentira",     # zero-width colado
            "\ufeffazul de mentira",     # BOM colado
            "azul\xa0de mentira",        # espaço inquebrável colado
        ]
        for variante in variantes:
            self.assertEqual(crypto.normalize_answer(variante), base,
                             repr(variante))
        self.assertEqual(crypto.clean_typed_secret("abc\x08\x08d"), "ad")
        self.assertEqual(crypto.clean_typed_secret("\x08\x7fabc"), "abc")

    def test_exige_tres_respostas_nao_vazias(self):
        with self.assertRaises(ValueError):
            crypto.combine_answers(["só", "duas"])
        with self.assertRaises(ValueError):
            crypto.combine_answers(["a", "  ", "c"])


class TestGenerator(unittest.TestCase):
    def test_comprimento_e_classes(self):
        for _ in range(20):
            senha = generator.generate(length=24)
            self.assertEqual(len(senha), 24)
            self.assertTrue(any(c.isupper() for c in senha))
            self.assertTrue(any(c.islower() for c in senha))
            self.assertTrue(any(c.isdigit() for c in senha))
            self.assertTrue(any(not c.isalnum() for c in senha))

    def test_evitar_ambiguos(self):
        for _ in range(20):
            senha = generator.generate(length=32, evitar_ambiguos=True)
            self.assertFalse(set(senha) & generator.AMBIGUOS)

    def test_so_digitos(self):
        senha = generator.generate(length=12, maiusculas=False,
                                   minusculas=False, simbolos=False)
        self.assertTrue(senha.isdigit())

    def test_invalido(self):
        with self.assertRaises(ValueError):
            generator.generate(length=4)
        with self.assertRaises(ValueError):
            generator.generate(maiusculas=False, minusculas=False,
                               digitos=False, simbolos=False)


class TestPrefs(unittest.TestCase):
    def test_padrao_icone_chave_bit(self):
        p = prefs_mod.default_prefs()
        self.assertEqual(p["aparencia"]["icone"], "chave-bit")
        self.assertTrue(p["aparencia"]["banner_ao_abrir"])

    def test_salvar_e_carregar_sem_segredos(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "preferencias.json"
            p = prefs_mod.default_prefs()
            p["aparencia"]["icone"] = "terminal-seguro"
            prefs_mod.save_prefs(path, p)
            loaded = prefs_mod.load_prefs(path)
            self.assertEqual(loaded["aparencia"]["icone"], "terminal-seguro")
            raw = path.read_text(encoding="utf-8").lower()
            for forbidden in ("senha", "resposta", "password", "segredo"):
                self.assertNotIn(forbidden, raw)

    def test_recusa_chave_de_segredo(self):
        p = prefs_mod.default_prefs()
        p["senha_mestra"] = "ficticia"
        with self.assertRaises(prefs_mod.PrefsError):
            prefs_mod.validate(p)

    def test_valores_invalidos_voltam_ao_padrao(self):
        p = prefs_mod.validate({"aparencia": {"icone": "inexistente",
                                              "tema": "roxo"},
                                "gerador": {"comprimento": 9999},
                                "cofre_local": {"arquivo": "../fuga.json"}})
        self.assertEqual(p["aparencia"]["icone"], "chave-bit")
        self.assertEqual(p["aparencia"]["tema"], "grafite")
        self.assertEqual(p["gerador"]["comprimento"], 128)
        self.assertEqual(p["cofre_local"]["arquivo"], "cofre.bitcofre.json")


class TestTheme(unittest.TestCase):
    def test_tres_icones_distintos_e_ascii(self):
        self.assertEqual(set(theme_mod.ICONS),
                         {"cadeado-pixel", "chave-bit", "terminal-seguro"})
        for icon_id in theme_mod.ICONS:
            uni = theme_mod.icon_lines(icon_id, unicode_ok=True)
            asc = theme_mod.icon_lines(icon_id, unicode_ok=False)
            self.assertTrue(uni and asc)
            self.assertTrue(all(ord(c) < 128 for line in asc for c in line))

    def test_no_color_sem_ansi(self):
        t = theme_mod.Theme(cores="sempre", environ={"NO_COLOR": "1"})
        self.assertFalse(t.color)
        banner = theme_mod.banner(t, "chave-bit", version="teste")
        self.assertNotIn("\033[", banner)
        self.assertIn("BITCOFRE LABS", banner)

    def test_truecolor_usa_paleta(self):
        t = theme_mod.Theme(cores="sempre", environ={})
        painted = t.ok("x")
        r, g, b = theme_mod.PALETTE["verde_bit"]
        self.assertIn(f"38;2;{r};{g};{b}", painted)
        self.assertEqual(theme_mod.PALETTE["grafite"], (0x1E, 0x24, 0x30))
        self.assertEqual(theme_mod.PALETTE["ambar_cafe"], (0xF2, 0xB7, 0x05))
        self.assertEqual(theme_mod.PALETTE["off_white"], (0xF7, 0xF3, 0xE9))

    def test_sem_tty_sem_cor_no_auto(self):
        fake = io.StringIO()  # isatty() == False
        t = theme_mod.Theme(cores="auto", stream=fake,
                            environ={"COLORTERM": "truecolor", "TERM": "xterm"})
        self.assertFalse(t.color)


class TestDelayAndSession(unittest.TestCase):
    def test_atraso_progressivo_com_teto(self):
        slept = []
        policy = DelayPolicy(base_seconds=2, max_seconds=10,
                             sleeper=slept.append)
        delays = [policy.register_failure() for _ in range(5)]
        self.assertEqual(delays, [2, 4, 8, 10, 10])
        self.assertEqual(slept, delays)
        policy.register_success()
        self.assertEqual(policy.register_failure(), 2)

    def test_timeout_de_sessao(self):
        now = [1000.0]
        session = Session(timeout_minutes=5, clock=lambda: now[0])
        session.unlock()
        now[0] += 4 * 60
        self.assertFalse(session.expired())
        session.touch()
        now[0] += 5 * 60
        self.assertTrue(session.expired())
        sem_timeout = Session(timeout_minutes=0, clock=lambda: now[0])
        sem_timeout.unlock()
        now[0] += 10 ** 6
        self.assertFalse(sem_timeout.expired())


class TestEntriesCrud(unittest.TestCase):
    def test_crud_ficticio(self):
        data = VaultData()
        a = data.add("Banco Fictício", "patrao.teste", "senha-ficticia-1",
                     "https://exemplo.invalid", "conta de mentirinha",
                     pin="123456-ficticio")
        b = data.add("E-mail Fictício", "teste@exemplo.invalid", "outra-ficticia")
        self.assertEqual(len(data.entries), 2)
        self.assertEqual(data.get(a["id"])["titulo"], "Banco Fictício")
        data.update(a["id"], usuario="patrao.teste2")
        self.assertEqual(data.get(a["id"])["usuario"], "patrao.teste2")
        self.assertEqual([e["id"] for e in data.search("banco")], [a["id"]])
        self.assertEqual([e["id"] for e in data.search("EXEMPLO")],
                         [a["id"], b["id"]])
        self.assertEqual(data.get(a["id"])["pin"], "123456-ficticio")
        self.assertEqual(data.search("123456"), [])  # PIN fora da busca
        data.update(a["id"], pin="654321-ficticio")
        self.assertEqual(data.get(a["id"])["pin"], "654321-ficticio")
        data.delete(b["id"])
        self.assertIsNone(data.get(b["id"]))
        with self.assertRaises(Exception):
            data.add("   ")


@unittest.skipUnless(CRYPTO_OK, f"criptografia indisponível: {CRYPTO_WHY}")
class TestVaultCrypto(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "cofre.bitcofre.json"

    def tearDown(self):
        self.tmp.cleanup()

    def _create(self):
        vault = create_vault(self.path, QUESTIONS, ANSWERS, kdf_params=FAST_KDF)
        vault.data.add("Banco Fictício", "patrao.teste", "senha-ficticia-123",
                       "https://exemplo.invalid", "nota fictícia",
                       pin="987654-ficticio")
        vault.save()
        vault.lock()
        return vault

    def test_criar_e_abrir_com_tres_respostas(self):
        self._create()
        vault = open_vault(self.path, ANSWERS)
        self.assertEqual(len(vault.data.entries), 1)
        self.assertEqual(vault.data.entries[0]["senha"], "senha-ficticia-123")
        self.assertEqual(vault.data.entries[0]["pin"], "987654-ficticio")
        vault.lock()

    def test_abrir_com_normalizacao(self):
        self._create()
        variantes = ["cafe com leite ficticio", "SAO   exemplo do sul",
                     "bolinha azul"]
        vault = open_vault(self.path, variantes)
        self.assertEqual(len(vault.data.entries), 1)
        vault.lock()

    def test_erro_nao_revela_qual_resposta(self):
        self._create()
        mensagens = []
        for pos in range(3):
            erradas = list(ANSWERS)
            erradas[pos] = "resposta errada fictícia"
            with self.assertRaises(VaultOpenError) as ctx:
                open_vault(self.path, erradas)
            mensagens.append(str(ctx.exception))
        self.assertEqual(mensagens, [GENERIC_OPEN_ERROR] * 3)

    def test_nao_sobrescreve_cofre_existente(self):
        self._create()
        before = self.path.read_bytes()
        with self.assertRaises(VaultExists):
            create_vault(self.path, QUESTIONS, ANSWERS, kdf_params=FAST_KDF)
        self.assertEqual(self.path.read_bytes(), before)

    def test_arquivo_sem_texto_puro(self):
        self._create()
        raw = self.path.read_text(encoding="utf-8")
        for segredo in ("senha-ficticia-123", "987654-ficticio", "patrao.teste",
                        "Café com Leite", "cafe com leite ficticio",
                        "Bolinha", "nota fictícia"):
            self.assertNotIn(segredo, raw)
        header = read_header(self.path)
        self.assertEqual(header["perguntas"], QUESTIONS)  # visíveis, por desenho
        self.assertEqual(header["kdf"]["nome"], "argon2id")
        self.assertEqual(header["cifra"]["nome"], "AES-256-GCM")
        self.assertIn("salt_b64", header["kdf"])
        self.assertIn("nonce_b64", header["cifra"])

    def test_crud_persistido_e_adulteracao(self):
        self._create()
        vault = open_vault(self.path, ANSWERS)
        entry = vault.data.add("Loja Fictícia", "comprador.teste", "abc-ficticia")
        vault.data.update(entry["id"], notas="atualizada")
        vault.save()
        vault.lock()
        vault = open_vault(self.path, ANSWERS)
        titulos = [e["titulo"] for e in vault.data.entries]
        self.assertEqual(titulos, ["Banco Fictício", "Loja Fictícia"])
        vault.data.delete(entry["id"])
        vault.save()
        vault.lock()
        # Adulterar o ciphertext: abertura falha com a mensagem genérica.
        doc = json.loads(self.path.read_text(encoding="utf-8"))
        doc["ciphertext_b64"] = ("A" if doc["ciphertext_b64"][0] != "A" else "B") \
            + doc["ciphertext_b64"][1:]
        self.path.write_text(json.dumps(doc), encoding="utf-8")
        with self.assertRaises(VaultOpenError) as ctx:
            open_vault(self.path, ANSWERS)
        self.assertEqual(str(ctx.exception), GENERIC_OPEN_ERROR)


class TestMigracaoPin(unittest.TestCase):
    def test_cofre_antigo_sem_pin_abre_e_migra(self):
        antigo = json.dumps({"entradas": [{
            "id": "antiga-ficticia", "titulo": "Antiga", "usuario": "u",
            "senha": "senha-antiga-ficticia", "url": "", "notas": "n",
            "criado_em": "2026-12-19T00:00:00-03:00",
            "atualizado_em": "2026-12-19T00:00:00-03:00"}]}).encode()
        data = VaultData.from_plaintext(antigo)
        self.assertEqual(data.entries[0]["pin"], "")
        self.assertEqual(data.entries[0]["senha"], "senha-antiga-ficticia")
        self.assertIn('"pin": ""', data.to_plaintext().decode())


class TestCliSmoke(unittest.TestCase):
    def test_banner_e_sair_sem_cofre(self):
        from bitcofre.cli import App
        printed = []
        answers = iter(["0"])
        with tempfile.TemporaryDirectory() as tmp:
            app = App(data_dir=Path(tmp),
                      input_fn=lambda prompt="": next(answers),
                      secret_fn=lambda prompt="": "",
                      print_fn=lambda *a, **k: printed.append(" ".join(map(str, a))))
            self.assertEqual(app.run(), 0)
        text = "\n".join(printed)
        self.assertIn("BITCOFRE LABS", text)
        self.assertIn("dados fictícios", text)
        self.assertIn("Criar o cofre", text)

    def test_configuracoes_cancelar_nao_salva(self):
        from bitcofre.cli import App
        printed = []
        # Configurações -> Aparência -> ícone 1 -> Enter -> Cancelar -> Sair
        answers = iter(["2", "1", "1", "1", "", "c", "0"])
        with tempfile.TemporaryDirectory() as tmp:
            app = App(data_dir=Path(tmp),
                      input_fn=lambda prompt="": next(answers),
                      secret_fn=lambda prompt="": "",
                      print_fn=lambda *a, **k: printed.append(" ".join(map(str, a))))
            self.assertEqual(app.run(), 0)
            self.assertFalse((Path(tmp) / "preferencias.json").exists())
            self.assertEqual(app.prefs["aparencia"]["icone"], "chave-bit")
        self.assertIn("Cadeado Pixel Clássico", "\n".join(printed))
        self.assertIn("Terminal Seguro", "\n".join(printed))


@unittest.skipUnless(CRYPTO_OK, f"criptografia indisponível: {CRYPTO_WHY}")
@unittest.skipUnless(CRYPTO_OK, f"criptografia indisponível: {CRYPTO_WHY}")
class TestCliPinBackup(unittest.TestCase):
    def test_cli_pin_mascarado_e_backup(self):
        from bitcofre.cli import App
        printed = []
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            vault_path = tmp / "cofre.bitcofre.json"
            vault = create_vault(vault_path, QUESTIONS, ANSWERS,
                                 kdf_params=FAST_KDF)
            # Adicionar: título/usuário/url/notas + senha/PIN mascarados.
            inputs = iter(["Banco CLI", "usuario.cli",
                           "https://exemplo.invalid", "nota", "1", "n", "n"])
            secrets = iter(["senha-cli-ficticia", "135790-ficticio"])
            app = App(data_dir=tmp, vault_path=vault_path,
                      input_fn=lambda prompt="": next(inputs),
                      secret_fn=lambda prompt="": next(secrets),
                      print_fn=lambda *a, **k: printed.append(
                          " ".join(map(str, a))))
            app.vault = vault
            app.add_entry()
            app.view_entry()  # recusa mostrar senha e PIN
            texto = "\n".join(printed)
            self.assertIn("PIN    : ********", texto)
            self.assertNotIn("135790-ficticio", texto)
            self.assertEqual(app.vault.data.entries[0]["pin"],
                             "135790-ficticio")
            # Exportar pela CLI para pasta; restaurar errado não toca.
            pasta = tmp / "drive"
            pasta.mkdir()
            app.input = lambda prompt="": str(pasta)
            app.export_backup_flow()
            backup = pasta / "bitcofre-backup.bitcofre.json"
            self.assertTrue(backup.exists())
            antes = vault_path.read_bytes()
            entradas = iter([str(backup), "s"])
            app.input = lambda prompt="": next(entradas)
            segredos = iter([ANSWERS[0], "errada", ANSWERS[2]])
            app.secret = lambda prompt="": next(segredos)
            app.delay.base = app.delay.max = 0
            app.restore_backup_flow()
            self.assertEqual(vault_path.read_bytes(), antes)
            app.lock_vault()


class TestCreateFlowInteractive(unittest.TestCase):
    """Fluxo de criação como o Patrão fez: frase com espaços digitada
    e repetida em campo mascarado (getpass simulado fielmente)."""

    def _app(self, tmp, inputs, secrets, printed):
        from bitcofre.cli import App
        input_iter, secret_iter = iter(inputs), iter(secrets)
        return App(data_dir=Path(tmp),
                   input_fn=lambda prompt="": next(input_iter),
                   secret_fn=lambda prompt="": next(secret_iter),
                   print_fn=lambda *a, **k: printed.append(
                       " ".join(map(str, a))))

    def test_criar_com_frase_e_invisiveis_confere(self):
        printed = []
        inputs = ["s",
                  "Qual é a cor fictícia do café de mentira?",
                  "Qual é o nome do robô imaginário de teste?",
                  "Qual é a palavra mágica descartável de teste?"]
        secrets = ["azul de mentira", "azul de mentirx\x08a\x1b[D",
                   "robo ze teste", "Robô  Zé\u200b Teste",
                   "abracadabra-teste", "ABRACADABRA-TESTE"]
        with tempfile.TemporaryDirectory() as tmp:
            app = self._app(tmp, inputs, secrets, printed)
            app.create_flow()
            self.assertIsNotNone(app.vault)
            self.assertTrue(app.vault_path.exists())
            app.lock_vault()
            # E abre com a digitação limpa, sem invisíveis.
            vault = open_vault(app.vault_path,
                               ["azul de mentira", "robo ze teste",
                                "abracadabra-teste"])
            vault.lock()
        text = "\n".join(printed)
        self.assertIn("(15 caracteres recebidos", text)
        self.assertNotIn("não conferem", text)

    def test_nao_conferem_mostra_tamanhos(self):
        printed = []
        inputs = ["s", "Pergunta fictícia um?", "Pergunta fictícia dois?",
                  "Pergunta fictícia três?"]
        secrets = ["azul de mentira", "azul de mentir",    # erra: 15 x 14
                   "azul de mentira", "azul de mentira",
                   "robo ze teste", "robo ze teste",
                   "abracadabra-teste", "abracadabra-teste"]
        with tempfile.TemporaryDirectory() as tmp:
            app = self._app(tmp, inputs, secrets, printed)
            app.create_flow()
            self.assertIsNotNone(app.vault)
            app.lock_vault()
        text = "\n".join(printed)
        self.assertIn("não conferem (primeira: 15 caracteres; "
                      "repetição: 14)", text)


if __name__ == "__main__":
    unittest.main()
