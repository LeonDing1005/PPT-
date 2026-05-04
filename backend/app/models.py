from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


ProjectStatus = Literal["draft", "parsed", "failed"]
TtsStatus = Literal["idle", "generating", "ready", "failed", "stale"]


class SubtitleSegment(BaseModel):
    index: int
    text: str
    start_ms: int
    end_ms: int


class SlideTimeline(BaseModel):
    start_ms: int = 0
    end_ms: int = 0
    duration_ms: int = 0


class Slide(BaseModel):
    index: int
    title: str = ""
    raw_text: str = ""
    narration_text: str = ""
    notes: str = ""
    image_path: str | None = None
    audio_path: str | None = None
    tts_status: TtsStatus = "idle"
    tts_voice: str | None = None
    audio_duration_ms: int | None = None
    tts_error: str | None = None
    tts_updated_at: datetime | None = None
    subtitle_path: str | None = None
    subtitles: list[SubtitleSegment] = Field(default_factory=list)
    timeline: SlideTimeline | None = None
    enabled: bool = True


class SlideUpdate(BaseModel):
    title: str | None = None
    narration_text: str | None = None
    enabled: bool | None = None


class ProjectUpdate(BaseModel):
    title: str | None = None
    pinned: bool | None = None


class Project(BaseModel):
    id: str
    title: str
    pinned: bool = False
    status: ProjectStatus = "draft"
    source_file: str | None = None
    parse_warning: str | None = None
    slides: list[Slide] = []
    total_duration_ms: int | None = None
    render_path: str | None = None
    render_status: Literal["idle", "rendering", "ready", "failed"] = "idle"
    render_error: str | None = None
    render_updated_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class DraftGenerationRequest(BaseModel):
    mode: Literal["mock", "deepseek"] | None = None
    teaching_style: str = "清晰、自然、适合微课口播"
    target_audience: str = "通用学习者"


class TtsGenerationRequest(BaseModel):
    voice: str | None = None


class ProjectSummary(BaseModel):
    id: str
    title: str
    pinned: bool = False
    status: ProjectStatus
    slide_count: int
    created_at: datetime
    updated_at: datetime
