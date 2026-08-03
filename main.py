import io
import json
import os

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pypdf import PdfReader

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


@app.get("/")
def home():
    return FileResponse("static/index.html")


def extract_text(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    return "\n".join(p.extract_text() or "" for p in reader.pages)


@app.post("/analyze")
async def analyze(file: UploadFile = File(...)):
    if not GROQ_API_KEY:
        raise HTTPException(500, "GROQ_API_KEY not set")
    if file.content_type != "application/pdf":
        raise HTTPException(400, "upload a PDF")

    text = extract_text(await file.read())
    if len(text.strip()) < 50:
        raise HTTPException(400, "couldn't read enough text from this PDF")

    # keep prompt small, a resume rarely needs more than this
    prompt = PROMPT.format(resume_text=text[:8000])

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
    result = resp.json()["choices"][0]["message"]["content"]
    return JSONResponse(json.loads(result))
