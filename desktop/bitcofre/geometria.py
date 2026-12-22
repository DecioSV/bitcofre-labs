"""Geometria da janela: abrir dentro do monitor e lembrar o
tamanho/posição da última sessão, sempre limitado à área útil atual.

Lição da versão 2026-12-19e do DB Studio: janela que nasce maior
que o monitor é defeito. As funções puras trabalham com tuplas
(x, y, largura, altura) para poderem ser testadas sem Qt. A área
útil é a parte da tela que sobra depois das barras do sistema
(availableGeometry do Qt).
"""
from __future__ import annotations

# Teto do tamanho inicial: numa tela grande a janela não precisa
# nascer gigante; o usuário pode maximizar e isso fica lembrado.
LARGURA_MAXIMA_INICIAL = 1120
ALTURA_MAXIMA_INICIAL = 800
# Piso razoável quando a tela permite (abaixo disso a interface
# continua usável com rolagem nos painéis, mas fica apertada).
LARGURA_MINIMA = 560
ALTURA_MINIMA = 420
# Fração da área útil usada na primeira abertura.
FRACAO_INICIAL = 0.92

Retangulo = tuple[int, int, int, int]


def tamanho_inicial(area: Retangulo) -> Retangulo:
    """Retângulo inicial centrado, ~92% da área útil, com teto."""
    ax, ay, aw, ah = area
    largura = min(int(aw * FRACAO_INICIAL), LARGURA_MAXIMA_INICIAL)
    altura = min(int(ah * FRACAO_INICIAL), ALTURA_MAXIMA_INICIAL)
    # Nunca maior que a área útil, nem menor que o piso se couber.
    largura = max(min(LARGURA_MINIMA, aw), min(largura, aw))
    altura = max(min(ALTURA_MINIMA, ah), min(altura, ah))
    x = ax + max(0, (aw - largura) // 2)
    y = ay + max(0, (ah - altura) // 2)
    return (x, y, largura, altura)


def limitar_a_area(retangulo: Retangulo, area: Retangulo) -> Retangulo:
    """Encolhe/recentraliza um retângulo para caber na área útil.

    Usado ao restaurar a geometria salva: se o monitor mudou ou a
    posição salva ficou fora da tela, a janela volta para dentro em
    vez de abrir (parcialmente) fora do monitor.
    """
    x, y, largura, altura = retangulo
    ax, ay, aw, ah = area
    largura = max(1, min(largura, aw))
    altura = max(1, min(altura, ah))
    x = min(max(x, ax), ax + aw - largura)
    y = min(max(y, ay), ay + ah - altura)
    return (x, y, largura, altura)


def geometria_restaurada(salva: Retangulo | None,
                         area: Retangulo) -> Retangulo:
    """Geometria de abertura: a salva (limitada) ou a inicial."""
    if salva is None:
        return tamanho_inicial(area)
    _x, _y, largura, altura = salva
    if largura <= 0 or altura <= 0:
        return tamanho_inicial(area)
    return limitar_a_area(salva, area)
