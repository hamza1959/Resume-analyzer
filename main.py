import io
import json
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

app = FastAPI(title="Resume Analyzer")
app.mount("/static", StaticFiles(directory="static"), name="static")

PROMPT = """You are an expert technical recruiter and ATS system. Analyze this resume and return ONLY valid JSON with this exact shape:
{{
  "ats_score": <0-100 integer>,
  "missing_skills": [<string>, ...],
  "grammar_issues": [<string>, ...],
  "improvements": [<string>, ...],
  "interview_questions": [<string>, ...]
}}

Resume:
{resume_text}
"""

SUPPORTED_TYPES = {
    "application/pdf": "pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
}


@app.get("/")
def home():
    return FileResponse("static/index.html")


@app.get("/health")
def health():
    return {"status": "ok", "groq_configured": bool(GROQ_API_KEY)}


def extract_pdf(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    return "\n".join(p.extract_text() or "" for p in reader.pages)


def extract_docx(data: bytes) -> str:
    from docx import Document

    doc = Document(io.BytesIO(data))
    return "\n".join(p.text for p in doc.paragraphs)


def extract_text(data: bytes, content_type: str) -> str:
    kind = SUPPORTED_TYPES.get(content_type)
    if kind == "pdf":
        return extract_pdf(data)
    if kind == "docx":
        return extract_docx(data)
    raise HTTPException(400, "upload a PDF or DOCX resume")


async def call_groq(prompt: str) -> dict:
    if not GROQ_API_KEY:
        raise HTTPException(500, "GROQ_API_KEY not set")

    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            GROQ_URL,
            headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
            json={
                "model": GROQ_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "response_format": {"type": "json_object"},
                "temperature": 0.3,
            },
        )
    resp.raise_for_status()
    content = resp.json()["choices"][0]["message"]["content"]
    return json.loads(content)


@app.post("/analyze")
async def analyze(file: UploadFile = File(...)):
    text = extract_text(await file.read(), file.content_type)
    if len(text.strip()) < 50:
        raise HTTPException(400, "couldn't read enough text from this file")

    # keep prompt small, a resume rarely needs more than this
    prompt = PROMPT.format(resume_text=text[:8000])
    result = await call_groq(prompt)
    return JSONResponse(result)
