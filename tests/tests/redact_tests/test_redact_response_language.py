import pytest

from tonic_textual.redact_api import TextualNer


def _offline_ner(monkeypatch, response):
    ner = TextualNer("http://localhost", api_key="fake-key")

    def fake_http_post(url, params={}, data={}, files={}, additional_headers={}, timeout_seconds=None):
        return response

    monkeypatch.setattr(ner.client, "http_post", fake_http_post)
    return ner


SPAN = {
    "start": 6,
    "end": 10,
    "newStart": 6,
    "newEnd": 16,
    "label": "NAME_GIVEN",
    "text": "Juan",
    "newText": "[NAME_GIVEN]",
    "score": 0.9,
    "language": "es",
}


@pytest.mark.parametrize("spans", [[], [SPAN]], ids=["no_spans", "with_spans"])
def test_language_is_read_from_response(monkeypatch, spans):
    ner = _offline_ner(
        monkeypatch,
        {
            "originalText": "hola, Juan",
            "redactedText": "hola, [NAME_GIVEN]",
            "usage": 2,
            "deIdentifyResults": spans,
            "language": "es",
        },
    )

    result = ner.redact("hola, Juan")

    assert result.language == "es"
    assert result["language"] == "es"


def test_language_is_none_when_absent(monkeypatch):
    ner = _offline_ner(
        monkeypatch,
        {
            "originalText": "hello",
            "redactedText": "hello",
            "usage": 1,
            "deIdentifyResults": [],
        },
    )

    result = ner.redact("hello")

    assert result.language is None
    assert "language" not in result
