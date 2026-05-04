import re
from pathlib import Path

from app.models import Project, Slide, SlideTimeline, SubtitleSegment
from app.services.project_store import load_project, project_dir, save_project


SENTENCE_PATTERN = re.compile(r"[^。！？!?；;\n]+[。！？!?；;]?|[^\n]+")


def generate_slide_subtitles(project_id: str, slide_index: int) -> Project:
    project = load_project(project_id)
    slide = _find_slide(project, slide_index)
    _update_slide_subtitles(project.id, slide)
    _update_project_timeline(project)
    save_project(project)
    return project


def generate_project_subtitles(project_id: str) -> Project:
    project = load_project(project_id)
    missing_audio = [
        slide.index
        for slide in project.slides
        if slide.enabled and (not slide.audio_duration_ms or not slide.audio_path)
    ]
    if missing_audio:
        missing = ", ".join(str(index) for index in missing_audio)
        raise ValueError(f"Cannot batch-generate subtitles because these slides have no audio: {missing}")

    for slide in project.slides:
        if not slide.enabled:
            continue
        _update_slide_subtitles(project.id, slide)
    _update_project_timeline(project)
    save_project(project)
    return project


def _find_slide(project: Project, slide_index: int) -> Slide:
    slide = next((item for item in project.slides if item.index == slide_index), None)
    if slide is None:
        raise IndexError(f"Slide not found: {slide_index}")
    return slide


def _update_slide_subtitles(project_id: str, slide: Slide) -> None:
    text = slide.narration_text.strip()
    if not text:
        raise ValueError("Narration text is empty.")
    if not slide.audio_duration_ms:
        raise ValueError("Audio duration is missing. Generate TTS first.")

    sentences = _split_sentences(text)
    slide.subtitles = _allocate_segments(sentences, slide.audio_duration_ms)
    subtitle_path = project_dir(project_id) / "subtitles" / f"slide-{slide.index:02d}.srt"
    subtitle_path.parent.mkdir(parents=True, exist_ok=True)
    subtitle_path.write_text(_to_srt(slide.subtitles), encoding="utf-8")
    slide.subtitle_path = f"/storage/projects/{project_id}/subtitles/{subtitle_path.name}"


def _update_project_timeline(project: Project) -> None:
    cursor = 0
    for slide in project.slides:
        duration = slide.audio_duration_ms or 0
        if not slide.enabled or duration <= 0:
            slide.timeline = None
            continue
        slide.timeline = SlideTimeline(
            start_ms=cursor,
            end_ms=cursor + duration,
            duration_ms=duration,
        )
        cursor += duration
    project.total_duration_ms = cursor


def _split_sentences(text: str) -> list[str]:
    normalized = re.sub(r"\s+", " ", text).strip()
    sentences = [match.group(0).strip() for match in SENTENCE_PATTERN.finditer(normalized)]
    return [sentence for sentence in sentences if sentence]


def _allocate_segments(sentences: list[str], duration_ms: int) -> list[SubtitleSegment]:
    if not sentences:
        return []

    weights = [max(1, len(re.sub(r"\s+", "", sentence))) for sentence in sentences]
    total_weight = sum(weights)
    cursor = 0
    segments: list[SubtitleSegment] = []

    for index, sentence in enumerate(sentences, start=1):
        if index == len(sentences):
            end_ms = duration_ms
        else:
            segment_duration = max(500, round(duration_ms * weights[index - 1] / total_weight))
            end_ms = min(duration_ms, cursor + segment_duration)
        if end_ms <= cursor:
            end_ms = min(duration_ms, cursor + 500)
        segments.append(
            SubtitleSegment(
                index=index,
                text=sentence,
                start_ms=cursor,
                end_ms=end_ms,
            )
        )
        cursor = end_ms

    return segments


def _to_srt(segments: list[SubtitleSegment]) -> str:
    blocks = []
    for segment in segments:
        blocks.append(
            "\n".join(
                [
                    str(segment.index),
                    f"{_format_srt_time(segment.start_ms)} --> {_format_srt_time(segment.end_ms)}",
                    segment.text,
                ]
            )
        )
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def _format_srt_time(ms: int) -> str:
    hours, remainder = divmod(ms, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    seconds, milliseconds = divmod(remainder, 1_000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{milliseconds:03d}"
