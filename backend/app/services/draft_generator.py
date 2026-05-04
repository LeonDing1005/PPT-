import json
from typing import Any

import httpx

from app.config import get_settings
from app.models import Project, Slide


def generate_project_drafts(
    project: Project,
    *,
    mode: str | None,
    teaching_style: str,
    target_audience: str,
) -> Project:
    provider = mode or get_settings().llm_provider
    if provider == "mock":
        return _generate_mock_drafts(project, teaching_style=teaching_style)
    if provider == "deepseek":
        return _generate_deepseek_drafts(
            project,
            teaching_style=teaching_style,
            target_audience=target_audience,
        )
    raise ValueError(f"Unsupported LLM provider: {provider}")


def _generate_mock_drafts(project: Project, *, teaching_style: str) -> Project:
    for slide in project.slides:
        inferred_title = slide.title or _infer_title_from_text(slide.raw_text, slide.index)
        slide.title = inferred_title
        core_text = slide.raw_text.strip() or "这一页主要用于承接课程内容。"
        slide.narration_text = (
            f"这一页我们重点学习“{inferred_title}”。"
            f"请先观察页面中的关键信息：{core_text[:180]}。"
            f"讲解时要突出重点，控制节奏，并用简洁语言帮助学生建立理解。"
        )
    return project


def _generate_deepseek_drafts(
    project: Project,
    *,
    teaching_style: str,
    target_audience: str,
) -> Project:
    settings = get_settings()
    if not settings.deepseek_api_key:
        raise RuntimeError("DEEPSEEK_API_KEY is not configured.")

    payload = {
        "model": settings.deepseek_model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "你是一名资深教研员和微课脚本导演。"
                    "你需要根据 PPT 每页提取出的文本，识别每页标题，并生成适合教师口播的微课讲稿。"
                    "必须输出严格 JSON，不要输出 Markdown，不要输出解释。"
                ),
            },
            {
                "role": "user",
                "content": _build_prompt(project, teaching_style, target_audience),
            },
        ],
        "stream": False,
        "response_format": {"type": "json_object"},
    }

    response = httpx.post(
        f"{settings.deepseek_base_url.rstrip('/')}/chat/completions",
        headers={
            "Authorization": f"Bearer {settings.deepseek_api_key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=90,
    )
    response.raise_for_status()
    data = response.json()
    content = data["choices"][0]["message"]["content"]
    generated = _loads_json_object(content)

    course_title = generated.get("course_title")
    if isinstance(course_title, str) and course_title.strip():
        project.title = course_title.strip()

    slide_map = {
        int(item["slide_index"]): item
        for item in generated.get("slides", [])
        if isinstance(item, dict) and str(item.get("slide_index", "")).isdigit()
    }
    for slide in project.slides:
        item = slide_map.get(slide.index)
        if not item:
            continue
        inferred_title = item.get("inferred_title")
        narration = item.get("narration_draft")
        if isinstance(inferred_title, str) and inferred_title.strip():
            slide.title = inferred_title.strip()
        if isinstance(narration, str) and narration.strip():
            slide.narration_text = narration.strip()
    return project


def _build_prompt(project: Project, teaching_style: str, target_audience: str) -> str:
    slides_payload = [
        {
            "slide_index": slide.index,
            "existing_title": slide.title,
            "raw_text": slide.raw_text[:1800],
        }
        for slide in project.slides
        if slide.enabled
    ]
    return json.dumps(
        {
            "task": "根据 PPT 页面文本识别课程标题、每页标题，并生成每页微课口播讲稿初稿。",
            "requirements": [
                "不要简单朗读 PPT 原文，要像教师讲解。",
                "每页讲稿建议 80 到 180 个中文字符，页面信息少时可适当补充过渡语。",
                "标题要简短明确，不能识别时根据页面作用推断，例如课程导入、知识讲解、课堂练习、总结提升。",
                "讲稿要适合后续 TTS 配音，避免复杂括号、表格符号和过长句。",
            ],
            "output_schema": {
                "course_title": "string",
                "slides": [
                    {
                        "slide_index": 1,
                        "inferred_title": "string",
                        "slide_role": "opening | concept | example | practice | summary | transition | other",
                        "narration_draft": "string",
                    }
                ],
            },
            "project_title": project.title,
            "teaching_style": teaching_style,
            "target_audience": target_audience,
            "slides": slides_payload,
        },
        ensure_ascii=False,
    )


def _loads_json_object(content: str) -> dict[str, Any]:
    text = content.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    return json.loads(text)


def _infer_title_from_text(text: str, index: int) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if 2 <= len(stripped) <= 28:
            return stripped
    return f"第 {index} 页讲解"
