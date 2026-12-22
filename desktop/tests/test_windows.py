"""Testes da versão Windows (lógica testável daqui, sem Windows).

Cobrem: pasta de dados em %APPDATA%\\BitCofreLABS (Linux
inalterado), recursos quando congelado pelo PyInstaller,
dependências no Windows/congelado, o instalador tudo-em-um
conferido por dentro (Python oficial, atalho falso da Microsoft
Store recusado, dependências fixadas, .exe arquivo único com
ícone, atalhos Área de Trabalho + Menu Iniciar > Particular,
desinstalador preservando o cofre), o manual Windows para leigos
e a compatibilidade do formato (cofre/backup fictícios criados
aqui abrem pelo mesmo código que vai no .exe).

O .exe só nasce num PC Windows e ainda não foi testado num
Windows real: nada aqui finge o contrário.

Rodar: .venv/bin/python -m unittest tests.test_windows -v
"""
import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bitcofre import crypto, dependencias, plataforma  # noqa: E402
from bitcofre.vault import (  # noqa: E402
    BACKUP_FILENAME, GENERIC_RESTORE_ERROR, VaultOpenError,
    create_vault, export_backup_file, open_vault, restore_backup,
)

RAIZ = Path(__file__).resolve().parent.parent
CRYPTO_OK, _ = crypto.crypto_available()
# Parâmetros fracos SÓ para o teste rodar rápido.
FAST_KDF = {"time_cost": 1, "memory_cost_kib": 8 * 1024, "parallelism": 1}
PERGUNTAS = ["Café fictício?", "Cidade inventada?", "Bicho de pelúcia?"]
RESPOSTAS = ["café com leite fictício", "são exemplo do sul", "bolinha azul"]


def ler(caminho: Path) -> str:
    return caminho.read_text(encoding="utf-8", errors="replace")


class TestePastaDeDados(unittest.TestCase):
    def test_windows_appdata(self):
        pasta = plataforma.pasta_dados_padrao(
            {"APPDATA": r"C:\Users\Teste\AppData\Roaming"}, "win32")
        self.assertTrue(
            str(pasta).replace("\\", "/").endswith(
                "AppData/Roaming/BitCofreLABS"), pasta)

    def test_windows_sem_appdata(self):
        pasta = plataforma.pasta_dados_padrao(
            {}, "win32", casa=Path("/casa"))
        self.assertEqual(
            pasta, Path("/casa/AppData/Roaming/BitCofreLABS"))

    def test_linux_inalterado(self):
        pasta = plataforma.pasta_dados_padrao({}, "linux",
                                              casa=Path("/casa"))
        self.assertEqual(pasta, Path("/casa/.local/share/bitcofre-labs"))
        pasta = plataforma.pasta_dados_padrao(
            {"XDG_DATA_HOME": "/xdg"}, "linux")
        self.assertEqual(pasta, Path("/xdg/bitcofre-labs"))

    def test_bitcofre_home_vence_nas_duas(self):
        for sistema in ("win32", "linux"):
            pasta = plataforma.pasta_dados_padrao(
                {"BITCOFRE_HOME": "/tmp/cofre-teste",
                 "APPDATA": r"C:\Roaming"}, sistema)
            self.assertEqual(pasta, Path("/tmp/cofre-teste"))

    def test_cli_usa_a_mesma_pasta(self):
        from bitcofre.cli import default_data_dir
        with mock.patch.dict(os.environ,
                             {"BITCOFRE_HOME": "/tmp/cofre-teste"}):
            self.assertEqual(default_data_dir(), Path("/tmp/cofre-teste"))


class TesteRecursosCongelado(unittest.TestCase):
    def test_fontes_assets_ao_lado_do_pacote(self):
        self.assertEqual(plataforma.pasta_assets(), RAIZ / "assets")
        self.assertTrue((plataforma.pasta_assets()
                         / "bitcofre-labs.png").exists())

    def test_congelado_usa_meipass(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(sys, "frozen", True, create=True), \
                    mock.patch.object(sys, "_MEIPASS", tmp, create=True):
                self.assertTrue(plataforma.congelado())
                self.assertEqual(plataforma.pasta_recursos(), Path(tmp))
                self.assertEqual(plataforma.pasta_assets(),
                                 Path(tmp) / "assets")

    def test_gui_assets_congelado(self):
        # Sem abrir janela: só confere que a GUI procura os assets
        # pelo caminho da plataforma (MEIPASS quando congelado).
        texto = ler(RAIZ / "bitcofre" / "gui.py")
        self.assertIn("plataforma.pasta_assets()", texto)
        self.assertIn("plataforma.pasta_recursos()", texto)


class TesteDependenciasWindows(unittest.TestCase):
    def test_congelado_dispensa_verificacao(self):
        with mock.patch.object(plataforma, "congelado",
                               return_value=True):
            self.assertTrue(dependencias.garantir_dependencias(
                verificar_fn=lambda reqs=None: self.fail(
                    "não devia verificar no .exe")))

    def test_plano_windows_pip_do_usuario(self):
        problema = dependencias.Problema(
            dependencias.REQUISITOS[0], "ausente")
        with mock.patch.object(plataforma, "eh_windows",
                               return_value=True), \
                mock.patch.object(dependencias, "em_ambiente_virtual",
                                  return_value=False):
            plano = dependencias.plano_instalacao([problema])
        self.assertIsNotNone(plano.comando)
        self.assertIn("--user", plano.comando)
        self.assertNotIn("sudo", plano.comando)
        self.assertNotIn("apt", plano.comando)
        self.assertIn("INSTALAR-WINDOWS.bat", plano.manual)
        self.assertIn(r".venv\Scripts\pip", plano.manual)

    def test_instrucoes_linux_inalteradas(self):
        texto = dependencias._instrucoes_manuais([])
        self.assertIn(".venv/bin/pip", texto)


class TesteInstaladorWindows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.instalar = ler(RAIZ / "packaging" / "INSTALAR-WINDOWS.bat")
        cls.iniciar = ler(RAIZ / "packaging" / "INICIAR.bat")
        cls.desinstalar = ler(RAIZ / "packaging" / "DESINSTALAR.bat")
        cls.build = ler(RAIZ / "packaging" / "build-windows.bat")

    def test_bats_crlf_e_ascii(self):
        for nome in ("INSTALAR-WINDOWS.bat", "INICIAR.bat",
                     "DESINSTALAR.bat", "build-windows.bat"):
            dados = (RAIZ / "packaging" / nome).read_bytes()
            self.assertTrue(dados.isascii(), nome)
            self.assertIn(b"\r\n", dados, nome)
            self.assertNotIn(b"\n", dados.replace(b"\r\n", b""), nome)

    def test_python_oficial_e_store_recusada(self):
        for texto in (self.instalar, self.iniciar, self.build):
            self.assertIn("WindowsApps", texto)
            self.assertIn("sys.version_info >= (3,11)", texto)
        self.assertIn(
            "https://www.python.org/ftp/python/3.12.7/"
            "python-3.12.7-amd64.exe", self.instalar)
        self.assertIn("InstallAllUsers=0", self.instalar)
        self.assertIn("Include_pip=1", self.instalar)
        self.assertIn("PrependPath=1", self.instalar)

    def test_ambiente_isolado_e_dependencias_fixadas(self):
        self.assertIn(r"%LocalAppData%\BitCofreLABS-build\venv",
                      self.instalar)
        self.assertIn(r"-m venv", self.instalar)
        self.assertIn(r"packaging\requirements-windows.txt",
                      self.instalar)
        self.assertIn(r"packaging\requirements-windows.txt", self.build)

    def test_exe_arquivo_unico_com_icone_e_assets(self):
        for texto in (self.instalar, self.build):
            self.assertIn("--onefile", texto)
            self.assertIn("--windowed", texto)
            self.assertIn("--name BitCofreLABS", texto)
            self.assertIn(r"--icon packaging\icone.ico", texto)
            self.assertIn('--add-data "assets;assets"', texto)

    def test_instala_sem_administrador_e_atalhos(self):
        self.assertIn(r"%LocalAppData%\Programs\BitCofreLABS",
                      self.instalar)
        self.assertIn("GetFolderPath('Desktop')", self.instalar)
        self.assertIn("'Particular'", self.instalar)
        self.assertIn("BitCofre LABS.lnk", self.instalar)
        self.assertNotIn("runas", self.instalar.lower())

    def test_dados_preservados_e_smartscreen(self):
        self.assertIn(r"%%APPDATA%%\BitCofreLABS", self.instalar)
        self.assertIn("SmartScreen", self.instalar)
        self.assertIn("Executar assim mesmo", self.instalar)

    def test_desinstalador_preserva_cofre(self):
        self.assertIn(r"%LocalAppData%\Programs\BitCofreLABS",
                      self.desinstalar)
        self.assertIn(r"%%APPDATA%%\BitCofreLABS", self.desinstalar)
        self.assertIn("NAO e apagado", self.desinstalar)
        # Nunca apaga a pasta de dados:
        self.assertNotIn(r'rmdir /s /q "%APPDATA%', self.desinstalar)
        self.assertNotIn(r'rmdir /s /q "!APPDATA', self.desinstalar)

    def test_iniciar_alternativo(self):
        self.assertIn(r".venv\Scripts\python.exe", self.iniciar)
        self.assertIn("requirements.txt", self.iniciar)
        self.assertIn("INSTALAR-WINDOWS.bat", self.iniciar)

    def test_icone_ico_existe_e_tem_varios_tamanhos(self):
        icone = RAIZ / "packaging" / "icone.ico"
        self.assertTrue(icone.exists())
        dados = icone.read_bytes()
        self.assertEqual(dados[:4], b"\x00\x00\x01\x00")  # ICO
        quantidade = int.from_bytes(dados[4:6], "little")
        self.assertGreaterEqual(quantidade, 5)


class TesteDependenciasFixadas(unittest.TestCase):
    def _pins(self, caminho: Path) -> dict:
        pins = {}
        for linha in ler(caminho).splitlines():
            linha = linha.strip()
            if linha and not linha.startswith("#") and "==" in linha:
                nome, versao = linha.split("==", 1)
                pins[nome.strip().lower()] = versao.strip()
        return pins

    def test_criptografia_igual_ao_requirements(self):
        raiz = self._pins(RAIZ / "requirements.txt")
        windows = self._pins(
            RAIZ / "packaging" / "requirements-windows.txt")
        for nome in ("argon2-cffi", "cryptography",
                     "argon2-cffi-bindings", "cffi", "pycparser"):
            self.assertEqual(windows.get(nome), raiz.get(nome), nome)

    def test_tudo_fixado_no_windows(self):
        texto = ler(RAIZ / "packaging" / "requirements-windows.txt")
        for linha in texto.splitlines():
            linha = linha.strip()
            if linha and not linha.startswith("#"):
                self.assertIn("==", linha, linha)
        pins = self._pins(RAIZ / "packaging" / "requirements-windows.txt")
        self.assertIn("pyside6-essentials", pins)
        self.assertIn("pyinstaller", pins)


class TesteManualWindows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manual = ler(RAIZ / "MANUAL-WINDOWS.md")

    def test_conteudo_para_leigos(self):
        for trecho in ("INSTALAR-WINDOWS.bat", "SmartScreen",
                       "Mais informações", "Executar assim mesmo",
                       r"%APPDATA%\BitCofreLABS",
                       r"%LocalAppData%\Programs\BitCofreLABS",
                       "Menu Iniciar → Particular",
                       "bitcofre-backup.bitcofre.json",
                       "três perguntas", "PIN",
                       "☕ Conheça o canal Seu Bit",
                       "DESINSTALAR.bat", "INICIAR.bat"):
            self.assertIn(trecho, self.manual, trecho)

    def test_limite_honesto(self):
        self.assertIn("não foi testado num Windows real", self.manual)
        self.assertIn("nasce no seu Windows", self.manual)
        self.assertIn("sem auditoria externa", self.manual)
        self.assertIn("Não há recuperação", self.manual)
        self.assertIn("não faz login no Google", self.manual)

    def test_estrutura_para_indice_clicavel(self):
        # Mesmo formato do MANUAL.md: # título e ## seções, para o
        # gerador de PDF montar índice clicável e marcadores.
        self.assertTrue(self.manual.startswith("# BitCofre LABS"))
        self.assertGreaterEqual(self.manual.count("\n## "), 8)


@unittest.skipUnless(CRYPTO_OK, "criptografia indisponível")
class TesteFormatoCompativel(unittest.TestCase):
    """Mesmo formato nas duas plataformas, só dados fictícios."""

    def test_cofre_backup_e_restauracao(self):
        with tempfile.TemporaryDirectory() as tmp:
            dados = Path(tmp) / "BitCofreLABS"  # como %APPDATA%
            dados.mkdir()
            cofre = dados / "cofre.bitcofre.json"
            vault = create_vault(cofre, PERGUNTAS, RESPOSTAS,
                                 kdf_params=FAST_KDF)
            vault.data.add("Banco Fictício", usuario="teste",
                           senha="senha-ficticia-123", pin="9876")
            vault.save()
            vault.lock()

            destino = Path(tmp) / "drive-ficticio"
            destino.mkdir()
            backup = export_backup_file(cofre, destino, RESPOSTAS)
            self.assertEqual(backup.name, BACKUP_FILENAME)
            texto_backup = backup.read_text(encoding="utf-8")
            self.assertNotIn("senha-ficticia-123", texto_backup)
            self.assertNotIn("Banco Fictício", texto_backup)
            for resposta in RESPOSTAS:
                self.assertNotIn(resposta, texto_backup)

            # Restaurar com resposta errada: erro genérico e o
            # cofre atual fica byte a byte intacto.
            antes = cofre.read_bytes()
            with self.assertRaises(VaultOpenError) as ctx:
                restore_backup(backup, cofre,
                               ["errada", RESPOSTAS[1], RESPOSTAS[2]])
            self.assertEqual(str(ctx.exception), GENERIC_RESTORE_ERROR)
            self.assertEqual(cofre.read_bytes(), antes)

            # Restaurar certo num "outro computador" e abrir.
            outro = Path(tmp) / "outro-pc" / "cofre.bitcofre.json"
            outro.parent.mkdir()
            restore_backup(backup, outro, RESPOSTAS)
            aberto = open_vault(outro, RESPOSTAS)
            entradas = aberto.data.entries
            self.assertEqual(len(entradas), 1)
            self.assertEqual(entradas[0]["pin"], "9876")
            aberto.lock()


class TesteConteudoDoZip(unittest.TestCase):
    """O que irá ao zip de fontes: sem venv, cofre ou segredo."""

    def test_copiar_fontes_limpo_e_com_windows(self):
        spec = importlib.util.spec_from_file_location(
            "gerar_pacotes", RAIZ / "packaging" / "gerar-pacotes.py")
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        with tempfile.TemporaryDirectory() as tmp:
            destino = Path(tmp) / "bitcofre-labs"
            modulo.copiar_fontes(destino)
            arquivos = [str(p.relative_to(destino))
                        for p in destino.rglob("*") if p.is_file()]
            for proibido in (".venv", "__pycache__", ".bitcofre.json",
                             "preferencias.json", ".exe", ".spec"):
                self.assertFalse(
                    any(proibido in a for a in arquivos),
                    f"{proibido} vazou para o zip: {arquivos}")
            for esperado in ("MANUAL-WINDOWS.md",
                             "packaging/INSTALAR-WINDOWS.bat",
                             "packaging/INICIAR.bat",
                             "packaging/DESINSTALAR.bat",
                             "packaging/build-windows.bat",
                             "packaging/icone.ico",
                             "packaging/requirements-windows.txt",
                             "bitcofre/plataforma.py",
                             "assets/bitcofre-labs.png"):
                self.assertIn(esperado, arquivos)


    def test_zip_windows_em_tmp(self):
        # Gera o zip Windows SÓ numa pasta temporária (nunca em
        # pacotes/): instalador na raiz, sem venv/cofre/testes.
        import zipfile
        spec = importlib.util.spec_from_file_location(
            "gerar_pacotes_win", RAIZ / "packaging" / "gerar-pacotes.py")
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        with tempfile.TemporaryDirectory() as tmp:
            modulo.PACOTES = Path(tmp)
            destino = modulo.gerar_zip_windows()
            self.assertTrue(destino.name.startswith(
                "bitcofre_labs-Windows-"))
            with zipfile.ZipFile(destino) as z:
                nomes = z.namelist()
            for esperado in (
                    "BitCofreLABS-Windows/INSTALAR-WINDOWS.bat",
                    "BitCofreLABS-Windows/INICIAR.bat",
                    "BitCofreLABS-Windows/DESINSTALAR.bat",
                    "BitCofreLABS-Windows/MANUAL-WINDOWS.md",
                    "BitCofreLABS-Windows/packaging/icone.ico",
                    "BitCofreLABS-Windows/main.py"):
                self.assertIn(esperado, nomes)
            for proibido in (".venv", "__pycache__", ".bitcofre.json",
                             "preferencias.json", "/tests/", ".exe"):
                self.assertFalse(any(proibido in n for n in nomes),
                                 proibido)


if __name__ == "__main__":
    unittest.main()
