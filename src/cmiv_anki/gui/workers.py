"""Execução em background para não travar a UI Tk."""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


def run_in_thread(
    work: Callable[[], T],
    *,
    on_success: Callable[[T], None],
    on_error: Callable[[BaseException], None],
) -> threading.Thread:
    """Roda `work` em thread e devolve o resultado via callbacks (ainda na thread worker)."""

    def target() -> None:
        try:
            result = work()
        except BaseException as exc:  # noqa: BLE001 — propaga para a UI
            on_error(exc)
            return
        on_success(result)

    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    return thread
