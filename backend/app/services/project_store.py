import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.config import get_settings
from app.models import Project, ProjectSummary, Slide


PROJECT_FILE = "project.json"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def project_dir(project_id: str) -> Path:
    return get_settings().projects_dir / project_id


def project_file(project_id: str) -> Path:
    return project_dir(project_id) / PROJECT_FILE


def create_project(title: str) -> Project:
    project_id = str(uuid4())
    root = project_dir(project_id)
    (root / "source").mkdir(parents=True, exist_ok=True)
    (root / "slides").mkdir(parents=True, exist_ok=True)
    (root / "audio").mkdir(parents=True, exist_ok=True)
    (root / "subtitles").mkdir(parents=True, exist_ok=True)
    (root / "render").mkdir(parents=True, exist_ok=True)

    now = utc_now()
    project = Project(
        id=project_id,
        title=title,
        created_at=now,
        updated_at=now,
    )
    save_project(project)
    return project


def save_project(project: Project) -> None:
    project.updated_at = utc_now()
    path = project_file(project.id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        project.model_dump_json(indent=2),
        encoding="utf-8",
    )


def load_project(project_id: str) -> Project:
    path = project_file(project_id)
    if not path.exists():
        raise FileNotFoundError(f"Project not found: {project_id}")
    return Project.model_validate(json.loads(path.read_text(encoding="utf-8")))


def list_projects() -> list[ProjectSummary]:
    root = get_settings().projects_dir
    summaries: list[ProjectSummary] = []
    projects: list[Project] = []
    for path in root.glob(f"*/{PROJECT_FILE}"):
        project = Project.model_validate(json.loads(path.read_text(encoding="utf-8")))
        projects.append(project)

    for project in sorted(projects, key=lambda item: (item.pinned, item.updated_at), reverse=True):
        summaries.append(
            ProjectSummary(
                id=project.id,
                title=project.title,
                pinned=project.pinned,
                status=project.status,
                slide_count=len(project.slides),
                created_at=project.created_at,
                updated_at=project.updated_at,
            )
        )
    return summaries


def update_project_slides(
    project_id: str,
    source_file: str,
    slides: list[Slide],
    parse_warning: str | None = None,
) -> Project:
    project = load_project(project_id)
    project.source_file = source_file
    project.slides = slides
    project.parse_warning = parse_warning
    project.status = "parsed"
    save_project(project)
    return project


def update_project(
    project_id: str,
    *,
    title: str | None,
    pinned: bool | None,
) -> Project:
    project = load_project(project_id)
    if title is not None:
        cleaned_title = title.strip()
        if not cleaned_title:
            raise ValueError("Project title cannot be empty.")
        project.title = cleaned_title
    if pinned is not None:
        project.pinned = pinned
    save_project(project)
    return project


def update_slide(
    project_id: str,
    slide_index: int,
    *,
    title: str | None,
    narration_text: str | None,
    enabled: bool | None,
) -> Project:
    project = load_project(project_id)
    for slide in project.slides:
        if slide.index != slide_index:
            continue
        if title is not None:
            slide.title = title
        if narration_text is not None:
            if narration_text != slide.narration_text and slide.audio_path:
                slide.tts_status = "stale"
                slide.tts_error = None
                slide.subtitle_path = None
                slide.subtitles = []
                slide.timeline = None
            slide.narration_text = narration_text
        if enabled is not None:
            slide.enabled = enabled
        save_project(project)
        return project
    raise IndexError(f"Slide not found: {slide_index}")


def touch_project(project_id: str) -> Project:
    project = load_project(project_id)
    save_project(project)
    return project


def delete_project(project_id: str) -> None:
    root = get_settings().projects_dir.resolve()
    target = project_dir(project_id).resolve()
    if root not in target.parents and target != root:
        raise ValueError(f"Refusing to delete project outside storage root: {project_id}")
    if not target.exists():
        raise FileNotFoundError(f"Project not found: {project_id}")
    shutil.rmtree(target)
