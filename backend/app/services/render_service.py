import shutil
import subprocess
from pathlib import Path

from app.config import get_settings
from app.models import Project, Slide
from app.services.project_store import load_project, project_dir, save_project, utc_now


def render_project_mp4(project_id: str) -> Project:
    settings = get_settings()
    project = load_project(project_id)
    _validate_project(project)

    ffmpeg = Path(settings.ffmpeg_path)
    if not ffmpeg.exists():
        raise FileNotFoundError(f"FFmpeg not found: {ffmpeg}")

    render_dir = project_dir(project_id) / "render"
    render_dir.mkdir(parents=True, exist_ok=True)
    output_path = render_dir / "final.mp4"

    project.render_status = "rendering"
    project.render_error = None
    save_project(project)

    work_dir = render_dir / "_work"
    if work_dir.exists():
        shutil.rmtree(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)

    try:
        segments = []
        for index, slide in enumerate([item for item in project.slides if item.enabled], start=1):
            segment_path = work_dir / f"segment-{index:03d}.mp4"
            subtitle_path = _subtitle_file(project_id, slide)
            _render_slide_segment(
                ffmpeg,
                slide,
                subtitle_path,
                segment_path,
            )
            segments.append(segment_path)

        concat_list = work_dir / "concat.txt"
        concat_list.write_text(
            "\n".join(f"file '{segment.resolve().as_posix()}'" for segment in segments),
            encoding="utf-8",
        )

        subprocess.run(
            [
                str(ffmpeg),
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_list),
                "-c",
                "copy",
                str(output_path),
            ],
            check=True,
            capture_output=True,
            text=True,
        )

    except subprocess.CalledProcessError as exc:
        project.render_status = "failed"
        project.render_error = exc.stderr or exc.stdout or str(exc)
        project.render_updated_at = utc_now()
        save_project(project)
        raise RuntimeError(project.render_error) from exc
    except Exception as exc:
        project.render_status = "failed"
        project.render_error = str(exc)
        project.render_updated_at = utc_now()
        save_project(project)
        raise

    project.render_path = f"/storage/projects/{project_id}/render/{output_path.name}"
    project.render_status = "ready"
    project.render_error = None
    project.render_updated_at = utc_now()
    save_project(project)
    return load_project(project_id)


def _validate_project(project: Project) -> None:
    missing_audio = [slide.index for slide in project.slides if slide.enabled and not slide.audio_path]
    if missing_audio:
        raise ValueError(f"Missing audio on slides: {', '.join(map(str, missing_audio))}")
    missing_subtitles = [slide.index for slide in project.slides if slide.enabled and not slide.subtitle_path]
    if missing_subtitles:
        raise ValueError(f"Missing subtitles on slides: {', '.join(map(str, missing_subtitles))}")


def _subtitle_file(project_id: str, slide: Slide) -> Path:
    return project_dir(project_id) / "subtitles" / Path(slide.subtitle_path or "").name


def _render_slide_segment(ffmpeg: Path, slide: Slide, subtitle_path: Path, output_path: Path) -> None:
    if not slide.image_path or not slide.audio_path:
        raise ValueError(f"Slide {slide.index} is missing image or audio.")
    if not slide.audio_duration_ms:
        raise ValueError(f"Slide {slide.index} is missing audio duration.")

    image_input = _project_storage_path(slide.image_path)
    audio_input = _project_storage_path(slide.audio_path)
    subtitle_input = _escape_filter_path(subtitle_path.resolve())
    duration_seconds = f"{slide.audio_duration_ms / 1000:.3f}"

    if not Path(image_input).exists():
        raise FileNotFoundError(f"Image not found: {image_input}")
    if not Path(audio_input).exists():
        raise FileNotFoundError(f"Audio not found: {audio_input}")
    if not subtitle_path.exists():
        raise FileNotFoundError(f"Subtitle not found: {subtitle_path}")

    filter_graph = (
        "[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,"
        "pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=black,"
        f"subtitles='{subtitle_input}'"
        "[v]"
    )

    subprocess.run(
        [
            str(ffmpeg),
            "-y",
            "-loop",
            "1",
            "-framerate",
            "30",
            "-i",
            image_input,
            "-i",
            audio_input,
            "-t",
            duration_seconds,
            "-vf",
            filter_graph,
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "libx264",
            "-tune",
            "stillimage",
            "-r",
            "30",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-pix_fmt",
            "yuv420p",
            str(output_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )


def _project_storage_path(path: str) -> str:
    if not path.startswith("/storage/projects/"):
        raise ValueError(f"Unsupported project asset path: {path}")
    storage_root = get_settings().storage_root
    relative = path.removeprefix("/storage/")
    return str(storage_root / Path(relative))


def _escape_filter_path(path: Path) -> str:
    escaped = path.as_posix().replace("\\", "/")
    escaped = escaped.replace(":", "\\:")
    escaped = escaped.replace("'", "\\'")
    return escaped
