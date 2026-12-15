"""Cliente HTTP para AnkiConnect (add-on 2055492159)."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

import requests


class AnkiConnectError(Exception):
    """Falha ao falar com o AnkiConnect."""


class AnkiClient:
    """Wrapper fino sobre a API JSON do AnkiConnect (version 6)."""

    def __init__(self, url: str = "http://127.0.0.1:8765", timeout: float = 10.0) -> None:
        self.url = url.rstrip("/")
        self.timeout = timeout

    def request(self, action: str, **params: Any) -> Any:
        payload = {"action": action, "version": 6, "params": params}
        try:
            response = requests.post(self.url, json=payload, timeout=self.timeout)
            response.raise_for_status()
        except requests.exceptions.ConnectionError as exc:
            raise AnkiConnectError(
                "Não foi possível conectar ao AnkiConnect. "
                "Abra o Anki e confirme o add-on 2055492159."
            ) from exc
        except requests.exceptions.RequestException as exc:
            raise AnkiConnectError(f"Erro de rede no AnkiConnect: {exc}") from exc

        try:
            body = response.json()
        except ValueError as exc:
            raise AnkiConnectError("Resposta inválida do AnkiConnect (JSON esperado).") from exc

        if body.get("error"):
            raise AnkiConnectError(str(body["error"]))
        return body.get("result")

    def version(self) -> int:
        return int(self.request("version"))

    def deck_names(self) -> list[str]:
        return list(self.request("deckNames") or [])

    def model_names(self) -> list[str]:
        return list(self.request("modelNames") or [])

    def model_field_names(self, model: str) -> list[str]:
        return list(self.request("modelFieldNames", modelName=model) or [])

    def create_deck(self, deck: str) -> Any:
        return self.request("createDeck", deck=deck)

    def ensure_deck(self, deck: str) -> bool:
        """Garante que o deck existe. Retorna True se criou agora."""
        names = self.deck_names()
        if deck in names:
            return False
        self.create_deck(deck)
        return True

    def store_media_file(self, file_path: Path) -> str:
        filename = file_path.name
        data = base64.b64encode(file_path.read_bytes()).decode("ascii")
        self.request("storeMediaFile", filename=filename, data=data)
        return filename

    def add_note(
        self,
        *,
        deck_name: str,
        model_name: str,
        fields: dict[str, str],
        tags: list[str] | None = None,
        allow_duplicate: bool = False,
    ) -> int | None:
        note = {
            "deckName": deck_name,
            "modelName": model_name,
            "fields": fields,
            "options": {"allowDuplicate": allow_duplicate},
            "tags": list(tags or []),
        }
        result = self.request("addNote", note=note)
        return result
