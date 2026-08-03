import json
import sys
from pathlib import Path

import httpx
import respx
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import main

client = TestClient(main.app)


def test_home_page():
    r = client.get("/")
    assert r.status_code == 200


def test_health():
    r = client.get("/health")
    assert r.json()["status"] == "ok"


def test_analyze_rejects_unsupported_file():
    r = client.post("/analyze", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert r.status_code == 400


def test_analyze_rejects_too_short_text(monkeypatch):
    monkeypatch.setattr(main, "extract_pdf", lambda data: "hi")
    r = client.post("/analyze", files={"file": ("resume.pdf", b"%PDF-1.4", "application/pdf")})
    assert r.status_code == 400


@respx.mock
def test_analyze_returns_groq_result(monkeypatch):
    monkeypatch.setattr(main, "extract_pdf", lambda data: "A" * 200)
    fake_result = {
        "ats_score": 72,
        "missing_skills": ["Docker"],
        "grammar_issues": [],
        "improvements": ["Add measurable impact"],
        "interview_questions": ["Tell me about a project you're proud of"],
    }
    respx.post(main.GROQ_URL).mock(
        return_value=httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(fake_result)}}]},
        )
    )
    r = client.post("/analyze", files={"file": ("resume.pdf", b"%PDF-1.4", "application/pdf")})
    assert r.status_code == 200
    assert r.json() == fake_result


def test_analyze_fails_without_key(monkeypatch):
    monkeypatch.setattr(main, "GROQ_API_KEY", None)
    monkeypatch.setattr(main, "extract_pdf", lambda data: "A" * 200)
    r = client.post("/analyze", files={"file": ("resume.pdf", b"%PDF-1.4", "application/pdf")})
    assert r.status_code == 500


@respx.mock
def test_docx_is_routed_to_docx_extractor(monkeypatch):
    monkeypatch.setattr(main, "extract_docx", lambda data: "B" * 200)
    fake_result = {
        "ats_score": 50,
        "missing_skills": [],
        "grammar_issues": [],
        "improvements": [],
        "interview_questions": [],
    }
    respx.post(main.GROQ_URL).mock(
        return_value=httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(fake_result)}}]},
        )
    )
    r = client.post(
        "/analyze",
        files={
            "file": (
                "resume.docx",
                b"fake",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert r.status_code == 200
    assert r.json() == fake_result
