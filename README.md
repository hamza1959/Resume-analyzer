# Resume Analyzer

Upload a resume (PDF or DOCX), get an ATS score, missing skills, grammar
issues, suggested improvements, and likely interview questions — powered by
Groq.

## Run it

```bash
pip install -r requirements.txt
cp .env.example .env   # add your Groq API key
uvicorn main:app --reload
```

Open http://localhost:8000

Get a free API key at https://console.groq.com

## Tests

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

Runs automatically on every push via GitHub Actions.

## Tech stack

FastAPI, Groq (Llama 3.3 70B), pypdf, python-docx, vanilla JS frontend
