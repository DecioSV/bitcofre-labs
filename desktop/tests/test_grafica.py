"""Testes da versão gráfica e das novidades do núcleo — dados fictícios.

Rodar com o venv do projeto (PySide6 + criptografia):
    .venv/bin/python -m unittest discover -s tests -v

A interface é exercitada offscreen (QT_QPA_PLATFORM=offscreen):
primeira abertura pedindo as novas chaves, cofre de teste sem
confundir, desbloqueio, CRUD, gerador, bloqueio, troca de
perguntas, backup único, geometria dentro do monitor e
verificação de dependências. Sem PySide6, os testes gráficos são
pulados com aviso — nunca fingidos.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bitcofre import crypto, dependencias, geometria, prefs as prefs_mod
from bitcofre.vault import (
    BACKUP_FILENAME, GENERIC_RESTORE_ERROR, VaultOpenError, create_vault,
    open_vault, restore_backup,
)

CRYPTO_OK, CRYPTO_WHY = crypto.crypto_available()
try:
    from PySide6.QtWidgets import QApplication
    QT_OK = True
except ImportError:
    QT_OK = False

FAST_KDF = {"time_cost": 1, "memory_cost_kib": 8 * 1024, "parallelism": 1}
PERGUNTAS = ["Qual é a frase do café fictício?",
             "Cidade inventada do teste?",
             "Bicho de pelúcia imaginário?"]
RESPOSTAS = ["café com leite fictício", "São Exemplo do Sul", "Bolinha Azul"]
NOVAS_PERGUNTAS = ["Nova frase fictícia um?", "Nova frase fictícia dois?",
                   "Nova frase fictícia três?"]
NOVAS_RESPOSTAS = ["resposta nova um", "resposta nova dois",
                   "resposta nova três"]


@unittest.skipUnless(CRYPTO_OK, f"criptografia indisponível: {CRYPTO_WHY}")
class TestTrocaEBackup(unittest.TestCase):
    def test_trocar_perguntas_recifra_e_antigas_deixam_de_valer(self):
        with tempfile.TemporaryDirectory() as tmp:
            caminho = Path(tmp) / "cofre.bitcofre.json"
            cofre = create_vault(caminho, PERGUNTAS, RESPOSTAS,
                                 kdf_params=FAST_KDF)
            cofre.data.add("Banco Fictício", "patrao.teste",
                           "senha-ficticia-1")
            cofre.save()
            cofre.change_questions(NOVAS_PERGUNTAS, NOVAS_RESPOSTAS,
                                   kdf_params=FAST_KDF)
            cofre.lock()
            # Novas abrem, com a entrada intacta.
            aberto = open_vault(caminho, NOVAS_RESPOSTAS)
            self.assertEqual(aberto.questions, NOVAS_PERGUNTAS)
            self.assertEqual(aberto.data.entries[0]["titulo"],
                             "Banco Fictício")
            aberto.lock()
            # Antigas não abrem mais o arquivo principal…
            with self.assertRaises(Exception):
                open_vault(caminho, RESPOSTAS)
            # …mas a cópia .bak anterior ainda abre com as antigas.
            bak = caminho.with_suffix(caminho.suffix + ".bak")
            self.assertTrue(bak.exists())
            antigo = open_vault(bak, RESPOSTAS)
            antigo.lock()

    def test_backup_unico_restaurar_e_substituir(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            origem = tmp / "cofre.bitcofre.json"
            pasta_drive = tmp / "drive-local"
            pasta_drive.mkdir()
            cofre = create_vault(origem, PERGUNTAS, RESPOSTAS,
                                 kdf_params=FAST_KDF)
            cofre.data.add("Exemplo", "u", "segredo-ficticio",
                           pin="112233-ficticio")
            cofre.save()
            backup = cofre.export_backup(pasta_drive)
            self.assertEqual(backup, pasta_drive / BACKUP_FILENAME)
            self.assertEqual(oct(backup.stat().st_mode)[-3:], "600")
            bruto = backup.read_text(encoding="utf-8")
            for segredo in ("segredo-ficticio", "112233-ficticio",
                            RESPOSTAS[0]):
                self.assertNotIn(segredo, bruto)
            # Segunda exportação: só o mais recente, sem .bak antigo.
            (pasta_drive / (BACKUP_FILENAME + ".bak")).write_text("velho")
            cofre.data.add("Mais recente", "u2", "outro-ficticio")
            cofre.save()
            cofre.export_backup(pasta_drive)
            cofre.lock()
            self.assertEqual(
                sorted(x.name for x in pasta_drive.iterdir()),
                [BACKUP_FILENAME])
            destino = tmp / "outra" / "cofre.bitcofre.json"
            restore_backup(backup, destino, RESPOSTAS)
            aberto = open_vault(destino, RESPOSTAS)
            self.assertEqual([e["titulo"] for e in aberto.data.entries],
                             ["Exemplo", "Mais recente"])
            self.assertEqual(aberto.data.entries[0]["pin"],
                             "112233-ficticio")
            aberto.lock()

    def test_restaurar_errado_ou_corrompido_nao_toca_atual(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            origem = tmp / "origem.bitcofre.json"
            cofre = create_vault(origem, PERGUNTAS, RESPOSTAS,
                                 kdf_params=FAST_KDF)
            cofre.data.add("Backup", "u", "segredo-ficticio")
            cofre.save()
            backup = cofre.export_backup(tmp / BACKUP_FILENAME)
            cofre.lock()
            atual = tmp / "atual.bitcofre.json"
            outro = create_vault(atual, PERGUNTAS,
                                 ["atual um", "atual dois", "atual três"],
                                 kdf_params=FAST_KDF)
            outro.data.add("Atual", "u", "atual-ficticio")
            outro.save()
            outro.lock()
            antes = atual.read_bytes()
            for respostas in ([RESPOSTAS[0], "errada", RESPOSTAS[2]],
                              ["errada", RESPOSTAS[1], RESPOSTAS[2]]):
                with self.assertRaises(VaultOpenError) as ctx:
                    restore_backup(backup, atual, respostas)
                self.assertEqual(str(ctx.exception), GENERIC_RESTORE_ERROR)
                self.assertEqual(atual.read_bytes(), antes)
            # Backup corrompido: mesma recusa genérica, atual intacto.
            import json
            doc = json.loads(backup.read_text(encoding="utf-8"))
            cifra = doc["cofre"]["ciphertext_b64"]
            doc["cofre"]["ciphertext_b64"] = (
                "A" if cifra[0] != "A" else "B") + cifra[1:]
            corrompido = tmp / "corrompido.bitcofre.json"
            corrompido.write_text(json.dumps(doc), encoding="utf-8")
            with self.assertRaises(VaultOpenError) as ctx:
                restore_backup(corrompido, atual, RESPOSTAS)
            self.assertEqual(str(ctx.exception), GENERIC_RESTORE_ERROR)
            self.assertEqual(atual.read_bytes(), antes)
            # E o atual continua abrindo com as respostas dele.
            aberto = open_vault(atual, ["atual um", "atual dois",
                                        "atual três"])
            self.assertEqual(aberto.data.entries[0]["titulo"], "Atual")
            aberto.lock()


class TestGeometria(unittest.TestCase):
    def test_abre_dentro_do_monitor_em_varias_resolucoes(self):
        for area in ((0, 0, 1920, 1080), (0, 0, 1366, 768),
                     (0, 0, 1280, 720), (0, 0, 1024, 600),
                     (0, 0, 800, 600)):
            x, y, largura, altura = geometria.tamanho_inicial(area)
            self.assertGreaterEqual(x, area[0])
            self.assertGreaterEqual(y, area[1])
            self.assertLessEqual(x + largura, area[0] + area[2])
            self.assertLessEqual(y + altura, area[1] + area[3])

    def test_geometria_salva_fora_da_tela_e_corrigida(self):
        area = (0, 0, 1366, 768)
        for salva in ((5000, 5000, 900, 700), (-300, -200, 2000, 1500),
                      (100, 100, 0, 0), None):
            x, y, largura, altura = geometria.geometria_restaurada(
                salva, area)
            self.assertGreaterEqual(x, 0)
            self.assertGreaterEqual(y, 0)
            self.assertLessEqual(x + largura, 1366)
            self.assertLessEqual(y + altura, 768)


class TestDependencias(unittest.TestCase):
    def test_versao_atende(self):
        self.assertTrue(dependencias.versao_atende("6.12.1", ">=6.5"))
        self.assertFalse(dependencias.versao_atende("6.4.0", ">=6.5"))
        self.assertTrue(dependencias.versao_atende("25.1.0", ""))

    def test_verificar_com_tudo_presente(self):
        problemas = dependencias.verificar(
            versao_fn=lambda req: "99.0")
        # Importação de verdade pode faltar neste ambiente de teste;
        # o que não pode é acusar ausência/versão com tudo presente.
        self.assertTrue(all(p.tipo == "erro_importacao"
                            for p in problemas))

    def test_plano_nunca_pip_com_sudo(self):
        problema = dependencias.Problema(
            dependencias.REQUISITOS[0], "ausente")
        plano = dependencias.plano_instalacao([problema])
        if plano.comando:
            self.assertNotIn("pip", " ".join(plano.comando[:2])
                             if plano.comando[0] == "sudo" else "")
            if plano.comando[0] == "sudo":
                self.assertEqual(plano.comando[1], "apt")

    def test_garantir_recusa_nao_instala(self):
        problema = dependencias.Problema(
            dependencias.REQUISITOS[0], "ausente")
        chamadas = []
        resultado = dependencias.garantir_dependencias(
            verificar_fn=lambda reqs=None: [problema],
            perguntar_fn=lambda msg: False,
            executar_fn=lambda cmd: chamadas.append(cmd) or 0,
            imprimir=lambda *a: None)
        self.assertFalse(resultado)
        self.assertEqual(chamadas, [])


class TestPrefsJanela(unittest.TestCase):
    def test_janela_e_sessao_grafica_sem_segredos(self):
        with tempfile.TemporaryDirectory() as tmp:
            caminho = Path(tmp) / "preferencias.json"
            p = prefs_mod.default_prefs()
            p["janela"].update({"largura": 900, "altura": 650,
                                "x": 10, "y": 20, "maximizada": True})
            prefs_mod.save_prefs(caminho, p)
            carregado = prefs_mod.load_prefs(caminho)
            self.assertEqual(carregado["janela"]["largura"], 900)
            self.assertTrue(carregado["janela"]["maximizada"])
            self.assertEqual(
                carregado["seguranca_sessao"]
                ["limpar_area_transferencia_segundos"], 20)
            bruto = caminho.read_text(encoding="utf-8").lower()
            for proibido in ("senha", "resposta", "password", "segredo"):
                self.assertNotIn(proibido, bruto)


@unittest.skipUnless(QT_OK and CRYPTO_OK,
                     "PySide6/criptografia indisponíveis neste ambiente")
class TestGraficaOffscreen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _janela(self, tmp, **kwargs):
        from bitcofre.gui import JanelaPrincipal
        janela = JanelaPrincipal(data_dir=Path(tmp),
                                 kdf_params=FAST_KDF, **kwargs)
        janela.delay.base = 0  # sem espera real nos testes
        janela.delay.max = 0
        return janela

    def test_primeira_abertura_pede_as_novas_chaves(self):
        with tempfile.TemporaryDirectory() as tmp:
            janela = self._janela(tmp)
            self.assertEqual(janela.pagina_atual, "criar")
            from PySide6.QtWidgets import QLabel
            textos = [r.text() for r in janela.findChildren(QLabel)]
            self.assertTrue(any("novas chaves" in t for t in textos))
            ok, _ = janela.criar_cofre(PERGUNTAS, RESPOSTAS)
            self.assertTrue(ok)
            self.assertEqual(janela.pagina_atual, "cofre")
            janela.bloquear()
            self.assertEqual(janela.pagina_atual, "desbloquear")
            # Erro genérico, sem revelar qual resposta errou.
            ok, mensagem = janela.desbloquear(
                [RESPOSTAS[0], "errada fictícia", RESPOSTAS[2]])
            self.assertFalse(ok)
            self.assertIn("Confira as três respostas", mensagem)
            janela._espera_desbloqueio = 0
            ok, _ = janela.desbloquear(
                ["CAFE COM LEITE FICTICIO", "sao exemplo do sul",
                 "bolinha   azul"])
            self.assertTrue(ok)
            janela.close()

    def test_convite_canal_so_abre_no_clique(self):
        from unittest.mock import patch
        from bitcofre import gui as gui_mod
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(gui_mod.QDesktopServices, "openUrl",
                              return_value=True) as abrir:
                janela = self._janela(tmp)
                # Criar/mostrar a janela não acessa a rede nem abre nada.
                abrir.assert_not_called()
                self.assertEqual(janela.convite_canal.text(),
                                 "☕ Conheça o canal Seu Bit")
                janela.convite_canal.click()
                abrir.assert_called_once()
                url = abrir.call_args.args[0]
                self.assertEqual(
                    url.toString(),
                    "https://www.youtube.com/@SeuBit-DSV")
                janela.close()

    def test_botao_sobre_visivel_abre_dialogo(self):
        from unittest.mock import patch
        from PySide6.QtCore import QTimer
        from bitcofre import gui as gui_mod
        esperado = (
            "BitCofre LABS\n\n"
            "Versão 2026-12-21e\n\n"
            "Cofre local de senhas e PINs do Seu Bit LABS.\n"
            "Suas senhas ficam cifradas no seu aparelho e o backup "
            "também sai cifrado. Para restaurar, só as três "
            "respostas abrem.\n\n"
            "Créditos\n"
            "Produção: Seu Bit LABS\n"
            "Idealização e execução: Décio Soares\n"
            "Ferramentas usadas: Inkscape; Gimp; Python e; IA.\n\n"
            "☕ Conheça o canal Seu Bit\n"
            "youtube.com/@SeuBit-DSV\n\n"
            "Sem prazo, sem pressão, só café e confusão.\n\n"
            "Aviso: em razão de se tratar de uma criação "
            "particular, este programa ainda não passou por "
            "auditoria externa independente. Teste primeiro com "
            "dados fictícios e migre suas senhas reais aos poucos, "
            "mantendo o backup cifrado em lugar seguro.")
        self.assertEqual(gui_mod.TEXTO_SOBRE, esperado)
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(gui_mod.QDesktopServices, "openUrl",
                              return_value=True) as abrir:
                janela = self._janela(tmp)
                # Janela estreita (mínimo): botão visível, inteiro,
                # sem corte nem espremer, e sem abrir rede.
                janela.resize(520, 420)
                janela.show()
                self.assertEqual(janela.botao_sobre.text(), "Sobre")
                self.assertTrue(janela.botao_sobre.isVisible())
                self.assertGreaterEqual(
                    janela.botao_sobre.width(),
                    janela.botao_sobre.sizeHint().width())
                canto = janela.botao_sobre.mapTo(
                    janela, janela.botao_sobre.rect().bottomRight())
                self.assertLessEqual(canto.x(), janela.width())
                self.assertLessEqual(canto.y(), janela.height())
                abrir.assert_not_called()

                def conferir_e_fechar():
                    dialogo = janela._dialogo_sobre
                    texto = "\n\n".join(
                        e.text()
                        for e in dialogo.conteudo.elementos_sobre)
                    self.assertEqual(texto, esperado)
                    self.assertEqual(
                        dialogo.convite_canal.text(),
                        "☕ Conheça o canal Seu Bit\n"
                        "youtube.com/@SeuBit-DSV")
                    # Só o clique no convite abre o canal.
                    abrir.assert_not_called()
                    dialogo.convite_canal.click()
                    abrir.assert_called_once()
                    self.assertEqual(
                        abrir.call_args.args[0].toString(),
                        "https://www.youtube.com/@SeuBit-DSV")
                    dialogo.accept()

                QTimer.singleShot(50, conferir_e_fechar)
                janela.botao_sobre.click()
                janela.close()

    def test_so_cofre_de_teste_nao_confunde(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            teste = create_vault(
                tmp / "cofre-teste-ficticio.bitcofre.json",
                ["[TESTE] Pergunta fictícia?"] * 3,
                ["azul de mentira"] * 3, kdf_params=FAST_KDF)
            teste.lock()
            janela = self._janela(tmp)
            # Caminho principal: criar o definitivo com novas chaves.
            self.assertEqual(janela.pagina_atual, "criar")
            self.assertTrue(janela.botao_abrir_teste.isVisibleTo(janela)
                            or not janela.botao_abrir_teste.isHidden())
            self.assertIn("fictício de teste", janela.nota_teste.text())
            # O de teste continua acessível, sem apagar nada.
            janela._abrir_cofre_teste()
            self.assertEqual(janela.pagina_atual, "desbloquear")
            self.assertTrue(janela.botao_criar_definitivo.isVisibleTo(
                janela) or not janela.botao_criar_definitivo.isHidden())
            ok, _ = janela.desbloquear(["azul de mentira"] * 3)
            self.assertTrue(ok)
            janela.bloquear()
            janela._ir_para_criar_definitivo()
            ok, _ = janela.criar_cofre(PERGUNTAS, RESPOSTAS)
            self.assertTrue(ok)
            self.assertTrue((tmp / "cofre-teste-ficticio.bitcofre.json")
                            .exists())
            janela.close()

    def test_crud_gerador_bloqueio_e_troca_pela_tela(self):
        with tempfile.TemporaryDirectory() as tmp:
            janela = self._janela(tmp)
            ok, _ = janela.criar_cofre(PERGUNTAS, RESPOSTAS)
            self.assertTrue(ok)
            ok, _ = janela.salvar_entrada({
                "titulo": "Banco Fictício", "usuario": "patrao.teste",
                "senha": "senha-ficticia-1", "pin": "445566-ficticio",
                "url": "https://exemplo.invalid", "notas": "nota"})
            self.assertTrue(ok)
            self.assertEqual(janela.lista.count(), 1)
            entrada = janela._entrada_selecionada()
            self.assertIsNotNone(entrada)
            # Senha nasce escondida; mostrar é temporário.
            self.assertNotIn("senha-ficticia-1", janela.det_senha.text())
            janela._alternar_senha()
            self.assertIn("senha-ficticia-1", janela.det_senha.text())
            janela._esconder_senha()
            self.assertNotIn("senha-ficticia-1", janela.det_senha.text())
            # PIN nasce mascarado, mostra temporário e copia.
            self.assertNotIn("445566-ficticio", janela.det_pin.text())
            janela._alternar_pin()
            self.assertIn("445566-ficticio", janela.det_pin.text())
            janela._esconder_senha()
            self.assertNotIn("445566-ficticio", janela.det_pin.text())
            self.assertTrue(janela.copiar_texto(
                janela._pin_selecionado(), "PIN"))
            self.assertEqual(QApplication.clipboard().text(),
                             "445566-ficticio")
            # Busca sem acento; PIN não é indexado.
            janela.busca.setText("445566")
            self.assertEqual(janela.lista.count(), 0)
            janela.busca.clear()
            janela.busca.setText("banco ficticio")
            self.assertEqual(janela.lista.count(), 1)
            janela.busca.setText("nada-aqui")
            self.assertEqual(janela.lista.count(), 0)
            janela.busca.clear()
            # Gerador integrado.
            from bitcofre.gui import DialogoGerador
            dialogo = DialogoGerador(janela)
            self.assertGreaterEqual(len(dialogo.resultado.text()), 8)
            dialogo.close()
            # Copiar limpa a área de transferência ao bloquear.
            self.assertTrue(janela.copiar_texto("segredo-ficticio",
                                                "Senha"))
            self.assertEqual(QApplication.clipboard().text(),
                             "segredo-ficticio")
            # Trocar perguntas com o cofre aberto.
            ok, _ = janela.trocar_perguntas(NOVAS_PERGUNTAS,
                                            NOVAS_RESPOSTAS)
            self.assertTrue(ok)
            janela.bloquear()
            self.assertEqual(QApplication.clipboard().text(), "")
            self.assertEqual(janela.pagina_atual, "desbloquear")
            ok, _ = janela.desbloquear(RESPOSTAS)
            self.assertFalse(ok)
            janela._espera_desbloqueio = 0
            ok, _ = janela.desbloquear(NOVAS_RESPOSTAS)
            self.assertTrue(ok)
            # Excluir pela lógica da tela.
            entrada = janela._entrada_selecionada()
            ok, _ = janela.excluir_entrada(entrada["id"])
            self.assertTrue(ok)
            self.assertEqual(janela.lista.count(), 0)
            janela.close()

    def test_exportar_restaurar_pela_tela(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            janela = self._janela(tmp / "dados")
            ok, _ = janela.criar_cofre(PERGUNTAS, RESPOSTAS)
            self.assertTrue(ok)
            janela.salvar_entrada({"titulo": "Exemplo", "usuario": "u",
                                   "senha": "segredo-ficticio",
                                   "pin": "778899-ficticio",
                                   "url": "", "notas": ""})
            backup = tmp / BACKUP_FILENAME
            ok, _ = janela.exportar(backup)
            self.assertTrue(ok)
            # Exportar de novo substitui o único backup, sem .bak.
            ok, _ = janela.exportar(backup)
            self.assertTrue(ok)
            self.assertFalse(
                backup.with_suffix(backup.suffix + ".bak").exists())
            janela.close()
            # Outra "máquina": errado não restaura; certo restaura.
            outra = self._janela(tmp / "outra")
            self.assertEqual(outra.pagina_atual, "criar")
            ok, mensagem = outra.restaurar_backup(
                backup, [RESPOSTAS[0], "errada", RESPOSTAS[2]])
            self.assertFalse(ok)
            self.assertIn("cofre atual não foi alterado", mensagem)
            self.assertFalse(outra.caminho_definitivo.exists())
            outra._espera_restauracao = 0
            ok, _ = outra.restaurar_backup(backup, RESPOSTAS)
            self.assertTrue(ok)
            self.assertEqual(outra.pagina_atual, "desbloquear")
            ok, _ = outra.desbloquear(RESPOSTAS)
            self.assertTrue(ok)
            self.assertEqual(outra.lista.count(), 1)
            self.assertNotIn("778899-ficticio", outra.det_pin.text())
            outra.close()

    def test_janela_cabe_e_lembra_geometria(self):
        with tempfile.TemporaryDirectory() as tmp:
            janela = self._janela(tmp)
            janela.resize(900, 640)
            janela.move(30, 40)
            janela.close()  # salva geometria nas preferências
            prefs = prefs_mod.load_prefs(Path(tmp) / "preferencias.json")
            self.assertEqual(prefs["janela"]["largura"], 900)
            self.assertEqual(prefs["janela"]["altura"], 640)
            self.assertGreaterEqual(janela.minimumWidth(), 400)
            self.assertLessEqual(janela.minimumWidth(), 640)


if __name__ == "__main__":
    unittest.main()
