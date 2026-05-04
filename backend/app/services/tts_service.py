import asyncio
import struct
from pathlib import Path

import edge_tts

from app.models import Project, Slide
from app.services.project_store import load_project, project_dir, save_project, utc_now


DEFAULT_TTS_VOICE = "zh-CN-XiaoxiaoNeural"
AVAILABLE_TTS_VOICES = [
    "zh-CN-XiaoxiaoNeural",
    "zh-CN-YunxiNeural",
    "zh-CN-YunjianNeural",
    "zh-CN-XiaoyiNeural",
]


def list_tts_voices() -> list[str]:
    return AVAILABLE_TTS_VOICES


def generate_slide_tts(project_id: str, slide_index: int, *, voice: str | None) -> Slide:
    project = load_project(project_id)
    slide = next((item for item in project.slides if item.index == slide_index), None)
    if slide is None:
        raise IndexError(f"Slide not found: {slide_index}")

    narration = slide.narration_text.strip()
    if not narration:
        raise ValueError("Narration text is empty.")

    selected_voice = voice or slide.tts_voice or DEFAULT_TTS_VOICE
    if selected_voice not in AVAILABLE_TTS_VOICES:
        raise ValueError(f"Unsupported TTS voice: {selected_voice}")

    slide.tts_status = "generating"
    slide.tts_error = None
    slide.tts_voice = selected_voice
    save_project(project)

    output_dir = project_dir(project_id) / "audio"
    output_dir.mkdir(parents=True, exist_ok=True)
    generated_at = utc_now()
    timestamp = generated_at.strftime("%Y%m%d%H%M%S%f")
    output_path = output_dir / f"slide-{slide_index:02d}-{timestamp}.mp3"

    try:
        asyncio.run(_synthesize_to_file(narration, selected_voice, output_path))
        duration_ms = _estimate_mp3_duration_ms(output_path)
    except Exception as exc:
        slide.tts_status = "failed"
        slide.tts_error = str(exc)
        slide.tts_updated_at = utc_now()
        save_project(project)
        raise

    slide.audio_path = f"/storage/projects/{project_id}/audio/{output_path.name}"
    slide.audio_duration_ms = duration_ms
    slide.tts_status = "ready"
    slide.tts_error = None
    slide.tts_updated_at = generated_at
    save_project(project)
    return slide


def generate_project_tts(project_id: str, *, voice: str | None) -> Project:
    project = load_project(project_id)
    slide_indexes = [slide.index for slide in project.slides if slide.enabled]

    for slide_index in slide_indexes:
        current_project = load_project(project_id)
        slide = next((item for item in current_project.slides if item.index == slide_index), None)
        if slide is None:
            continue
        if not slide.narration_text.strip():
            slide.tts_status = "failed"
            slide.tts_error = "Narration text is empty."
            slide.tts_updated_at = utc_now()
            save_project(current_project)
            continue
        try:
            generate_slide_tts(project_id, slide_index, voice=voice)
        except Exception:
            # generate_slide_tts records the per-slide failure; keep the batch moving.
            continue

    return load_project(project_id)


async def _synthesize_to_file(text: str, voice: str, output_path: Path) -> None:
    communicator = edge_tts.Communicate(text=text, voice=voice)
    await communicator.save(str(output_path))


def _estimate_mp3_duration_ms(path: Path) -> int | None:
    try:
        with path.open("rb") as file:
            data = file.read()
        if not data.startswith(b"ID3"):
            return _estimate_from_frames(data)
        tag_size = _syncsafe_to_int(data[6:10])
        return _estimate_from_frames(data[10 + tag_size :])
    except Exception:
        return None


def _estimate_from_frames(data: bytes) -> int | None:
    index = 0
    total_samples = 0
    sample_rate = None
    while index + 4 <= len(data):
        header = data[index : index + 4]
        if header[0] != 0xFF or (header[1] & 0xE0) != 0xE0:
            index += 1
            continue
        bitrate, frame_sample_rate, frame_length, samples_per_frame = _parse_mp3_header(header)
        if not bitrate or not frame_sample_rate or not frame_length or not samples_per_frame:
            index += 1
            continue
        sample_rate = frame_sample_rate
        total_samples += samples_per_frame
        index += frame_length
    if not total_samples or not sample_rate:
        return None
    return int(total_samples * 1000 / sample_rate)


def _parse_mp3_header(header: bytes) -> tuple[int | None, int | None, int | None, int | None]:
    bits = struct.unpack(">I", header)[0]
    version_id = (bits >> 19) & 0b11
    layer_bits = (bits >> 17) & 0b11
    bitrate_index = (bits >> 12) & 0b1111
    sample_rate_index = (bits >> 10) & 0b11
    padding = (bits >> 9) & 0b1

    if version_id == 0b01 or layer_bits != 0b01 or bitrate_index in (0, 0b1111) or sample_rate_index == 0b11:
        return None, None, None, None

    version_key = {0b11: "1", 0b10: "2", 0b00: "2.5"}.get(version_id)
    bitrate_table = {
        "1": [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0],
        "2": [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0],
        "2.5": [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0],
    }
    sample_rate_table = {
        "1": [44100, 48000, 32000, 0],
        "2": [22050, 24000, 16000, 0],
        "2.5": [11025, 12000, 8000, 0],
    }

    bitrate_kbps = bitrate_table[version_key][bitrate_index]
    sample_rate = sample_rate_table[version_key][sample_rate_index]
    if not bitrate_kbps or not sample_rate:
        return None, None, None, None

    samples_per_frame = 1152 if version_key == "1" else 576
    coefficient = 144 if version_key == "1" else 72
    frame_length = int((coefficient * bitrate_kbps * 1000) / sample_rate + padding)
    return bitrate_kbps, sample_rate, frame_length, samples_per_frame


def _syncsafe_to_int(value: bytes) -> int:
    if len(value) != 4:
        return 0
    result = 0
    for part in value:
        result = (result << 7) | (part & 0x7F)
    return result
