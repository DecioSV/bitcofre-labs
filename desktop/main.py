#!/usr/bin/env python3
"""Ponto de entrada do BitCofre LABS.

Uso:
    python3 main.py          janela gráfica (estilo Seu Bit)
    python3 main.py --cli    versão de terminal

Logo ao abrir pela primeira vez, a janela pede as novas chaves:
as três perguntas e respostas definitivas. Nas aberturas seguintes,
pede as três respostas para desbloquear.

Antes de abrir a janela, verifica as dependências do
requirements.txt. Se faltar alguma, explica o que falta, mostra o
comando exato e só instala depois da confirmação do Patrão (ver
bitcofre/dependencias.py). Por isso o Qt só é importado depois da
verificação: ele pode ser justamente o que falta. Nunca pip com
sudo; no Python do Debian, o caminho é o pacote apt.
"""
import argparse
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    from bitcofre import __version__
    from bitcofre.cli import default_data_dir

    parser = argparse.ArgumentParser(
        prog="bitcofre",
        description="BitCofre LABS — cofre local de senhas do Seu Bit "
                    "LABS, com backup único cifrado. Logo ao abrir pela "
                    "primeira vez, pede suas novas chaves (três "
                    "perguntas e respostas).")
    parser.add_argument("--cli", action="store_true",
                        help="abre a versão de terminal, sem janela")
    parser.add_argument("--pasta-dados", type=Path, default=None,
                        help="pasta local do cofre e das preferências")
    parser.add_argument("--cofre", type=Path, default=None,
                        help="caminho do arquivo do cofre")
    parser.add_argument("--preferencias", type=Path, default=None,
                        help="caminho do arquivo de preferências")
    parser.add_argument("--versao", action="version",
                        version=f"BitCofre LABS {__version__}")
    args = parser.parse_args(argv)

    if args.cli:
        from bitcofre.cli import App
        app = App(data_dir=args.pasta_dados or default_data_dir(),
                  vault_path=args.cofre, prefs_path=args.preferencias)
        try:
            return app.run()
        except (KeyboardInterrupt, EOFError):
            app.lock_vault()
            print("\nSaindo. Cofre bloqueado.")
            return 0

    from bitcofre.dependencias import garantir_dependencias
    if not garantir_dependencias():
        return 1
    try:
        from bitcofre.gui import executar
    except ImportError as erro:
        _avisar_erro(
            "O BitCofre LABS não conseguiu abrir as janelas (Qt).\n"
            f"Detalhe técnico: {erro}")
        if sys.platform.startswith("win"):
            print("No Windows, rode o INSTALAR-WINDOWS.bat do "
                  "pacote: ele prepara tudo e gera o "
                  "BitCofreLABS.exe.")
        else:
            print("No Debian, o conserto costuma ser:")
            print("  sudo apt install python3-pyside6.qtwidgets "
                  "python3-argon2 python3-cryptography")
        print("Ou use a versão de terminal:  python3 main.py --cli")
        return 1
    try:
        return executar(data_dir=args.pasta_dados,
                        vault_path=args.cofre,
                        prefs_path=args.preferencias)
    except Exception as erro:  # sem tela gráfica, por exemplo
        _avisar_erro(f"Não deu para abrir a janela gráfica: {erro}")
        print("Use a versão de terminal:  python3 main.py --cli")
        return 1


def _avisar_erro(mensagem: str) -> None:
    """Mostra o erro; no .exe sem console, também numa caixinha."""
    print(mensagem)
    if getattr(sys, "frozen", False) and \
            sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                None, mensagem, "BitCofre LABS", 0x10)  # MB_ICONERROR
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
