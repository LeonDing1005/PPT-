# 微课自动制作工具

本项目是一个本地运行的微课生成工具：上传 PPTX 后，可以按页编辑讲稿、批量生成 TTS 配音、生成字幕和页面级时间轴，并使用 FFmpeg 导出 MP4。

## 功能

- 上传 PPTX 并解析页面文本和缩略图
- 项目列表管理、重命名、置顶、删除
- 按页编辑标题和讲稿，支持自动保存
- 单页/批量生成配音
- 单页/批量生成字幕和整项目时间轴
- 合成并导出 MP4

## 环境要求

- Windows 10/11
- Python 3.11 或更高版本
- Node.js 20 或更高版本
- FFmpeg，导出 MP4 时需要

## 安装 FFmpeg

Windows 可以用 winget 安装：

```powershell
winget install Gyan.FFmpeg
```

安装后确认命令可用：

```powershell
ffmpeg -version
```

如果 `ffmpeg` 不在 PATH 中，请在 `backend/.env` 里配置完整路径，例如：

```env
FFMPEG_PATH=C:/Users/YourName/AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe/ffmpeg-8.1-full_build/bin/ffmpeg.exe
```

## 本地启动

### 1. 后端

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

后端健康检查：

```text
http://localhost:8000/health
```

### 2. 前端

另开一个 PowerShell：

```powershell
cd frontend
npm install
npm run dev
```

前端访问：

```text
http://localhost:5173
```

## LLM 配置

默认使用 `mock` 模式，不需要 API Key。如果要使用 DeepSeek 生成讲稿，在 `backend/.env` 中配置：

```env
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=你的 API Key
```

不要把真实 `.env` 提交到 GitHub。

## 目录说明

- `backend/`：FastAPI 后端
- `frontend/`：React + Vite 前端
- `scripts/`：本地启动脚本
- `docs/`：项目说明文档
- `storage/`：本地生成数据目录，默认不会提交到 GitHub

## 上传到 GitHub

```powershell
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/你的用户名/你的仓库名.git
git push -u origin main
```

建议先创建私有仓库，确认没有提交本地 PPT、生成音频、视频或 API Key 后再公开。
