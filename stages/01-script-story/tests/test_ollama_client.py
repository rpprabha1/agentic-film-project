from unittest.mock import patch, MagicMock

import pytest
import requests

from ollama_client import OllamaClient, OllamaError, DEFAULT_MODEL, DEFAULT_HOST


def test_default_model_and_host():
    client = OllamaClient()
    assert client.model == DEFAULT_MODEL
    assert client.host == DEFAULT_HOST


def test_env_var_overrides(monkeypatch):
    monkeypatch.setenv("OLLAMA_MODEL", "some-other-model")
    monkeypatch.setenv("OLLAMA_HOST", "http://example.com:1234")
    client = OllamaClient()
    assert client.model == "some-other-model"
    assert client.host == "http://example.com:1234"


def test_explicit_args_win_over_env(monkeypatch):
    monkeypatch.setenv("OLLAMA_MODEL", "env-model")
    client = OllamaClient(model="explicit-model")
    assert client.model == "explicit-model"


@patch("ollama_client.requests.post")
def test_generate_success(mock_post):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"response": "hello world"}
    mock_post.return_value = mock_response

    client = OllamaClient()
    result = client.generate("a prompt", system="a system prompt")

    assert result == "hello world"
    args, kwargs = mock_post.call_args
    assert kwargs["json"]["prompt"] == "a prompt"
    assert kwargs["json"]["system"] == "a system prompt"
    assert kwargs["json"]["stream"] is False


@patch("ollama_client.requests.post")
def test_generate_non_200_raises(mock_post):
    mock_response = MagicMock()
    mock_response.status_code = 500
    mock_response.text = "server error"
    mock_post.return_value = mock_response

    client = OllamaClient()
    with pytest.raises(OllamaError):
        client.generate("a prompt")


@patch("ollama_client.requests.post")
def test_generate_connection_error_raises(mock_post):
    mock_post.side_effect = requests.ConnectionError("no server")

    client = OllamaClient()
    with pytest.raises(OllamaError):
        client.generate("a prompt")


@patch("ollama_client.requests.post")
def test_generate_unexpected_shape_raises(mock_post):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"unexpected": "shape"}
    mock_post.return_value = mock_response

    client = OllamaClient()
    with pytest.raises(OllamaError):
        client.generate("a prompt")
