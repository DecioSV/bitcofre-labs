"""Interface de linha de comando do BitCofre LABS (--cli).

Local, sem login nem sincronização automática nesta versão.
O backup único cifrado pode ser exportado para arquivo/pasta
escolhida (ex.: pasta local do Google Drive) e restaurado pedindo
as três respostas. Versão funcional, ainda sem auditoria externa
independente:
comece com dados fictícios de teste e migre senhas reais aos
poucos, mantendo backup do cofre cifrado.
"""

from __future__ import annotations

import argparse
import copy
import getpass
import sys
from pathlib import Path

from . import (
    __version__, crypto, generator, plataforma, prefs as prefs_mod,
    theme as theme_mod,
)
from .session import DelayPolicy, Session
from .vault import (
    BACKUP_FILENAME, Vault, VaultError, VaultExists, VaultOpenError,
    create_vault, open_vault, read_backup_header, read_header,
    restore_backup,
)

CREDITS = (
    "Produção: Seu Bit LABS\n"
    "Idealização e execução: Décio Soares\n"
    "Ferramentas usadas: Inkscape; Gimp; Python e; IA"
)

URL_CANAL_SEU_BIT = "https://www.youtube.com/@SeuBit-DSV"

WARNING = (
    "Versão funcional, ainda sem auditoria externa independente.\n"
    "Comece com dados fictícios de teste e migre senhas reais aos poucos,\n"
    "mantendo backup do cofre cifrado."
)


def default_data_dir() -> Path:
    """Pasta de dados: ~/.local/share/bitcofre-labs no Linux,
    %APPDATA%\\BitCofreLABS no Windows (ver bitcofre/plataforma.py)."""
    return plataforma.pasta_dados_padrao()


class App:
    def __init__(self, data_dir: Path, vault_path: Path | None = None,
                 prefs_path: Path | None = None,
                 input_fn=input, secret_fn=getpass.getpass, print_fn=print):
        self.data_dir = Path(data_dir)
        self.prefs_path = Path(prefs_path) if prefs_path else self.data_dir / "preferencias.json"
        self.prefs = prefs_mod.load_prefs(self.prefs_path)
        self.vault_path = Path(vault_path) if vault_path else \
            self.data_dir / self.prefs["cofre_local"]["arquivo"]
        self.input = input_fn
        self.secret = secret_fn
        self.print = print_fn
        self.vault: Vault | None = None
        seg = self.prefs["seguranca_sessao"]
        self.session = Session(seg["timeout_minutos"])
        self.delay = DelayPolicy(seg["atraso_base_segundos"],
                                 seg["atraso_maximo_segundos"])

    # -- utilidades --------------------------------------------------
    @property
    def theme(self) -> theme_mod.Theme:
        ap, term = self.prefs["aparencia"], self.prefs["terminal"]
        return theme_mod.Theme(ap["tema"], ap["contraste"], term["cores"])

    def say(self, text: str = "") -> None:
        self.print(text)

    def ask(self, prompt: str) -> str:
        return self.input(prompt).strip()

    def ask_secret(self, prompt: str) -> str:
        # Limpa invisíveis de terminal/colagem (Backspace não
        # reconhecido, setas, zero-width) já na leitura, para valer
        # igual na criação, na repetição e no desbloqueio.
        return crypto.clean_typed_secret(self.secret(prompt))

    def confirm(self, prompt: str, default_no: bool = True) -> bool:
        suffix = " [s/N] " if default_no else " [S/n] "
        answer = self.ask(prompt + suffix).casefold()
        if not answer:
            return not default_no
        return answer in ("s", "sim")

    def clear_screen(self) -> None:
        if self.prefs["seguranca_sessao"]["limpar_tela_ao_bloquear"] \
                and sys.stdout.isatty():
            self.print("\033[2J\033[H", end="")

    def show_banner(self) -> None:
        ap = self.prefs["aparencia"]
        self.say(theme_mod.banner(
            self.theme, ap["icone"],
            unicode_ok=self.prefs["terminal"]["unicode"],
            version=__version__))
        self.say(self.theme.accent(WARNING))
        self.say()

    def refresh_session_settings(self) -> None:
        seg = self.prefs["seguranca_sessao"]
        self.session.timeout_seconds = seg["timeout_minutos"] * 60
        self.delay.base = seg["atraso_base_segundos"]
        self.delay.max = max(seg["atraso_base_segundos"],
                             seg["atraso_maximo_segundos"])

    def check_timeout(self) -> None:
        if self.vault is not None and self.session.expired():
            self.lock_vault()
            self.say("Sessão bloqueada por inatividade. Abra o cofre de novo.")
            self.clear_screen()

    def lock_vault(self) -> None:
        if self.vault is not None:
            self.vault.lock()
            self.vault = None
        self.session.lock()

    # -- criação e abertura ------------------------------------------
    def crypto_gate(self) -> bool:
        ok, why = crypto.crypto_available()
        if not ok:
            self.say(self.theme.accent(why))
            self.say("Banner, configurações e gerador funcionam sem as "
                     "bibliotecas; o cofre, não.")
        return ok

    def create_flow(self) -> None:
        if self.vault_path.exists():
            self.say("Já existe um cofre neste lugar; ele não será sobrescrito.")
            return
        if not self.crypto_gate():
            return
        self.say("Criar o cofre — leia com calma, Patrão:")
        self.say("1. Você cria TRÊS perguntas e TRÊS respostas.")
        self.say("2. As PERGUNTAS ficam visíveis na tela de desbloqueio.")
        self.say("   Quem vir as perguntas pode tentar adivinhar: escolha")
        self.say("   respostas fortes e nada óbvias (nada de data de")
        self.say("   nascimento, nome do cachorro ou time do coração).")
        self.say("3. NÃO existe recuperação: esqueceu uma resposta, o cofre")
        self.say("   não abre. Nem o programa, nem ninguém, consegue recuperar.")
        self.say("4. Maiúsculas, acentos e espaços extras não importam:")
        self.say("   'São  PAULO' e 'sao paulo' são a mesma resposta.")
        self.say("5. Comece com dados fictícios de teste e migre senhas")
        self.say("   reais aos poucos, com backup do cofre cifrado.")
        if not self.confirm("Entendi e quero criar meu cofre com estas chaves?"):
            self.say("Criação cancelada. Nada foi gravado.")
            return
        questions, answers = [], []
        for i in (1, 2, 3):
            while True:
                question = self.ask(f"Pergunta {i} de 3: ")
                if question:
                    break
                self.say("A pergunta não pode ficar vazia.")
            while True:
                first = self.ask_secret(f"Resposta {i} (não aparece na tela): ")
                # Só a contagem, nunca o conteúdo: ajuda a enxergar se
                # entrou caractere a mais ou a menos no campo mascarado.
                first_norm = crypto.normalize_answer(first)
                self.say(f"  ({len(first_norm)} caracteres recebidos; "
                         "o conteúdo continua escondido.)")
                second = self.ask_secret(f"Repita a resposta {i}: ")
                second_norm = crypto.normalize_answer(second)
                self.say(f"  ({len(second_norm)} caracteres recebidos.)")
                if not first_norm:
                    self.say("A resposta não pode ficar vazia.")
                elif first_norm != second_norm:
                    self.say("As duas digitações não conferem "
                             f"(primeira: {len(first_norm)} caracteres; "
                             f"repetição: {len(second_norm)}). "
                             "Confira e tente de novo.")
                else:
                    break
            questions.append(question)
            answers.append(first)
        try:
            self.vault = create_vault(self.vault_path, questions, answers)
        except VaultExists as exc:
            self.say(str(exc))
            return
        except (VaultError, crypto.CryptoUnavailable) as exc:
            self.say(f"Não deu para criar o cofre: {exc}")
            return
        self.session.unlock()
        self.delay.register_success()
        self.say(self.theme.ok(
            f"Cofre criado em {self.vault_path} e já aberto para teste."))
        self.say("Guarde as três respostas na memória — sem elas, sem cofre.")

    def unlock_flow(self) -> None:
        if not self.vault_path.exists():
            self.say("Ainda não há cofre aqui. Crie um primeiro, com suas novas chaves.")
            return
        if not self.crypto_gate():
            return
        try:
            header = read_header(self.vault_path)
        except VaultOpenError as exc:
            self.say(str(exc))
            return
        self.say("Responda às três perguntas (Enter vazio cancela):")
        answers = []
        for i, question in enumerate(header["perguntas"], start=1):
            answer = self.ask_secret(f"{i}. {question} ")
            if not answer.strip():
                self.say("Abertura cancelada.")
                return
            answers.append(answer)
        try:
            self.vault = open_vault(self.vault_path, answers)
        except VaultOpenError as exc:
            # Mensagem genérica: nunca diz qual resposta errou.
            self.say(str(exc))
            delay = self.delay.delay_for(self.delay.failures + 1)
            if delay > 0:
                self.say(f"Aguardando {delay:.0f} s antes da próxima tentativa...")
            self.delay.register_failure()
            return
        except crypto.CryptoUnavailable as exc:
            self.say(str(exc))
            return
        self.delay.register_success()
        self.session.unlock()
        self.say(self.theme.ok("Cofre aberto. Bem-vindo, Patrão."))

    # -- entradas ------------------------------------------------------
    def _save_vault(self) -> None:
        assert self.vault is not None
        self.vault.save(backup=self.prefs["cofre_local"]["backup_antes_de_salvar"])
        self.session.touch()

    def _pick_entry(self, prompt: str = "Número da entrada (Enter volta): "):
        assert self.vault is not None
        entries = self.vault.data.entries
        if not entries:
            self.say("O cofre está vazio. Adicione uma entrada.")
            return None
        self.list_entries()
        choice = self.ask(prompt)
        if not choice.isdigit() or not 1 <= int(choice) <= len(entries):
            if choice:
                self.say("Número inválido.")
            return None
        return entries[int(choice) - 1]

    def list_entries(self, entries=None) -> None:
        assert self.vault is not None
        entries = self.vault.data.entries if entries is None else entries
        if not entries:
            self.say("(nenhuma entrada)")
            return
        for i, entry in enumerate(entries, start=1):
            self.say(f"  {i}. {entry['titulo']}"
                     + (f" — {entry['usuario']}" if entry["usuario"] else ""))

    def view_entry(self) -> None:
        entry = self._pick_entry()
        if entry is None:
            return
        show = self.prefs["terminal"]["mostrar_valores_por_padrao"]
        self.say(f"Título : {entry['titulo']}")
        self.say(f"Usuário: {entry['usuario']}")
        pin = entry.get("pin", "")
        self.say(f"Senha  : {entry['senha'] if show else '********'}")
        self.say(f"PIN    : {pin if show and pin else ('********' if pin else '(vazio)')}")
        self.say(f"URL    : {entry['url']}")
        self.say(f"Notas  : {entry['notas']}")
        if not show and entry["senha"] and self.confirm("Mostrar a senha na tela?"):
            self.say(f"Senha  : {entry['senha']}")
            self.say("(limpe a tela depois, se houver gente por perto)")
        if not show and pin and self.confirm("Mostrar o PIN na tela?"):
            self.say(f"PIN    : {pin}")
            self.say("(limpe a tela depois, se houver gente por perto)")
        self.session.touch()

    def _ask_password(self, current: str = "") -> str:
        self.say("Senha: digite a senha, ou 'gerar' para o gerador"
                 + (", ou Enter para manter a atual." if current else "."))
        typed = self.ask_secret("Senha (não aparece na tela): ")
        if typed.strip().casefold() == "gerar":
            generated = generator.generate_from_prefs(self.prefs["gerador"])
            self.say(f"Senha gerada: {generated}")
            return generated
        return typed if typed else current

    def add_entry(self) -> None:
        assert self.vault is not None
        self.say("Nova entrada:")
        titulo = self.ask("Título: ")
        if not titulo:
            self.say("Cancelado: falta o título.")
            return
        usuario = self.ask("Usuário: ")
        senha = self._ask_password()
        pin = self.ask_secret("PIN, se o site pedir (não aparece; Enter = sem PIN): ")
        url = self.ask("URL: ")
        notas = self.ask("Notas: ")
        self.vault.data.add(titulo, usuario, senha, url, notas, pin=pin)
        self._save_vault()
        self.say(self.theme.ok(f"Entrada '{titulo}' guardada no cofre."))

    def edit_entry(self) -> None:
        assert self.vault is not None
        entry = self._pick_entry("Número da entrada para editar: ")
        if entry is None:
            return
        self.say("Enter mantém o valor atual.")
        changes = {}
        for field, label in (("titulo", "Título"), ("usuario", "Usuário"),
                             ("url", "URL"), ("notas", "Notas")):
            value = self.ask(f"{label} [{entry[field]}]: ")
            if value:
                changes[field] = value
        changes["senha"] = self._ask_password(current=entry["senha"])
        pin = self.ask_secret(
            "PIN (não aparece; Enter mantém o atual, 'apagar' limpa): ")
        if pin.strip().casefold() == "apagar":
            changes["pin"] = ""
        elif pin:
            changes["pin"] = pin
        try:
            self.vault.data.update(entry["id"], **changes)
        except VaultError as exc:
            self.say(str(exc))
            return
        self._save_vault()
        self.say(self.theme.ok("Entrada atualizada."))

    def delete_entry(self) -> None:
        assert self.vault is not None
        entry = self._pick_entry("Número da entrada para excluir: ")
        if entry is None:
            return
        if self.prefs["terminal"]["confirmar_acoes"] and not self.confirm(
                f"Excluir mesmo a entrada '{entry['titulo']}'?"):
            self.say("Exclusão cancelada.")
            return
        self.vault.data.delete(entry["id"])
        self._save_vault()
        self.say(self.theme.ok("Entrada excluída."))

    def search_entries(self) -> None:
        assert self.vault is not None
        term = self.ask("Buscar por título, usuário ou URL: ")
        self.list_entries(self.vault.data.search(term))
        self.session.touch()

    def generator_flow(self) -> None:
        generated = generator.generate_from_prefs(self.prefs["gerador"])
        self.say(f"Senha gerada ({len(generated)} caracteres): {generated}")
        self.say("Copie na hora; ela não fica guardada em lugar nenhum.")
        if self.vault is not None and self.confirm(
                "Guardar como nova entrada do cofre?"):
            titulo = self.ask("Título da entrada: ")
            if titulo:
                usuario = self.ask("Usuário: ")
                self.vault.data.add(titulo, usuario, generated)
                self._save_vault()
                self.say(self.theme.ok(f"Entrada '{titulo}' guardada."))


    # -- backup único cifrado -------------------------------------------
    def export_backup_flow(self) -> None:
        if self.vault is None:
            self.say("Abra o cofre antes de exportar o backup.")
            return
        padrao = Path.home() / BACKUP_FILENAME
        destino = self.ask(
            f"Arquivo ou pasta do backup [{padrao}]: ") or str(padrao)
        caminho = Path(destino).expanduser()
        alvo = caminho / BACKUP_FILENAME if caminho.is_dir() else caminho
        if alvo.exists() and not self.confirm(
                "Já existe um backup aí. Substituir pelo mais recente, "
                "sem guardar versão antiga?"):
            self.say("Exportação cancelada; backup anterior intacto.")
            return
        try:
            self._save_vault()
            gravado = self.vault.export_backup(caminho)
        except (VaultError, OSError) as exc:
            self.say(f"Não deu para exportar: {exc}")
            return
        self.say(self.theme.ok(
            f"Backup único cifrado exportado para {gravado}. "
            "Só ele vale no destino; restaura com as três respostas."))
        self.session.touch()

    def restore_backup_flow(self) -> None:
        padrao = Path.home() / BACKUP_FILENAME
        origem = self.ask(
            f"Arquivo do backup [{padrao}]: ") or str(padrao)
        caminho = Path(origem).expanduser()
        if caminho.is_dir():
            caminho = caminho / BACKUP_FILENAME
        try:
            cabecalho = read_backup_header(caminho)
        except VaultOpenError:
            self.say("Esse arquivo não parece um backup do BitCofre. "
                     "Nada foi alterado.")
            return
        if self.vault_path.exists() and not self.confirm(
                "Se as três respostas baterem, o backup substitui o "
                "cofre atual. Se não baterem, nada muda. Continuar?"):
            self.say("Restauração cancelada; cofre atual intacto.")
            return
        self.say("Responda às três perguntas do backup "
                 "(Enter vazio cancela):")
        answers = []
        for i, question in enumerate(cabecalho["perguntas"], start=1):
            answer = self.ask_secret(f"{i}. {question} ")
            if not answer.strip():
                self.say("Restauração cancelada; cofre atual intacto.")
                return
            answers.append(answer)
        try:
            restore_backup(caminho, self.vault_path, answers)
        except VaultOpenError as exc:
            self.say(str(exc))
            delay = self.delay.delay_for(self.delay.failures + 1)
            if delay > 0:
                self.say(f"Aguardando {delay:.0f} s antes da próxima tentativa...")
            self.delay.register_failure()
            return
        except (VaultError, crypto.CryptoUnavailable, OSError) as exc:
            self.say(f"Não deu para restaurar: {exc}")
            return
        self.lock_vault()
        self.delay.register_success()
        self.say(self.theme.ok(
            "Backup restaurado. Abra o cofre com as três respostas dele."))

    # -- configurações -------------------------------------------------
    def settings_flow(self) -> None:
        """Edita uma cópia; só grava no Salvar. Cancelar descarta."""
        staging = copy.deepcopy(self.prefs)
        while True:
            self.say()
            self.say(self.theme.title("  Configurações  "))
            self.say("  1. Aparência")
            self.say("  2. Terminal e acessibilidade")
            self.say("  3. Segurança da sessão")
            self.say("  4. Gerador de senhas")
            self.say("  5. Cofre local")
            self.say("  6. Sobre e padrões")
            self.say("  S. Salvar e voltar")
            self.say("  R. Restaurar padrão (ainda precisa Salvar)")
            self.say("  C. Cancelar (descarta as mudanças)")
            choice = self.ask("Escolha: ").casefold()
            if choice == "1":
                self._settings_appearance(staging)
            elif choice == "2":
                self._settings_terminal(staging)
            elif choice == "3":
                self._settings_session(staging)
            elif choice == "4":
                self._settings_generator(staging)
            elif choice == "5":
                self._settings_vault(staging)
            elif choice == "6":
                self._settings_about(staging)
            elif choice == "s":
                self.prefs = prefs_mod.save_prefs(self.prefs_path, staging)
                if self.vault is None:
                    self.vault_path = self.data_dir / \
                        self.prefs["cofre_local"]["arquivo"]
                self.refresh_session_settings()
                self.say(self.theme.ok(
                    f"Preferências salvas em {self.prefs_path} "
                    "(sem nenhum segredo dentro)."))
                return
            elif choice == "r":
                staging = prefs_mod.default_prefs()
                self.say("Padrões carregados na tela. Tecle S para salvar "
                         "ou C para desistir.")
            elif choice in ("c", ""):
                self.say("Configurações canceladas; nada foi alterado.")
                return
            else:
                self.say("Opção inválida.")

    def _toggle(self, section: dict, key: str, label: str) -> None:
        section[key] = not section[key]
        self.say(f"{label}: {'ligado' if section[key] else 'desligado'}")

    def _ask_int(self, label: str, current: int, low: int, high: int) -> int:
        value = self.ask(f"{label} [{current}] ({low} a {high}): ")
        if value.isdigit() and low <= int(value) <= high:
            return int(value)
        if value:
            self.say("Valor fora do intervalo; mantido o atual.")
        return current

    def _settings_appearance(self, staging: dict) -> None:
        ap = staging["aparencia"]
        saved_appearance = copy.deepcopy(self.prefs["aparencia"])
        while True:
            self.say()
            self.say("Aparência — prévia dos três ícones:")
            for icon_id, icon in theme_mod.ICONS.items():
                marker = " (atual)" if ap["icone"] == icon_id else ""
                default = " (padrão)" if icon_id == theme_mod.DEFAULT_ICON else ""
                self.say(f"  {icon['nome']}{default}{marker}:")
                for line in theme_mod.icon_lines(
                        icon_id, unicode_ok=staging["terminal"]["unicode"]):
                    self.say("  " + line)
            self.say(f"  1. Ícone: {theme_mod.ICONS[ap['icone']]['nome']}")
            self.say(f"  2. Tema: {ap['tema']} (grafite p/ fundo escuro, "
                     "claro p/ fundo claro)")
            self.say(f"  3. Contraste: {ap['contraste']} (normal/alto)")
            self.say(f"  4. Banner ao abrir: "
                     f"{'ligado' if ap['banner_ao_abrir'] else 'desligado'}")
            self.say("  5. Ver o banner com estas escolhas")
            self.say("  S. Salvar | R. Restaurar padrão da aparência | "
                     "C. Cancelar alterações da aparência")
            self.say("  Enter volta ao menu de Configurações.")
            choice = self.ask("Escolha: ").casefold()
            if choice == "1":
                ids = list(theme_mod.ICONS)
                for i, icon_id in enumerate(ids, start=1):
                    self.say(f"    {i}. {theme_mod.ICONS[icon_id]['nome']}")
                picked = self.ask("Ícone: ")
                if picked.isdigit() and 1 <= int(picked) <= len(ids):
                    ap["icone"] = ids[int(picked) - 1]
            elif choice == "2":
                ap["tema"] = "claro" if ap["tema"] == "grafite" else "grafite"
            elif choice == "3":
                ap["contraste"] = "alto" if ap["contraste"] == "normal" else "normal"
            elif choice == "4":
                self._toggle(ap, "banner_ao_abrir", "Banner ao abrir")
            elif choice == "5":
                preview = theme_mod.Theme(ap["tema"], ap["contraste"],
                                          staging["terminal"]["cores"])
                self.say(theme_mod.banner(
                    preview, ap["icone"],
                    unicode_ok=staging["terminal"]["unicode"],
                    version=__version__))
            elif choice == "s":
                self.prefs = prefs_mod.save_prefs(self.prefs_path, staging)
                self.refresh_session_settings()
                self.say(self.theme.ok("Aparência salva."))
                return
            elif choice == "r":
                ap.update(copy.deepcopy(
                    prefs_mod.DEFAULTS["aparencia"]))
                self.say("Aparência voltou ao padrão na tela; tecle S "
                         "para salvar ou C para desistir.")
            elif choice == "c":
                ap.update(saved_appearance)
                self.say("Alterações da aparência descartadas.")
                return
            elif choice == "":
                return
            else:
                self.say("Opção inválida.")

    def _settings_terminal(self, staging: dict) -> None:
        term = staging["terminal"]
        while True:
            self.say()
            self.say("Terminal e acessibilidade:")
            self.say(f"  1. Cores: {term['cores']} (auto/sempre/nunca; "
                     "a variável NO_COLOR sempre vence)")
            self.say(f"  2. Arte em Unicode: "
                     f"{'ligada' if term['unicode'] else 'desligada (só ASCII)'}")
            self.say(f"  3. Confirmar ações (excluir etc.): "
                     f"{'ligado' if term['confirmar_acoes'] else 'desligado'}")
            self.say(f"  4. Mostrar senhas por padrão ao ver entrada: "
                     f"{'ligado' if term['mostrar_valores_por_padrao'] else 'desligado'}")
            self.say("  (O tamanho da fonte quem manda é o seu terminal: "
                     "Ctrl + '+' aumenta.)")
            self.say("  Enter volta.")
            choice = self.ask("Escolha: ")
            if choice == "1":
                order = ["auto", "sempre", "nunca"]
                term["cores"] = order[(order.index(term["cores"]) + 1) % 3]
            elif choice == "2":
                self._toggle(term, "unicode", "Arte em Unicode")
            elif choice == "3":
                self._toggle(term, "confirmar_acoes", "Confirmar ações")
            elif choice == "4":
                self._toggle(term, "mostrar_valores_por_padrao",
                             "Mostrar senhas por padrão")
                if term["mostrar_valores_por_padrao"]:
                    self.say("Cuidado: senha na tela pode ser vista por "
                             "quem estiver por perto.")
            elif choice == "":
                return
            else:
                self.say("Opção inválida.")

    def _settings_session(self, staging: dict) -> None:
        seg = staging["seguranca_sessao"]
        while True:
            self.say()
            self.say("Segurança da sessão:")
            self.say(f"  1. Bloquear sozinho após inatividade: "
                     f"{seg['timeout_minutos']} min (0 = nunca)")
            self.say(f"  2. Atraso após erro de abertura: "
                     f"{seg['atraso_base_segundos']} s, dobrando a cada erro")
            self.say(f"  3. Teto do atraso progressivo: "
                     f"{seg['atraso_maximo_segundos']} s")
            self.say(f"  4. Limpar a tela ao bloquear: "
                     f"{'ligado' if seg['limpar_tela_ao_bloquear'] else 'desligado'}")
            self.say("  Honestidade: o atraso vale nesta janela. Contra "
                     "cópia do arquivo atacada por fora, a defesa é o "
                     "Argon2id e respostas fortes.")
            self.say("  Enter volta.")
            choice = self.ask("Escolha: ")
            if choice == "1":
                seg["timeout_minutos"] = self._ask_int(
                    "Timeout em minutos", seg["timeout_minutos"], 0, 240)
            elif choice == "2":
                seg["atraso_base_segundos"] = self._ask_int(
                    "Atraso base em segundos", seg["atraso_base_segundos"], 0, 30)
            elif choice == "3":
                seg["atraso_maximo_segundos"] = self._ask_int(
                    "Teto do atraso em segundos",
                    seg["atraso_maximo_segundos"], 0, 600)
            elif choice == "4":
                self._toggle(seg, "limpar_tela_ao_bloquear",
                             "Limpar a tela ao bloquear")
            elif choice == "":
                return
            else:
                self.say("Opção inválida.")

    def _settings_generator(self, staging: dict) -> None:
        ger = staging["gerador"]
        labels = {"maiusculas": "Maiúsculas (ABC)",
                  "minusculas": "Minúsculas (abc)",
                  "digitos": "Dígitos (123)",
                  "simbolos": "Símbolos (!@#)",
                  "evitar_ambiguos": "Evitar caracteres ambíguos (I, l, 1, O, 0)"}
        while True:
            self.say()
            self.say("Gerador de senhas:")
            self.say(f"  1. Comprimento: {ger['comprimento']} caracteres")
            for i, key in enumerate(labels, start=2):
                self.say(f"  {i}. {labels[key]}: "
                         f"{'ligado' if ger[key] else 'desligado'}")
            self.say("  7. Testar: gerar uma senha de exemplo")
            self.say("  Enter volta.")
            choice = self.ask("Escolha: ")
            keys = list(labels)
            if choice == "1":
                ger["comprimento"] = self._ask_int(
                    "Comprimento", ger["comprimento"], 8, 128)
            elif choice.isdigit() and 2 <= int(choice) <= 6:
                key = keys[int(choice) - 2]
                self._toggle(ger, key, labels[key])
            elif choice == "7":
                try:
                    example = generator.generate_from_prefs(ger)
                    self.say(f"Exemplo (fictício): {example}")
                except ValueError as exc:
                    self.say(str(exc))
            elif choice == "":
                return
            else:
                self.say("Opção inválida.")

    def _settings_vault(self, staging: dict) -> None:
        local = staging["cofre_local"]
        while True:
            exists = self.vault_path.exists()
            self.say()
            self.say("Cofre local:")
            self.say(f"  Pasta de dados : {self.data_dir}")
            self.say(f"  Arquivo do cofre: {self.vault_path} "
                     f"({'existe' if exists else 'ainda não existe'})")
            self.say(f"  Preferências   : {self.prefs_path} (sem segredos)")
            self.say("  Backup: único e cifrado, para arquivo/pasta escolhida;")
            self.say("  sem login nem sincronização automática nesta versão.")
            self.say(f"  1. Backup .bak antes de salvar: "
                     f"{'ligado' if local['backup_antes_de_salvar'] else 'desligado'}"
                     " (o backup também é cifrado)")
            self.say(f"  2. Nome do arquivo do cofre: {local['arquivo']}")
            self.say("     (mudar o nome só muda onde o programa procura; "
                     "não move nem apaga cofre nenhum)")
            self.say("  Enter volta.")
            choice = self.ask("Escolha: ")
            if choice == "1":
                self._toggle(local, "backup_antes_de_salvar", "Backup .bak")
            elif choice == "2":
                if self.vault is not None:
                    self.say("Bloqueie o cofre antes de mudar o nome do arquivo.")
                else:
                    name = self.ask("Novo nome (só o nome, sem pastas): ")
                    if name:
                        local["arquivo"] = name
                        staging["cofre_local"] = prefs_mod.validate(
                            staging)["cofre_local"]
                        local = staging["cofre_local"]
            elif choice == "":
                return
            else:
                self.say("Opção inválida.")

    def _settings_about(self, staging: dict, allow_restore: bool = True) -> None:
        self.say()
        self.say(f"BitCofre LABS {__version__} — versão funcional")
        self.say(WARNING)
        self.say("Como funciona: três perguntas e três respostas derivam a")
        self.say("chave com Argon2id; as entradas são cifradas com AES-256-GCM.")
        self.say("As perguntas ficam visíveis no desbloqueio e não há")
        self.say("recuperação se uma resposta for esquecida. Limites")
        self.say("completos no README.md.")
        self.say()
        self.say(CREDITS)
        self.say(f"Conheça o canal Seu Bit: {URL_CANAL_SEU_BIT}")
        self.say()
        if allow_restore and self.confirm("Restaurar TODAS as preferências ao padrão "
                        "(na tela; depois tecle S para salvar)?"):
            staging.clear()
            staging.update(prefs_mod.default_prefs())
            self.say("Padrões carregados. Volte e tecle S para salvar, "
                     "ou C para desistir.")

    # -- menus principais ----------------------------------------------
    def run(self) -> int:
        if self.prefs["aparencia"]["banner_ao_abrir"]:
            self.show_banner()
        else:
            self.say(self.theme.accent(WARNING))
        while True:
            self.check_timeout()
            self.say()
            if self.vault is None:
                exists = self.vault_path.exists()
                self.say(self.theme.title("  BitCofre LABS — cofre fechado  "))
                self.say(f"  1. {'Abrir o cofre' if exists else 'Criar o cofre (novas chaves)'}")
                self.say("  2. Configurações")
                self.say("  3. Gerador de senhas")
                self.say("  4. Sobre")
                self.say("  5. Restaurar backup cifrado")
                self.say("  0. Sair")
                choice = self.ask("Escolha: ")
                if choice == "1":
                    self.unlock_flow() if exists else self.create_flow()
                elif choice == "2":
                    self.settings_flow()
                elif choice == "3":
                    self.generator_flow()
                elif choice == "4":
                    self._settings_about(copy.deepcopy(self.prefs), allow_restore=False)
                elif choice == "5":
                    self.restore_backup_flow()
                elif choice == "0":
                    self.say("Até logo, Patrão. Café e confusão, sem prazo.")
                    return 0
                else:
                    self.say("Opção inválida.")
            else:
                self.say(self.theme.title("  BitCofre LABS — cofre aberto  "))
                self.say(f"  Entradas: {len(self.vault.data.entries)}")
                self.say("  1. Listar entradas")
                self.say("  2. Ver uma entrada")
                self.say("  3. Adicionar entrada")
                self.say("  4. Editar entrada")
                self.say("  5. Excluir entrada")
                self.say("  6. Buscar")
                self.say("  7. Gerador de senhas")
                self.say("  8. Configurações")
                self.say("  9. Exportar backup único cifrado")
                self.say("  10. Restaurar backup cifrado")
                self.say("  11. Bloquear agora")
                self.say("  0. Sair (bloqueia o cofre)")
                choice = self.ask("Escolha: ")
                self.check_timeout()
                if self.vault is None:
                    continue
                actions = {
                    "1": lambda: self.list_entries(),
                    "2": self.view_entry,
                    "3": self.add_entry,
                    "4": self.edit_entry,
                    "5": self.delete_entry,
                    "6": self.search_entries,
                    "7": self.generator_flow,
                    "8": self.settings_flow,
                }
                if choice in actions:
                    actions[choice]()
                    self.session.touch()
                elif choice == "9":
                    self.export_backup_flow()
                elif choice == "10":
                    self.restore_backup_flow()
                elif choice == "11":
                    self.lock_vault()
                    self.clear_screen()
                    self.say("Cofre bloqueado.")
                elif choice == "0":
                    self.lock_vault()
                    self.say("Cofre bloqueado. Até logo, Patrão.")
                    return 0
                else:
                    self.say("Opção inválida.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="bitcofre",
        description="BitCofre LABS — cofre local de senhas com backup "
                    "único cifrado (versão de terminal).")
    parser.add_argument("--pasta-dados", type=Path, default=None,
                        help="pasta local do cofre e das preferências")
    parser.add_argument("--cofre", type=Path, default=None,
                        help="caminho do arquivo do cofre")
    parser.add_argument("--preferencias", type=Path, default=None,
                        help="caminho do arquivo de preferências")
    parser.add_argument("--versao", action="version",
                        version=f"BitCofre LABS {__version__}")
    args = parser.parse_args(argv)
    app = App(data_dir=args.pasta_dados or default_data_dir(),
              vault_path=args.cofre, prefs_path=args.preferencias)
    try:
        return app.run()
    except (KeyboardInterrupt, EOFError):
        app.lock_vault()
        print("\nSaindo. Cofre bloqueado.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
