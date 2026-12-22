"""Sessão desbloqueada, timeout e atraso progressivo após erros.

O atraso progressivo vale para tentativas nesta janela do programa.
Ele NÃO protege contra quem copiar o arquivo do cofre e atacar por
fora — contra isso, a defesa é o Argon2id e respostas fortes.
(Ver limites honestos no README.)
"""

from __future__ import annotations

import time


class DelayPolicy:
    """Atraso que dobra a cada erro seguido, até um teto."""

    def __init__(self, base_seconds: float = 2, max_seconds: float = 60,
                 sleeper=time.sleep):
        self.base = max(0.0, float(base_seconds))
        self.max = max(self.base, float(max_seconds))
        self.sleeper = sleeper
        self.failures = 0

    def delay_for(self, failures: int) -> float:
        if failures <= 0 or self.base == 0:
            return 0.0
        return min(self.max, self.base * (2 ** (failures - 1)))

    def register_failure(self) -> float:
        """Registra um erro, espera o atraso e devolve quanto esperou."""
        self.failures += 1
        delay = self.delay_for(self.failures)
        if delay > 0:
            self.sleeper(delay)
        return delay

    def register_success(self) -> None:
        self.failures = 0


class Session:
    """Controla inatividade: passou do timeout, a sessão expira."""

    def __init__(self, timeout_minutes: float = 5, clock=time.monotonic):
        self.timeout_seconds = max(0.0, float(timeout_minutes) * 60)
        self.clock = clock
        self._last_activity = clock()
        self.unlocked = False

    def unlock(self) -> None:
        self.unlocked = True
        self.touch()

    def lock(self) -> None:
        self.unlocked = False

    def touch(self) -> None:
        self._last_activity = self.clock()

    def expired(self) -> bool:
        if not self.unlocked or self.timeout_seconds == 0:
            return False
        return (self.clock() - self._last_activity) >= self.timeout_seconds
