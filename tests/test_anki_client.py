from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
import requests

from cmiv_anki.anki_client import AnkiClient, AnkiConnectError


def test_request_success() -> None:
    client = AnkiClient(url="http://127.0.0.1:8765")
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {"result": 6, "error": None}

    with patch("cmiv_anki.anki_client.requests.post", return_value=mock_resp) as post:
        assert client.version() == 6
        post.assert_called_once()
        payload = post.call_args.kwargs["json"]
        assert payload["action"] == "version"
        assert payload["version"] == 6


def test_request_anki_error() -> None:
    client = AnkiClient()
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {"result": None, "error": "deck was not found"}

    with patch("cmiv_anki.anki_client.requests.post", return_value=mock_resp):
        with pytest.raises(AnkiConnectError, match="deck was not found"):
            client.request("addNote", note={})


def test_connection_error_message() -> None:
    client = AnkiClient()
    with patch(
        "cmiv_anki.anki_client.requests.post",
        side_effect=requests.exceptions.ConnectionError(),
    ):
        with pytest.raises(AnkiConnectError, match="AnkiConnect"):
            client.version()


def test_ensure_deck_creates_when_missing() -> None:
    client = AnkiClient()
    with patch.object(client, "deck_names", return_value=["Other"]):
        with patch.object(client, "create_deck") as create:
            assert client.ensure_deck("CIMV 5.0") is True
            create.assert_called_once_with("CIMV 5.0")


def test_ensure_deck_noop_when_exists() -> None:
    client = AnkiClient()
    with patch.object(client, "deck_names", return_value=["CIMV 5.0"]):
        with patch.object(client, "create_deck") as create:
            assert client.ensure_deck("CIMV 5.0") is False
            create.assert_not_called()


def test_add_note_default_empty_tags() -> None:
    client = AnkiClient()
    with patch.object(client, "request", return_value=99) as req:
        note_id = client.add_note(
            deck_name="D",
            model_name="Básico",
            fields={"Frente": "a", "Verso": "b"},
        )
        assert note_id == 99
        note = req.call_args.kwargs["note"]
        assert note["tags"] == []
