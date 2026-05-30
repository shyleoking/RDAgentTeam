from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1 import router as v1_router
from app.schemas import AnalyzeRequirementRequest, RequirementAnalysisResponse
from app.services import analyze_requirement

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

app = FastAPI(
    title="RD Agent Team",
    description="MVP backend for a development-team agent system with optional LLM enhancement.",
    version="1.1.0",
)

app.include_router(v1_router)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "rd-agent-team", "version": "1.1.0"}


@app.post("/analyze-requirement", response_model=RequirementAnalysisResponse)
def analyze_requirement_endpoint(
    request: AnalyzeRequirementRequest,
) -> RequirementAnalysisResponse:
    return analyze_requirement(request.message)
