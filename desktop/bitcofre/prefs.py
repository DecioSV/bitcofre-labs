"""Preferências locais do BitCofre LABS.

Arquivo separado do cofre, em texto legível (JSON). NUNCA guarda
senha-mestra, respostas das perguntas nem qualquer segredo — só
aparência, comportamento do terminal, tempos de sessão e opções do
gerador. Qualquer chave que pareça segredo é recusada ao salvar.
"""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path

from .theme import DEFAULT_ICON, ICONS

DEFAULTS = {
    "versao": 1,
    "aparencia": {
        "icone": DEFAULT_ICON,          # chave-bit (padrão escolhido)
        "tema": "grafite",              # grafite | claro
        "contraste": "normal",          # normal | alto
        "banner_ao_abrir": True,
    },
    "terminal": {
        "cores": "auto",                # auto | sempre | nunca (NO_COLOR vence)
        "unicode": True,                # False = arte só em ASCII
        "confirmar_acoes": True,        # confirmar excluir etc.
        "mostrar_valores_por_padrao": False,
    },
    "seguranca_sessao": {
        "timeout_minutos": 5,           # 0 = nunca bloquear sozinho
        "atraso_base_segundos": 2,      # atraso após erro de abertura
        "atraso_maximo_segundos": 60,   # teto do atraso progressivo
        "limpar_tela_ao_bloquear": True,
        # Gráfica: limpar a área de transferência depois de copiar
        # (0 = não limpar sozinho) e por quanto tempo um valor
        # mostrado fica visível antes de esconder de novo.
        "limpar_area_transferencia_segundos": 20,
        "mostrar_valor_segundos": 10,
    },
    "janela": {
        # Tamanho/posição lembrados da janela gráfica (0/-1 = ainda
        # não há; a abertura calcula dentro da área útil do monitor).
        "largura": 0,
        "altura": 0,
        "x": -1,
        "y": -1,
        "maximizada": False,
    },
    "gerador": {
        "comprimento": 20,
        "maiusculas": True,
        "minusculas": True,
        "digitos": True,
        "simbolos": True,
        "evitar_ambiguos": True,        # sem I, l, 1, O, 0 etc.
    },
    "cofre_local": {
        "arquivo": "cofre.bitcofre.json",  # nome dentro da pasta de dados
        "backup_antes_de_salvar": True,    # cópia .bak (também cifrada)
        # Caminho completo quando o Patrão escolhe abrir um cofre em
        # outro lugar ("" = o arquivo padrão da pasta de dados).
        # É só um caminho, nenhum segredo.
        "caminho": "",
    },
}

# Trechos de nome de chave que indicam segredo: recusados nas prefs.
_FORBIDDEN_KEY_PARTS = (
    "senha", "password", "resposta", "segredo", "secret",
    "token", "chave_mestra", "master",
)


class PrefsError(ValueError):
    pass


def default_prefs() -> dict:
    return copy.deepcopy(DEFAULTS)


def _check_no_secrets(obj, path: str = "") -> None:
    if isinstance(obj, dict):
        for key, value in obj.items():
            lowered = str(key).lower()
            if any(part in lowered for part in _FORBIDDEN_KEY_PARTS):
                raise PrefsError(
                    f"Preferências não podem guardar segredos (chave '{path}{key}')."
                )
            _check_no_secrets(value, path + str(key) + ".")
    elif isinstance(obj, list):
        for item in obj:
            _check_no_secrets(item, path)


def _merge(base: dict, override: dict) -> dict:
    """Mescla só chaves conhecidas e com o mesmo tipo do padrão."""
    result = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if key not in result:
            continue  # chave desconhecida: ignora, não inventa
        if isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _merge(result[key], value)
        elif type(value) is type(result[key]):
            result[key] = value
    return result


def validate(prefs: dict) -> dict:
    """Devolve uma cópia saneada; valor fora do esperado volta ao padrão."""
    p = _merge(DEFAULTS, prefs or {})
    _check_no_secrets(prefs or {})

    if p["aparencia"]["icone"] not in ICONS:
        p["aparencia"]["icone"] = DEFAULT_ICON
    if p["aparencia"]["tema"] not in ("grafite", "claro"):
        p["aparencia"]["tema"] = "grafite"
    if p["aparencia"]["contraste"] not in ("normal", "alto"):
        p["aparencia"]["contraste"] = "normal"
    if p["terminal"]["cores"] not in ("auto", "sempre", "nunca"):
        p["terminal"]["cores"] = "auto"

    seg = p["seguranca_sessao"]
    seg["timeout_minutos"] = max(0, min(240, int(seg["timeout_minutos"])))
    seg["atraso_base_segundos"] = max(0, min(30, int(seg["atraso_base_segundos"])))
    seg["atraso_maximo_segundos"] = max(
        seg["atraso_base_segundos"], min(600, int(seg["atraso_maximo_segundos"]))
    )
    seg["limpar_area_transferencia_segundos"] = max(
        0, min(300, int(seg["limpar_area_transferencia_segundos"])))
    seg["mostrar_valor_segundos"] = max(
        3, min(60, int(seg["mostrar_valor_segundos"])))

    jan = p["janela"]
    jan["largura"] = max(0, min(10000, int(jan["largura"])))
    jan["altura"] = max(0, min(10000, int(jan["altura"])))
    jan["x"] = max(-10000, min(10000, int(jan["x"])))
    jan["y"] = max(-10000, min(10000, int(jan["y"])))

    ger = p["gerador"]
    ger["comprimento"] = max(8, min(128, int(ger["comprimento"])))
    if not any(ger[k] for k in ("maiusculas", "minusculas", "digitos", "simbolos")):
        ger["minusculas"] = True

    nome = str(p["cofre_local"]["arquivo"]).strip()
    # Só nome de arquivo simples, sem caminho: o cofre fica na pasta de dados.
    if not nome or "/" in nome or "\\" in nome or nome in (".", ".."):
        nome = DEFAULTS["cofre_local"]["arquivo"]
    p["cofre_local"]["arquivo"] = nome
    p["cofre_local"]["caminho"] = str(p["cofre_local"]["caminho"]).strip()
    return p


def load_prefs(path: Path) -> dict:
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default_prefs()
    if not isinstance(raw, dict):
        return default_prefs()
    try:
        return validate(raw)
    except PrefsError:
        # Arquivo adulterado com segredo: ignora e usa o padrão.
        return default_prefs()


def save_prefs(path: Path, prefs: dict) -> dict:
    """Valida e salva (0600). Devolve as preferências como salvas."""
    clean = validate(prefs)
    _check_no_secrets(clean)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(clean, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, path)
    return clean
