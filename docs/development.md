# 开发说明

## API

### 健康检查

```http
GET /health
```

### 上传 PPTX 并创建项目

```http
POST /projects/upload-pptx
Content-Type: multipart/form-data
```

字段：

- `file`：`.pptx` 文件

### 获取项目列表

```http
GET /projects
```

### 获取项目详情

```http
GET /projects/{project_id}
```

## 本地存储约定

```text
storage/
  projects/
    {project_id}/
      source/
      slides/
      audio/
      subtitles/
      render/
      project.json
```

## 当前实现边界

- 当前只解析 PPTX 文本，暂未导出页面图片。
- 当前未接入 LLM、TTS、字幕和 FFmpeg。
- 当前前端文本框为只读，下一步会改为可编辑讲稿区。
