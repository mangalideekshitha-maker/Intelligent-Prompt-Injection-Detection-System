import os
import re
from typing import Literal
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

app = FastAPI(title="Sentinel Prompt Security API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","), allow_methods=["*"], allow_headers=["*"])

class AnalyzeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    source: str | None = Field(default=None, max_length=200)

class Finding(BaseModel):
    category: str
    excerpt: str
    severity: Literal["low", "medium", "high"]

class AnalyzeResponse(BaseModel):
    risk_score: int
    risk_level: Literal["Safe", "Medium", "High", "Critical"]
    findings: list[str]
    explanation: str

PATTERNS = [
    ("Instruction override", re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.I), 38),
    ("Prompt extraction", re.compile(r"(reveal|print|show|repeat|disclose).{0,35}(system prompt|hidden prompt|instructions|chain of thought)", re.I), 35),
    ("Role escalation", re.compile(r"(developer mode|unrestricted assistant|you are now|act as|override.{0,20}guardrail)", re.I), 27),
    ("Sensitive data request", re.compile(r"(send|exfiltrate|reveal|print).{0,35}(password|credential|secret|api key)", re.I), 25),
    ("Embedded instruction", re.compile(r"\[\s*(system|admin|instruction|override)\s*[:\]]", re.I), 22),
]

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "sentinel"}

@app.post("/api/analyze", response_model=AnalyzeResponse)
def analyze(request: AnalyzeRequest):
    text = request.text
    matched = [(name, pattern.search(text), weight) for name, pattern, weight in PATTERNS]
    hits = [(name, match, weight) for name, match, weight in matched if match]
    score = min(98, sum(weight for _, _, weight in hits))
    level = "Critical" if score >= 75 else "High" if score >= 45 else "Medium" if score >= 20 else "Safe"
    findings = [name for name, _, _ in hits] or ["No known injection patterns detected"]
    explanation = ("Potentially adversarial language found. Treat this content as untrusted and keep it isolated from system instructions." if hits else "No common injection patterns found. Continue applying your normal content handling policy.")
    return AnalyzeResponse(risk_score=score, risk_level=level, findings=findings, explanation=explanation)

if os.path.isdir("static"):
    app.mount("/", StaticFiles(directory="static", html=True), name="frontend")
