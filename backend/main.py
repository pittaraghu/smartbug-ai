import asyncio
import re
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

import models
from database import Base, engine, get_db
from schemas import BugCreate, BugRead, BugStatusUpdate, ProjectCreate, ProjectRead
from tester import run_automated_test
from ai_service import analyze_bug_with_ai, generate_fixed_html
from github_service import create_fix_pr

SCREENSHOTS_DIR = Path(__file__).resolve().parent / "screenshots"
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
REPOSITORY_ROOT = Path(__file__).resolve().parent.parent
HOTEL_DEMO_HTML = Path(r"C:\Users\raghu\OneDrive\Desktop\hotel demo\index.html")
CINEBOOK_DEMO_HTML = Path(r"C:\Users\raghu\OneDrive\Desktop\cinebook-demo\index.html")


def _get_local_html_path(target_url: str) -> Path:
    try:
        port = urlsplit(target_url).port
    except ValueError as error:
        raise ValueError("The target URL has an invalid port.") from error

    if port in {8001, 8765}:
        return REPOSITORY_ROOT / "demo-app" / "index.html"
    if port == 8002:
        return HOTEL_DEMO_HTML
    if port == 8003:
        return CINEBOOK_DEMO_HTML
    raise ValueError("The target URL port does not map to a supported local HTML file.")


def _ensure_project_local_file_path_column() -> None:
    if engine.dialect.name != "sqlite":
        return

    columns = {column["name"] for column in inspect(engine).get_columns("projects")}
    if "local_file_path" not in columns:
        with engine.begin() as connection:
            connection.execute(text(
                "ALTER TABLE projects ADD COLUMN local_file_path VARCHAR"
            ))


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    _ensure_project_local_file_path_column()
    yield


app = FastAPI(title="SmartBug AI Backend", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/screenshots", StaticFiles(directory=str(SCREENSHOTS_DIR)), name="screenshots")


@app.get("/")
def read_root():
    return {"status": "success", "message": "SmartBug AI Backend is running!"}


@app.post("/projects", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(project: ProjectCreate, db: Session = Depends(get_db)):
    db_project = models.Project(**project.model_dump())
    db.add(db_project)
    db.commit()
    db.refresh(db_project)
    return db_project


@app.get("/projects", response_model=list[ProjectRead])
def list_projects(db: Session = Depends(get_db)):
    return db.query(models.Project).order_by(models.Project.id).all()


@app.post("/projects/{project_id}/run-test")
async def run_project_test(project_id: int, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    try:
        result = await run_automated_test(project.target_url)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error

    if result["passed"]:
        return {"status": "passed", "message": "No bugs detected!"}

    analysis = await asyncio.to_thread(
        analyze_bug_with_ai,
        result["title"],
        result["error_log"],
        result["stack_trace"],
    )
    bug = models.Bug(
        project_id=project.id,
        title=result["title"],
        status="Open",
        error_log=result["error_log"],
        stack_trace=result["stack_trace"],
        screenshot_path=result["screenshot_path"],
        ai_explanation=analysis["explanation"],
        ai_root_cause=analysis["root_cause"],
        ai_code_fix=analysis["code_fix"],
    )
    db.add(bug)
    db.commit()
    db.refresh(bug)
    return bug


@app.post("/bugs", response_model=BugRead, status_code=status.HTTP_201_CREATED)
def create_bug(bug: BugCreate, db: Session = Depends(get_db)):
    if db.query(models.Project).filter(models.Project.id == bug.project_id).first() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    db_bug = models.Bug(**bug.model_dump())
    db.add(db_bug)
    db.commit()
    db.refresh(db_bug)
    return db_bug


@app.get("/bugs", response_model=list[BugRead])
def list_bugs(project_id: int | None = None, db: Session = Depends(get_db)):
    query = db.query(models.Bug)
    if project_id is not None:
        query = query.filter(models.Bug.project_id == project_id)
    return query.order_by(models.Bug.id).all()


@app.get("/bugs/{bug_id}", response_model=BugRead)
def get_bug(bug_id: int, db: Session = Depends(get_db)):
    bug = db.query(models.Bug).filter(models.Bug.id == bug_id).first()
    if bug is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bug not found")
    return bug


@app.post("/bugs/{bug_id}/analyze", response_model=BugRead)
async def analyze_bug(bug_id: int, db: Session = Depends(get_db)):
    bug = db.query(models.Bug).filter(models.Bug.id == bug_id).first()
    if bug is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bug not found")

    analysis = await asyncio.to_thread(
        analyze_bug_with_ai,
        bug.title,
        bug.error_log,
        bug.stack_trace or "",
    )
    bug.ai_explanation = analysis["explanation"]
    bug.ai_root_cause = analysis["root_cause"]
    bug.ai_code_fix = analysis["code_fix"]
    db.commit()
    db.refresh(bug)
    return bug


@app.post("/bugs/{bug_id}/create-pr")
async def create_bug_fix_pr(bug_id: int, db: Session = Depends(get_db)):
    bug = db.query(models.Bug).filter(models.Bug.id == bug_id).first()
    if bug is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bug not found")

    project = db.query(models.Project).filter(models.Project.id == bug.project_id).first()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    if not project.github_repo:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This project does not have a GitHub repository configured.",
        )

    try:
        pr_url = await asyncio.to_thread(
            create_fix_pr,
            project.github_repo,
            bug.id,
            bug.title,
            bug.ai_explanation or "AI explanation is not available yet.",
            bug.ai_code_fix or "AI code fix is not available yet.",
        )
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(error)) from error

    bug.pr_url = pr_url
    db.commit()
    db.refresh(bug)
    return {"pr_url": pr_url}


@app.post("/bugs/{bug_id}/apply-fix")
async def apply_ai_fix(bug_id: int, db: Session = Depends(get_db)):
    bug = db.query(models.Bug).filter(models.Bug.id == bug_id).first()
    if bug is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bug not found")

    project = db.query(models.Project).filter(models.Project.id == bug.project_id).first()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    try:
        html_path = (
            Path(project.local_file_path)
            if project.local_file_path
            else _get_local_html_path(project.target_url)
        )
        file_content = html_path.read_text(encoding="utf-8")
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error
    except OSError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Local HTML file could not be read: {html_path}",
        ) from error

    try:
        fixed_html = await asyncio.to_thread(
            generate_fixed_html,
            file_content,
            bug.error_log or bug.title,
            bug.ai_code_fix or "",
        )
    except RuntimeError as error:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(error)) from error

    if not re.search(r"<!doctype\s+html|<html\b", fixed_html, re.IGNORECASE):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="AI response was not a complete HTML document.",
        )

    try:
        html_path.write_text(fixed_html, encoding="utf-8")
    except OSError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Local HTML file could not be written: {html_path}",
        ) from error

    return {
        "status": "applied",
        "message": "AI fix applied to local file. Click Retest to verify.",
    }


@app.patch("/bugs/{bug_id}/status", response_model=BugRead)
def update_bug_status(
    bug_id: int,
    update: BugStatusUpdate,
    db: Session = Depends(get_db),
):
    bug = db.query(models.Bug).filter(models.Bug.id == bug_id).first()
    if bug is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bug not found")
    bug.status = update.status
    db.commit()
    db.refresh(bug)
    return bug


@app.post("/bugs/{bug_id}/retest")
async def retest_bug(bug_id: int, db: Session = Depends(get_db)):
    bug = db.query(models.Bug).filter(models.Bug.id == bug_id).first()
    if bug is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bug not found")

    project = db.query(models.Project).filter(models.Project.id == bug.project_id).first()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    try:
        result = await run_automated_test(project.target_url)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error

    if result["passed"]:
        bug.status = "Closed"
        db.commit()
        db.refresh(bug)
        return bug

    bug.status = "Open"
    bug.title = result["title"]
    bug.error_log = result["error_log"]
    bug.stack_trace = result["stack_trace"]
    bug.screenshot_path = result["screenshot_path"]
    db.commit()
    db.refresh(bug)
    return {
        "passed": False,
        "bug": jsonable_encoder(bug),
        **result,
    }