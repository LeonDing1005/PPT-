from pathlib import Path
import shutil
import subprocess

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation

from app.models import Slide


def parse_pptx_text(pptx_path: Path) -> list[Slide]:
    presentation = Presentation(str(pptx_path))
    slides: list[Slide] = []

    for idx, slide in enumerate(presentation.slides, start=1):
        texts: list[str] = []
        title = ""

        if slide.shapes.title and getattr(slide.shapes.title, "text", ""):
            title = slide.shapes.title.text.strip()

        for shape in slide.shapes:
            if not hasattr(shape, "text"):
                continue
            text = shape.text.strip()
            if text:
                texts.append(text)

        raw_text = "\n".join(dict.fromkeys(texts))
        slides.append(Slide(index=idx, title=title, raw_text=raw_text, narration_text=raw_text))

    return slides


def export_slide_images(pptx_path: Path, output_dir: Path) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    if shutil.which("soffice"):
        return _export_with_libreoffice(pptx_path, output_dir)
    return _export_with_powerpoint(pptx_path, output_dir)


def _export_with_powerpoint(pptx_path: Path, output_dir: Path) -> list[Path]:
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    app = None
    presentation = None
    try:
        app = win32com.client.Dispatch("PowerPoint.Application")
        presentation = app.Presentations.Open(str(pptx_path.resolve()), WithWindow=False)
        exported: list[Path] = []
        for idx, slide in enumerate(presentation.Slides, start=1):
            path = output_dir / f"slide_{idx:03d}.png"
            slide.Export(str(path.resolve()), "PNG", 1920, 1080)
            exported.append(path)
        return exported
    finally:
        if presentation is not None:
            presentation.Close()
        if app is not None:
            app.Quit()
        pythoncom.CoUninitialize()


def _export_with_libreoffice(pptx_path: Path, output_dir: Path) -> list[Path]:
    pdf_dir = output_dir / "_pdf"
    pdf_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "soffice",
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(pdf_dir),
            str(pptx_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    pdf_path = pdf_dir / f"{pptx_path.stem}.pdf"
    if not pdf_path.exists():
        raise RuntimeError("LibreOffice did not produce a PDF file.")

    import fitz

    exported: list[Path] = []
    document = fitz.open(str(pdf_path))
    try:
        for idx, page in enumerate(document, start=1):
            pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
            path = output_dir / f"slide_{idx:03d}.png"
            pixmap.save(str(path))
            exported.append(path)
    finally:
        document.close()
    return exported


def create_placeholder_slide_images(slides: list[Slide], output_dir: Path) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    title_font = _load_font(44)
    body_font = _load_font(28)
    badge_font = _load_font(22)
    exported: list[Path] = []

    for slide in slides:
        image = Image.new("RGB", (1920, 1080), "#fff8ea")
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, 1920, 120), fill="#1f342f")
        draw.text((72, 36), f"第 {slide.index} 页", fill="#fff8ea", font=badge_font)

        draw.text((72, 180), (slide.title or "未识别标题")[:42], fill="#1f342f", font=title_font)

        y = 280
        for line in _wrap_text(slide.raw_text or "当前页未提取到文本。", 42)[:18]:
            draw.text((72, y), line, fill="#31433c", font=body_font)
            y += 44

        draw.rounded_rectangle((72, 940, 1848, 1012), radius=18, fill="#e7d3ad")
        draw.text((104, 962), "占位预览：未能调用 PowerPoint/LibreOffice 导出真实 PPT 页面", fill="#3d2f1a", font=badge_font)

        path = output_dir / f"slide_{slide.index:03d}.png"
        image.save(path)
        exported.append(path)

    return exported


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for candidate in [
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ]:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def _wrap_text(text: str, max_chars: int) -> list[str]:
    lines: list[str] = []
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue
        while len(stripped) > max_chars:
            lines.append(stripped[:max_chars])
            stripped = stripped[max_chars:]
        lines.append(stripped)
    return lines
