"""Arquivo do cofre do BitCofre LABS: formato, criação e abertura.

Formato do arquivo (JSON, sem nenhum segredo em texto puro):

    {
      "formato": "bitcofre-labs",
      "versao": 1,
      "criado_em": "2026-12-19T14:00:00-03:00",
      "perguntas": ["...", "...", "..."],     <- visíveis no desbloqueio
      "kdf": {
        "nome": "argon2id",
        "salt_b64": "...",                    <- aleatório, 16 bytes
        "time_cost": 3, "memory_cost_kib": 65536,
        "parallelism": 2, "hash_len": 32, "version": 19
      },
      "cifra": {"nome": "AES-256-GCM", "nonce_b64": "..."},
      "ciphertext_b64": "..."                 <- entradas cifradas
    }

O texto cifrado guarda {"entradas": [ {id, titulo, usuario, senha,
pin, url, notas, criado_em, atualizado_em}, ... ]}. Cofres antigos,
sem "pin", abrem normalmente e ganham pin="" em memória; ao salvar,
o campo passa a existir sem apagar nenhum dado. As respostas das
perguntas, as senhas e os PINs nunca aparecem em texto puro.
O cabeçalho (formato, versão, perguntas, kdf, nome da cifra) entra
como dados associados (AAD) do AES-GCM: mexer nele invalida a abertura.

Backup único (decisão de 2026-12-21): o arquivo de backup é um
envelope JSON {"formato": "bitcofre-labs-backup", "versao": 1,
"criado_em": ..., "cofre": {documento do cofre acima}}. Só o backup
mais recente vale no destino: exportar substitui atomicamente o
arquivo anterior e não deixa .bak dele. Restaurar só substitui o
cofre atual depois de conferir as três respostas contra o backup
(AES-GCM autentica); resposta errada ou arquivo corrompido não toca
no cofre atual. Este formato é o contrato para reaproveitar depois
em outra plataforma; esta entrega é somente Linux e não faz login
nem sincronização automática com Google Drive.
"""

from __future__ import annotations

import base64
import json
import os
import secrets
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import crypto

FORMAT = "bitcofre-labs"
FORMAT_VERSION = 1
BACKUP_FORMAT = "bitcofre-labs-backup"
BACKUP_FORMAT_VERSION = 1
BACKUP_FILENAME = "bitcofre-backup.bitcofre.json"

# Mensagem única para qualquer erro de abertura: nunca revela qual
# resposta errou, nem se o problema foi resposta ou arquivo.
GENERIC_OPEN_ERROR = (
    "Não foi possível abrir o cofre. Confira as três respostas e tente de novo."
)
GENERIC_RESTORE_ERROR = (
    "Não foi possível restaurar o backup. Confira as três respostas "
    "e tente de novo. O cofre atual não foi alterado."
)


class VaultError(RuntimeError):
    pass


class VaultExists(VaultError):
    pass


class VaultOpenError(VaultError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.b64decode(text.encode("ascii"), validate=True)


def _aad(header: dict) -> bytes:
    canonical = {
        "formato": header["formato"],
        "versao": header["versao"],
        "perguntas": header["perguntas"],
        "kdf": header["kdf"],
        "cifra_nome": header["cifra"]["nome"],
    }
    return json.dumps(canonical, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


class VaultData:
    """Entradas do cofre já abertas, em memória (CRUD)."""

    FIELDS = ("titulo", "usuario", "senha", "pin", "url", "notas")

    def __init__(self, entries: list[dict] | None = None):
        self.entries: list[dict] = [self._migrar(e) for e in (entries or [])]

    @staticmethod
    def _migrar(entry: dict) -> dict:
        """Completa campos novos sem perder dados de cofres antigos."""
        if not isinstance(entry, dict):
            raise VaultError("Conteúdo do cofre inválido.")
        migrada = dict(entry)
        migrada.setdefault("id", uuid.uuid4().hex)
        for campo in VaultData.FIELDS:
            migrada[campo] = str(migrada.get(campo) or "")
        migrada.setdefault("criado_em", _now())
        migrada.setdefault("atualizado_em", migrada["criado_em"])
        return migrada

    def add(self, titulo: str, usuario: str = "", senha: str = "",
            url: str = "", notas: str = "", pin: str = "") -> dict:
        titulo = str(titulo).strip()
        if not titulo:
            raise VaultError("A entrada precisa de um título.")
        entry = {
            "id": uuid.uuid4().hex,
            "titulo": titulo,
            "usuario": str(usuario),
            "senha": str(senha),
            "pin": str(pin),
            "url": str(url),
            "notas": str(notas),
            "criado_em": _now(),
            "atualizado_em": _now(),
        }
        self.entries.append(entry)
        return entry

    def get(self, entry_id: str) -> dict | None:
        for entry in self.entries:
            if entry["id"] == entry_id:
                return entry
        return None

    def update(self, entry_id: str, **changes) -> dict:
        entry = self.get(entry_id)
        if entry is None:
            raise VaultError("Entrada não encontrada.")
        for field in self.FIELDS:
            if field in changes and changes[field] is not None:
                entry[field] = str(changes[field])
        if not entry["titulo"].strip():
            raise VaultError("A entrada precisa de um título.")
        entry["atualizado_em"] = _now()
        return entry

    def delete(self, entry_id: str) -> dict:
        entry = self.get(entry_id)
        if entry is None:
            raise VaultError("Entrada não encontrada.")
        self.entries.remove(entry)
        return entry

    def search(self, term: str) -> list[dict]:
        term = crypto.normalize_answer(term)
        if not term:
            return list(self.entries)
        # PIN, senha e notas nunca entram na busca.
        return [
            e for e in self.entries
            if term in crypto.normalize_answer(
                f"{e['titulo']} {e['usuario']} {e['url']}")
        ]

    def to_plaintext(self) -> bytes:
        return json.dumps({"entradas": self.entries}, ensure_ascii=False).encode("utf-8")

    @classmethod
    def from_plaintext(cls, data: bytes) -> "VaultData":
        parsed = json.loads(data.decode("utf-8"))
        entries = parsed.get("entradas", [])
        if not isinstance(entries, list):
            raise VaultError("Conteúdo do cofre inválido.")
        return cls(entries)


class Vault:
    """Um cofre aberto: dados em memória + chave para salvar de novo."""

    def __init__(self, path: Path, header: dict, key: bytearray, data: VaultData):
        self.path = Path(path)
        self.header = header
        self._key = key
        self.data = data

    @property
    def questions(self) -> list[str]:
        return list(self.header["perguntas"])

    def _documento_cifrado(self) -> tuple[dict, dict]:
        nonce = secrets.token_bytes(crypto.NONCE_LEN)
        header = dict(self.header)
        header["cifra"] = {"nome": "AES-256-GCM", "nonce_b64": _b64(nonce)}
        ciphertext = crypto.encrypt(
            self._key, self.data.to_plaintext(), nonce, _aad(header))
        document = dict(header)
        document["ciphertext_b64"] = _b64(ciphertext)
        return header, document

    def save(self, backup: bool = True) -> None:
        """Recifra com nonce novo e salva de forma atômica."""
        header, document = self._documento_cifrado()
        _atomic_write(self.path, document, backup=backup)
        self.header = header

    def export_backup(self, dest: Path) -> Path:
        """Exporta o ÚNICO backup cifrado para arquivo ou pasta.

        Se ``dest`` for uma pasta existente (ex.: pasta local do
        Google Drive), usa o nome fixo BACKUP_FILENAME dentro dela.
        O envelope é conferido por descriptografia autenticada antes
        de substituir o destino; a troca é atômica e não deixa .bak
        do backup anterior: só o mais recente vale.
        """
        destino = _destino_backup(Path(dest))
        if destino.exists() and self.path.exists() and \
                destino.resolve() == self.path.resolve():
            raise VaultError("O backup não pode ser o próprio cofre atual.")
        _header, document = self._documento_cifrado()
        envelope = {
            "formato": BACKUP_FORMAT,
            "versao": BACKUP_FORMAT_VERSION,
            "criado_em": _now(),
            "cofre": document,
        }
        # Integridade/autenticação antes de tocar no destino.
        _validar_documento_com_chave(document, self._key)
        dados = _json_bytes(envelope)
        _atomic_write_bytes(destino, dados, remover_bak=True)
        if destino.read_bytes() != dados:
            raise VaultError("O backup gravado não conferiu na leitura.")
        return destino

    def change_questions(self, questions: list[str], answers: list[str],
                         backup: bool = True,
                         kdf_params: dict | None = None) -> None:
        """Troca as três perguntas/respostas com o cofre aberto.

        Deriva uma chave NOVA (salt novo) das novas respostas e
        recifra as mesmas entradas. O arquivo só é substituído de
        forma atômica depois que tudo deu certo, com cópia .bak do
        estado anterior (que abre com as respostas antigas). A chave
        antiga é apagada da memória. Se algo falhar no caminho, o
        cofre em disco e o aberto continuam como estavam.
        """
        if len(questions) != 3 or any(not str(q).strip() for q in questions):
            raise VaultError("São necessárias três perguntas preenchidas.")
        crypto.combine_answers(answers)  # valida: três, nenhuma vazia
        params = {k: self.header["kdf"][k] for k in
                  ("time_cost", "memory_cost_kib", "parallelism",
                   "hash_len", "version")}
        if kdf_params:
            params.update(kdf_params)
        salt = secrets.token_bytes(crypto.SALT_LEN)
        new_key = crypto.derive_key(answers, salt, params)
        try:
            nonce = secrets.token_bytes(crypto.NONCE_LEN)
            header = {
                "formato": FORMAT,
                "versao": FORMAT_VERSION,
                "criado_em": self.header.get("criado_em", _now()),
                "perguntas": [str(q).strip() for q in questions],
                "kdf": {"nome": "argon2id", "salt_b64": _b64(salt), **params},
                "cifra": {"nome": "AES-256-GCM", "nonce_b64": _b64(nonce)},
            }
            ciphertext = crypto.encrypt(
                new_key, self.data.to_plaintext(), nonce, _aad(header))
            document = dict(header)
            document["ciphertext_b64"] = _b64(ciphertext)
            _atomic_write(self.path, document, backup=backup)
        except BaseException:
            crypto.wipe(new_key)
            raise
        crypto.wipe(self._key)
        self._key = new_key
        self.header = header

    def lock(self) -> None:
        crypto.wipe(self._key)
        self.data = VaultData()


def _json_bytes(document: dict) -> bytes:
    return (json.dumps(document, ensure_ascii=False, indent=2) + "\n").encode(
        "utf-8")


def _fsync_dir(path: Path) -> None:
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def _atomic_write_bytes(path: Path, dados: bytes, backup: bool = False,
                        remover_bak: bool = False) -> None:
    """Grava via temporário na mesma pasta + fsync + os.replace.

    Se algo falhar antes do replace, o arquivo anterior continua
    intacto. O temporário é removido em caso de erro.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    if backup and path.exists():
        backup_path = path.with_suffix(path.suffix + ".bak")
        backup_path.write_bytes(path.read_bytes())
        _chmod600(backup_path)
    tmp = path.with_name(
        f".{path.name}.tmp-{os.getpid()}-{secrets.token_hex(6)}")
    try:
        fd = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        try:
            with os.fdopen(fd, "wb") as arquivo:
                arquivo.write(dados)
                arquivo.flush()
                os.fsync(arquivo.fileno())
        except BaseException:
            try:
                tmp.unlink()
            except OSError:
                pass
            raise
        os.replace(tmp, path)
        _chmod600(path)
        _fsync_dir(path.parent)
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    if remover_bak:
        # Decisão do backup único: nada de versão antiga ao lado.
        try:
            path.with_suffix(path.suffix + ".bak").unlink()
        except OSError:
            pass


def _atomic_write(path: Path, document: dict, backup: bool = True) -> None:
    _atomic_write_bytes(path, _json_bytes(document), backup=backup)


def _chmod600(path: Path) -> None:
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def _validar_cabecalho(document) -> dict:
    if not isinstance(document, dict) or document.get("formato") != FORMAT:
        raise VaultOpenError(GENERIC_OPEN_ERROR)
    questions = document.get("perguntas")
    if not (isinstance(questions, list) and len(questions) == 3
            and all(isinstance(q, str) and q.strip() for q in questions)):
        raise VaultOpenError(GENERIC_OPEN_ERROR)
    return document


def read_header(path: Path) -> dict:
    """Lê só o cabeçalho (perguntas visíveis) sem abrir o cofre."""
    try:
        document = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise VaultOpenError(GENERIC_OPEN_ERROR) from exc
    return _validar_cabecalho(document)


def create_vault(path: Path, questions: list[str], answers: list[str],
                 kdf_params: dict | None = None) -> Vault:
    """Cria um cofre novo. NUNCA sobrescreve um cofre existente."""
    path = Path(path)
    if path.exists():
        raise VaultExists(
            "Já existe um cofre neste lugar. Ele não foi tocado — "
            "o BitCofre nunca sobrescreve um cofre existente."
        )
    if len(questions) != 3 or any(not str(q).strip() for q in questions):
        raise VaultError("São necessárias três perguntas preenchidas.")
    # Valida as respostas (três, nenhuma vazia) antes de derivar.
    crypto.combine_answers(answers)

    params = dict(crypto.DEFAULT_KDF_PARAMS)
    if kdf_params:
        params.update(kdf_params)
    salt = secrets.token_bytes(crypto.SALT_LEN)
    key = crypto.derive_key(answers, salt, params)
    header = {
        "formato": FORMAT,
        "versao": FORMAT_VERSION,
        "criado_em": _now(),
        "perguntas": [str(q).strip() for q in questions],
        "kdf": {"nome": "argon2id", "salt_b64": _b64(salt), **params},
        "cifra": {"nome": "AES-256-GCM", "nonce_b64": ""},
    }
    vault = Vault(path, header, key, VaultData())
    # Reserva o arquivo com O_EXCL antes de gravar: se outro processo
    # criar o cofre no meio do caminho, a gente para em vez de apagar.
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        crypto.wipe(key)
        raise VaultExists(
            "Já existe um cofre neste lugar. Ele não foi tocado."
        ) from exc
    os.close(fd)
    try:
        vault.save(backup=False)
    except BaseException:
        # Não deixa um arquivo vazio fingindo ser cofre.
        try:
            path.unlink()
        except OSError:
            pass
        crypto.wipe(key)
        raise
    return vault


def _validar_documento_com_chave(document: dict, key: bytearray) -> VaultData:
    nonce = _unb64(document["cifra"]["nonce_b64"])
    ciphertext = _unb64(document["ciphertext_b64"])
    plaintext = crypto.decrypt(key, ciphertext, nonce, _aad(document))
    return VaultData.from_plaintext(plaintext)


def _open_document(document: dict, path: Path, answers: list[str]) -> Vault:
    _validar_cabecalho(document)
    try:
        kdf = document["kdf"]
        params = {k: kdf[k] for k in
                  ("time_cost", "memory_cost_kib", "parallelism", "hash_len", "version")}
        salt = _unb64(kdf["salt_b64"])
        key = crypto.derive_key(answers, salt, params)
        try:
            data = _validar_documento_com_chave(document, key)
        except BaseException:
            crypto.wipe(key)
            raise
    except crypto.CryptoUnavailable:
        raise
    except Exception as exc:
        raise VaultOpenError(GENERIC_OPEN_ERROR) from exc
    header = {k: document[k] for k in
              ("formato", "versao", "criado_em", "perguntas", "kdf", "cifra")}
    return Vault(Path(path), header, key, data)


def open_vault(path: Path, answers: list[str]) -> Vault:
    """Abre o cofre com as três respostas.

    Qualquer erro (resposta errada em qualquer posição, arquivo
    adulterado) levanta VaultOpenError com a MESMA mensagem genérica.
    """
    return _open_document(read_header(path), Path(path), answers)


# ----------------------------------------------------------------------
# Backup único cifrado: exportar / restaurar
# ----------------------------------------------------------------------

def _destino_backup(dest: Path) -> Path:
    dest = Path(dest).expanduser()
    if dest.is_dir():
        return dest / BACKUP_FILENAME
    return dest


def _ler_documento_backup(path: Path) -> dict:
    """Devolve o documento do cofre dentro do envelope de backup.

    Aceita também, por compatibilidade, um arquivo de cofre cifrado
    antigo exportado sem envelope. Qualquer formato inválido vira o
    erro genérico de restauração, sem detalhes.
    """
    try:
        document = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise VaultOpenError(GENERIC_RESTORE_ERROR) from exc
    if isinstance(document, dict) and document.get("formato") == BACKUP_FORMAT:
        if document.get("versao") != BACKUP_FORMAT_VERSION:
            raise VaultOpenError(GENERIC_RESTORE_ERROR)
        document = document.get("cofre")
    try:
        return _validar_cabecalho(document)
    except VaultOpenError as exc:
        raise VaultOpenError(GENERIC_RESTORE_ERROR) from exc


def read_backup_header(path: Path) -> dict:
    """Cabeçalho do backup (perguntas visíveis), sem restaurar nada."""
    return _ler_documento_backup(Path(path))


def export_backup_file(source: Path, dest: Path,
                       answers: list[str]) -> Path:
    """Exporta backup conferindo antes as três respostas da origem."""
    cofre = open_vault(Path(source), answers)
    try:
        return cofre.export_backup(Path(dest))
    finally:
        cofre.lock()


def restore_backup(source: Path, dest: Path,
                   answers: list[str]) -> Path:
    """Restaura o backup único somente se as três respostas baterem.

    A conferência é a descriptografia autenticada (AES-GCM) do
    backup, feita ANTES de tocar no destino. Resposta errada ou
    backup corrompido: erro genérico, cofre atual byte a byte
    intacto. Sucesso: troca atômica, sem deixar .bak de versão
    antiga ao lado do cofre restaurado.
    """
    source, dest = Path(source).expanduser(), Path(dest).expanduser()
    if source.exists() and dest.exists() and \
            source.resolve() == dest.resolve():
        raise VaultError("Origem e destino são o mesmo arquivo.")
    document = _ler_documento_backup(source)
    try:
        validado = _open_document(document, dest, answers)
    except VaultOpenError as exc:
        raise VaultOpenError(GENERIC_RESTORE_ERROR) from exc
    validado.lock()
    dados = _json_bytes(document)
    _atomic_write_bytes(dest, dados, remover_bak=True)
    if dest.read_bytes() != dados:
        raise VaultError("O cofre restaurado não conferiu na leitura.")
    return dest
