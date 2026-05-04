from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.models import DraftGenerationRequest, Project, ProjectSummary, ProjectUpdate, SlideUpdate, TtsGenerationRequest
from app.services.draft_generator import generate_project_drafts
from app.services.ppt_parser import create_placeholder_slide_images, export_slide_images, parse_pptx_text
from app.services.project_store import (
    create_project,
    delete_project,
    list_projects,
    load_project,
    project_dir,
    save_project,
    update_project,
    update_slide,
    update_project_slides,
    touch_project,
)
from app.services.subtitle_service import generate_project_subtitles, generate_slide_subtitles
from app.services.render_service import render_project_mp4
from app.services.tts_service import generate_project_tts, generate_slide_tts, list_tts_voices

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=list[ProjectSummary])
def get_projects() -> list[ProjectSummary]:
    return list_projects()


@router.get("/tts/voices", response_model=list[str])
def get_tts_voices() -> list[str]:
    return list_tts_voices()


@router.get("/{project_id}", response_model=Project)
def get_project(project_id: str) -> Project:
    try:
        return load_project(project_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/{project_id}", response_model=dict[str, str])
def remove_project(project_id: str) -> dict[str, str]:
    try:
        delete_project(project_id)
        return {"status": "deleted"}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch("/{project_id}", response_model=Project)
def patch_project(project_id: str, payload: ProjectUpdate) -> Project:
    try:
        return update_project(project_id, title=payload.title, pinned=payload.pinned)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/upload-pptx", response_model=Project)
async def upload_pptx(file: UploadFile = File(...)) -> Project:
    if not file.filename or not file.filename.lower().endswith(".pptx"):
        raise HTTPException(status_code=400, detail="Only .pptx files are supported in this prototype.")

    title = Path(file.filename).stem
    project = create_project(title=title)
    source_path = project_dir(project.id) / "source" / file.filename
    source_path.write_bytes(await file.read())

    slides = []
    try:
        slides = parse_pptx_text(source_path)
    except Exception as exc:
        project.status = "failed"
        project.parse_warning = str(exc)
        raise HTTPException(status_code=500, detail=f"Failed to parse PPTX: {exc}") from exc

    parse_warning = None
    try:
        slide_images = export_slide_images(source_path, project_dir(project.id) / "slides")
    except Exception as exc:
        parse_warning = f"真实 PPT 页面导出失败，已使用占位预览图：{exc}"
        slide_images = create_placeholder_slide_images(slides, project_dir(project.id) / "slides")

    for slide, image_path in zip(slides, slide_images):
        slide.image_path = f"/storage/projects/{project.id}/slides/{image_path.name}"

    return update_project_slides(project.id, str(source_path), slides, parse_warning=parse_warning)


@router.patch("/{project_id}/slides/{slide_index}", response_model=Project)
def patch_slide(project_id: str, slide_index: int, payload: SlideUpdate) -> Project:
    try:
        project = update_slide(
            project_id,
            slide_index,
            title=payload.title,
            narration_text=payload.narration_text,
            enabled=payload.enabled,
        )
        return touch_project(project.id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except IndexError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{project_id}/generate-drafts", response_model=Project)
def generate_drafts(project_id: str, payload: DraftGenerationRequest) -> Project:
    try:
        project = load_project(project_id)
        project = generate_project_drafts(
            project,
            mode=payload.mode,
            teaching_style=payload.teaching_style,
            target_audience=payload.target_audience,
        )
        save_project(project)
        return project
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to generate drafts: {exc}") from exc


@router.post("/{project_id}/slides/{slide_index}/generate-audio", response_model=Project)
def generate_slide_audio(project_id: str, slide_index: int, payload: TtsGenerationRequest) -> Project:
    try:
        generate_slide_tts(project_id, slide_index, voice=payload.voice)
        return load_project(project_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except IndexError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to generate audio: {exc}") from exc


@router.post("/{project_id}/generate-audio", response_model=Project)
def generate_project_audio(project_id: str, payload: TtsGenerationRequest) -> Project:
    try:
        return generate_project_tts(project_id, voice=payload.voice)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to generate project audio: {exc}") from exc


@router.post("/{project_id}/slides/{slide_index}/generate-subtitles", response_model=Project)
def generate_slide_subtitle_segments(project_id: str, slide_index: int) -> Project:
    try:
        return generate_slide_subtitles(project_id, slide_index)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except IndexError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to generate subtitles: {exc}") from exc


@router.post("/{project_id}/generate-subtitles", response_model=Project)
def generate_project_subtitle_segments(project_id: str) -> Project:
    try:
        return generate_project_subtitles(project_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to generate project subtitles: {exc}") from exc


@router.post("/{project_id}/render-mp4", response_model=Project)
def render_mp4(project_id: str) -> Project:
    try:
        return render_project_mp4(project_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to render MP4: {exc}") from exc
