import { useEffect, useRef, useState } from "react";

import {
  assetUrl,
  deleteProject,
  generateDrafts,
  generateProjectAudio,
  generateProjectSubtitles,
  generateSlideAudio,
  generateSlideSubtitles,
  getProject,
  listProjects,
  listTtsVoices,
  renderProjectMp4,
  refreshAssetUrl,
  updateProject,
  updateSlide,
  uploadPptx,
} from "./api/client";
import type { Project, ProjectSummary, Slide } from "./types";
import { formatRelativeTime } from "./utils/time";

function SlideImage({
  path,
  alt,
  fallback,
}: {
  path: string | null;
  alt: string;
  fallback: string;
}) {
  const [failed, setFailed] = useState(false);
  const src = assetUrl(path);

  useEffect(() => {
    setFailed(false);
  }, [path]);

  if (!src || failed) {
    return <div className="image-fallback">{fallback}</div>;
  }

  return <img src={src} alt={alt} onError={() => setFailed(true)} />;
}

function formatMs(ms: number | null | undefined): string {
  if (!ms || ms < 0) {
    return "00:00.000";
  }
  const minutes = Math.floor(ms / 60000);
  const seconds = Math.floor((ms % 60000) / 1000);
  const milliseconds = ms % 1000;
  return `${minutes.toString().padStart(2, "0")}:${seconds.toString().padStart(2, "0")}.${milliseconds
    .toString()
    .padStart(3, "0")}`;
}

export function App() {
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [activeProject, setActiveProject] = useState<Project | null>(null);
  const [selectedSlideIndex, setSelectedSlideIndex] = useState<number | null>(null);
  const [draftTitle, setDraftTitle] = useState("");
  const [draftNarration, setDraftNarration] = useState("");
  const [targetAudience, setTargetAudience] = useState("通用学习者");
  const [teachingStyle, setTeachingStyle] = useState("清晰、自然、适合微课口播");
  const [ttsVoices, setTtsVoices] = useState<string[]>([]);
  const [selectedVoice, setSelectedVoice] = useState("zh-CN-XiaoxiaoNeural");
  const [isUploading, setIsUploading] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [isGeneratingAudio, setIsGeneratingAudio] = useState(false);
  const [isGeneratingProjectAudio, setIsGeneratingProjectAudio] = useState(false);
  const [isGeneratingSubtitles, setIsGeneratingSubtitles] = useState(false);
  const [isGeneratingProjectSubtitles, setIsGeneratingProjectSubtitles] = useState(false);
  const [subtitleNotice, setSubtitleNotice] = useState<string | null>(null);
  const [isRenderingMp4, setIsRenderingMp4] = useState(false);
  const [openProjectMenuId, setOpenProjectMenuId] = useState<string | null>(null);
  const [saveState, setSaveState] = useState<"idle" | "dirty" | "saving" | "saved">("idle");
  const [error, setError] = useState<string | null>(null);
  const saveRequestId = useRef(0);

  const selectedSlide = activeProject?.slides.find((slide) => slide.index === selectedSlideIndex) ?? null;

  async function refreshProjects() {
    setProjects(await listProjects());
  }

  useEffect(() => {
    refreshProjects().catch((err: unknown) => {
      setError(err instanceof Error ? err.message : "无法加载项目列表");
    });
    listTtsVoices()
      .then((voices) => {
        setTtsVoices(voices);
        if (voices[0]) {
          setSelectedVoice(voices[0]);
        }
      })
      .catch(() => {
        setTtsVoices([]);
      });
  }, []);

  function applyProject(project: Project) {
    setActiveProject(project);
    const slide = project.slides.find((item) => item.index === selectedSlideIndex) ?? project.slides[0] ?? null;
    setSelectedSlideIndex(slide?.index ?? null);
    setDraftTitle(slide?.title || "");
    setDraftNarration(slide?.narration_text || slide?.raw_text || "");
    setSelectedVoice(slide?.tts_voice || ttsVoices[0] || "zh-CN-XiaoxiaoNeural");
    setSaveState("idle");
  }

  async function handleUpload(file: File) {
    setIsUploading(true);
    setError(null);
    try {
      const project = await uploadPptx(file);
      applyProject(project);
      await refreshProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : "上传失败");
    } finally {
      setIsUploading(false);
    }
  }

  async function openProject(projectId: string) {
    setError(null);
    try {
      applyProject(await getProject(projectId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "打开项目失败");
    }
  }

  async function removeProject(projectId: string) {
    const confirmed = window.confirm("确定删除这个项目吗？此操作会删除项目及其所有生成内容。");
    if (!confirmed) return;

    setError(null);
    setOpenProjectMenuId(null);
    try {
      await deleteProject(projectId);
      await refreshProjects();
      if (activeProject?.id === projectId) {
        setActiveProject(null);
        setSelectedSlideIndex(null);
        setDraftTitle("");
        setDraftNarration("");
        setSaveState("idle");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "删除项目失败");
    }
  }

  async function toggleProjectPinned(project: ProjectSummary) {
    setError(null);
    setOpenProjectMenuId(null);
    try {
      const updatedProject = await updateProject(project.id, { pinned: !project.pinned });
      if (activeProject?.id === project.id) {
        applyProject(updatedProject);
      }
      await refreshProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : "置顶项目失败");
    }
  }

  async function renameProject(project: ProjectSummary) {
    const nextTitle = window.prompt("请输入新的项目名称", project.title);
    if (nextTitle === null) return;

    setError(null);
    setOpenProjectMenuId(null);
    try {
      const updatedProject = await updateProject(project.id, { title: nextTitle });
      if (activeProject?.id === project.id) {
        applyProject(updatedProject);
      }
      await refreshProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : "重命名项目失败");
    }
  }

  function selectSlide(slide: Slide) {
    setSelectedSlideIndex(slide.index);
    setDraftTitle(slide.title || "");
    setDraftNarration(slide.narration_text || slide.raw_text);
    setSelectedVoice(slide.tts_voice || ttsVoices[0] || "zh-CN-XiaoxiaoNeural");
    setSaveState("idle");
  }

  async function saveSelectedSlide() {
    if (!activeProject || !selectedSlide) return;

    const requestId = ++saveRequestId.current;
    setIsSaving(true);
    setSaveState("saving");
    setError(null);
    try {
      const project = await updateSlide(activeProject.id, selectedSlide.index, {
        title: draftTitle.trim(),
        narration_text: draftNarration,
      });
      if (requestId !== saveRequestId.current) {
        return;
      }
      applyProject(project);
      setSaveState("saved");
      await refreshProjects();
    } catch (err) {
      if (requestId !== saveRequestId.current) {
        return;
      }
      setError(err instanceof Error ? err.message : "保存失败");
      setSaveState("dirty");
    } finally {
      if (requestId === saveRequestId.current) {
        setIsSaving(false);
      }
    }
  }

  useEffect(() => {
    if (!selectedSlide) return;
    const titleChanged = draftTitle !== (selectedSlide.title || "");
    const narrationChanged = draftNarration !== (selectedSlide.narration_text || "");
    setSaveState(titleChanged || narrationChanged ? "dirty" : "idle");
  }, [draftNarration, draftTitle, selectedSlide]);

  useEffect(() => {
    if (!activeProject || !selectedSlide) return;

    const titleChanged = draftTitle !== (selectedSlide.title || "");
    const narrationChanged = draftNarration !== (selectedSlide.narration_text || "");
    if (!titleChanged && !narrationChanged) {
      return;
    }

    const timer = window.setTimeout(() => {
      void saveSelectedSlide();
    }, 900);

    return () => window.clearTimeout(timer);
  }, [activeProject, selectedSlide, draftTitle, draftNarration]);

  async function handleGenerateDrafts(mode: "mock" | "deepseek") {
    if (!activeProject) return;

    setIsGenerating(true);
    setError(null);
    try {
      const project = await generateDrafts(activeProject.id, {
        mode,
        teaching_style: teachingStyle,
        target_audience: targetAudience,
      });
      applyProject(project);
      await refreshProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : "生成初稿失败");
    } finally {
      setIsGenerating(false);
    }
  }

  async function saveCurrentSlideIfNeeded(): Promise<void> {
    if (!activeProject || !selectedSlide) return;
    const titleChanged = draftTitle !== (selectedSlide.title || "");
    const narrationChanged = draftNarration !== (selectedSlide.narration_text || "");
    if (!titleChanged && !narrationChanged) return;

    const project = await updateSlide(activeProject.id, selectedSlide.index, {
      title: draftTitle.trim(),
      narration_text: draftNarration,
    });
    applyProject(project);
  }

  async function handleGenerateAudio() {
    if (!activeProject || !selectedSlide) return;

    setIsGeneratingAudio(true);
    setError(null);
    try {
      await saveCurrentSlideIfNeeded();
      const project = await generateSlideAudio(activeProject.id, selectedSlide.index, {
        voice: selectedVoice,
      });
      applyProject(project);
      await refreshProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : "生成配音失败");
    } finally {
      setIsGeneratingAudio(false);
    }
  }

  async function handleGenerateProjectAudio() {
    if (!activeProject) return;

    setIsGeneratingProjectAudio(true);
    setError(null);
    try {
      await saveCurrentSlideIfNeeded();
      const project = await generateProjectAudio(activeProject.id, {
        voice: selectedVoice,
      });
      applyProject(project);
      await refreshProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : "鎵归噺鐢熸垚閰嶉煶澶辫触");
    } finally {
      setIsGeneratingProjectAudio(false);
    }
  }

  async function handleGenerateSubtitles() {
    if (!activeProject || !selectedSlide) return;

    setIsGeneratingSubtitles(true);
    setError(null);
    setSubtitleNotice(null);
    try {
      await saveCurrentSlideIfNeeded();
      const project = await generateSlideSubtitles(activeProject.id, selectedSlide.index);
      applyProject(project);
      await refreshProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : "鐢熸垚瀛楀箷澶辫触");
    } finally {
      setIsGeneratingSubtitles(false);
    }
  }

  async function handleGenerateProjectSubtitles() {
    if (!activeProject) return;
    const missingAudioSlides = activeProject.slides
      .filter((slide) => slide.enabled && !slide.audio_duration_ms)
      .map((slide) => slide.index);
    if (missingAudioSlides.length > 0) {
      setSubtitleNotice(`请先为这些页面生成配音：第 ${missingAudioSlides.join("、")} 页`);
      return;
    }

    setIsGeneratingProjectSubtitles(true);
    setError(null);
    setSubtitleNotice(null);
    try {
      await saveCurrentSlideIfNeeded();
      const project = await generateProjectSubtitles(activeProject.id);
      applyProject(project);
      await refreshProjects();
    } catch (err) {
      setSubtitleNotice(err instanceof Error ? err.message : "批量生成字幕失败");
    } finally {
      setIsGeneratingProjectSubtitles(false);
    }
  }

  async function handleRenderMp4() {
    if (!activeProject) return;

    setIsRenderingMp4(true);
    setError(null);
    try {
      await saveCurrentSlideIfNeeded();
      const project = await renderProjectMp4(activeProject.id);
      applyProject(project);
      await refreshProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : "导出 MP4 失败");
    } finally {
      setIsRenderingMp4(false);
    }
  }

  return (
    <main className="shell">
      <section className="hero">
        <div>
          <p className="eyebrow">Local SaaS Prototype</p>
          <h1>微课自动制作工具</h1>
          <p className="description">
            上传 PPT 后解析页面、显示缩略图，并调用大模型识别标题和生成逐页讲稿初稿。
          </p>
        </div>
        <label className="upload-card">
          <input
            type="file"
            accept=".pptx"
            disabled={isUploading}
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) void handleUpload(file);
            }}
          />
          <span>{isUploading ? "正在解析..." : "上传 PPTX"}</span>
          <small>文件保存到本地 `storage/projects`</small>
        </label>
      </section>

      {error ? <div className="error">{error}</div> : null}

      <section className="workspace">
        <aside className="panel project-list">
          <div className="panel-heading">
            <h2>项目</h2>
            <button type="button" onClick={() => void refreshProjects()}>
              刷新
            </button>
          </div>
          {projects.length === 0 ? (
            <p className="muted">暂无项目，先上传一个 PPTX。</p>
          ) : (
            <ul>
              {projects.map((project) => (
                <li key={project.id}>
                  <div className={openProjectMenuId === project.id ? "project-item menu-open" : "project-item"}>
                    <button type="button" onClick={() => void openProject(project.id)}>
                      <strong>{project.pinned ? "★ " : ""}{project.title}</strong>
                      <span>
                        {project.status} · {project.slide_count} 页 · {formatRelativeTime(project.updated_at)}
                      </span>
                    </button>
                    <button
                      type="button"
                      className="project-more"
                      aria-label={`${project.title} 操作菜单`}
                      title="项目操作"
                      onClick={() => setOpenProjectMenuId((current) => (current === project.id ? null : project.id))}
                    >
                      ⋮
                    </button>
                    {openProjectMenuId === project.id ? (
                      <div className="project-menu">
                        <button type="button" onClick={() => void toggleProjectPinned(project)}>
                          {project.pinned ? "取消置顶" : "置顶"}
                        </button>
                        <button type="button" onClick={() => void renameProject(project)}>
                          重命名
                        </button>
                        <button type="button" className="danger" onClick={() => void removeProject(project.id)}>
                          删除
                        </button>
                      </div>
                    ) : null}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </aside>

        <section className="panel slide-editor">
          {activeProject ? (
            <>
              <div className="panel-heading project-toolbar">
                <div>
                  <h2>{activeProject.title}</h2>
                  <p className="muted">项目 ID: {activeProject.id}</p>
                  {activeProject.parse_warning ? <p className="warning">{activeProject.parse_warning}</p> : null}
                </div>
                <span className="status">{activeProject.status}</span>
              </div>

              <div className="ai-bar">
                <label>
                  <span>对象</span>
                  <input value={targetAudience} onChange={(event) => setTargetAudience(event.target.value)} />
                </label>
                <label>
                  <span>风格</span>
                  <input value={teachingStyle} onChange={(event) => setTeachingStyle(event.target.value)} />
                </label>
                <button type="button" onClick={() => void handleGenerateDrafts("deepseek")} disabled={isGenerating}>
                  {isGenerating ? "生成中..." : "DeepSeek 生成初稿"}
                </button>
                <button type="button" onClick={() => void handleGenerateDrafts("mock")} disabled={isGenerating}>
                  Mock 初稿
                </button>
              </div>

              <div className="editor-grid">
                <div className="thumbnail-rail">
                  {activeProject.slides.map((slide) => (
                    <button
                      className={slide.index === selectedSlideIndex ? "thumb active" : "thumb"}
                      key={slide.index}
                      type="button"
                      onClick={() => selectSlide(slide)}
                    >
                      <SlideImage path={slide.image_path} alt={`第 ${slide.index} 页`} fallback="暂无缩略图" />
                      <span>第 {slide.index} 页</span>
                    </button>
                  ))}
                </div>

                <div className="preview-column">
                  <div className="preview-stage">
                    <SlideImage path={selectedSlide?.image_path ?? null} alt="当前页面预览" fallback="当前页没有可用预览图" />
                  </div>
                  <div className="feature-row">
                    <section className="tts-card">
                      <div className="tts-header">
                        <span>单页配音</span>
                        <span className={`tts-badge tts-${selectedSlide?.tts_status ?? "idle"}`}>
                          {selectedSlide?.tts_status === "ready"
                            ? "已生成"
                            : selectedSlide?.tts_status === "generating"
                              ? "生成中"
                              : selectedSlide?.tts_status === "stale"
                                ? "需重新生成"
                                : selectedSlide?.tts_status === "failed"
                                  ? "失败"
                                  : "未生成"}
                        </span>
                      </div>
                      <label>
                        <span>音色</span>
                        <select value={selectedVoice} onChange={(event) => setSelectedVoice(event.target.value)}>
                          {ttsVoices.map((voice) => (
                            <option key={voice} value={voice}>
                              {voice}
                            </option>
                          ))}
                        </select>
                      </label>
                      <div className="tts-actions">
                        <button
                          className="secondary-action"
                          type="button"
                          onClick={() => void handleGenerateAudio()}
                          disabled={isGeneratingAudio || isGeneratingProjectAudio || !draftNarration.trim()}
                        >
                          {isGeneratingAudio ? "生成中..." : selectedSlide?.audio_path ? "重新生成配音" : "生成本页配音"}
                        </button>
                        <button
                          className="secondary-action batch-action"
                          type="button"
                          onClick={() => void handleGenerateProjectAudio()}
                          disabled={isGeneratingAudio || isGeneratingProjectAudio || !activeProject.slides.some((slide) => slide.enabled)}
                        >
                          {isGeneratingProjectAudio ? "批量生成中..." : "批量生成配音"}
                        </button>
                      </div>
                      {selectedSlide?.tts_error ? <p className="tts-error">{selectedSlide.tts_error}</p> : null}
                      {selectedSlide?.audio_path ? (
                        <audio
                          key={`${selectedSlide.audio_path}:${selectedSlide.tts_updated_at ?? ""}`}
                          className="audio-player"
                          controls
                          src={refreshAssetUrl(selectedSlide.audio_path) ?? undefined}
                        />
                      ) : null}
                    </section>
                    <section className="subtitle-card">
                      <div className="tts-header">
                        <span>字幕与页面时间轴</span>
                        <span className="tts-badge tts-ready">
                          {selectedSlide?.subtitles?.length ? `${selectedSlide.subtitles.length} 句` : "未生成"}
                        </span>
                      </div>
                      <div className="subtitle-actions">
                        <button
                          className="secondary-action"
                          type="button"
                          onClick={() => void handleGenerateSubtitles()}
                          disabled={isGeneratingSubtitles || !selectedSlide?.audio_duration_ms}
                        >
                          {isGeneratingSubtitles ? "生成中..." : "生成本页字幕"}
                        </button>
                        <button
                          className="secondary-action batch-action"
                          type="button"
                          onClick={() => void handleGenerateProjectSubtitles()}
                          disabled={isGeneratingProjectSubtitles || !activeProject.slides.some((slide) => slide.enabled)}
                        >
                          {isGeneratingProjectSubtitles ? "生成中..." : "批量生成字幕"}
                        </button>
                      </div>
                      {subtitleNotice ? <p className="subtitle-notice">{subtitleNotice}</p> : null}
                      {selectedSlide?.timeline ? (
                        <p className="timeline-summary">
                          本页：{formatMs(selectedSlide.timeline.start_ms)} - {formatMs(selectedSlide.timeline.end_ms)}
                          {" / "}整片：{formatMs(activeProject.total_duration_ms)}
                        </p>
                      ) : (
                        <p className="timeline-summary">生成 TTS 后可生成页面级时间轴。</p>
                      )}
                      {selectedSlide?.subtitles?.length ? (
                        <ol className="subtitle-list">
                          {selectedSlide.subtitles.map((segment) => (
                            <li key={segment.index}>
                              <span>
                                {formatMs(segment.start_ms)} - {formatMs(segment.end_ms)}
                              </span>
                              <p>{segment.text}</p>
                            </li>
                          ))}
                        </ol>
                      ) : null}
                      {selectedSlide?.subtitle_path ? (
                        <a className="subtitle-link" href={assetUrl(selectedSlide.subtitle_path) ?? undefined} target="_blank" rel="noreferrer">
                          下载本页 SRT
                        </a>
                      ) : null}
                    </section>
                  </div>
                </div>

                <aside className="script-panel">
                  <div className="script-meta">
                    <span className="slide-index">第 {selectedSlide?.index ?? "-"} 页</span>
                    <span className={`save-badge save-${saveState}`}>
                      {saveState === "saving" || isSaving
                        ? "保存中"
                        : saveState === "saved"
                          ? "已保存"
                          : saveState === "dirty"
                            ? "未保存"
                            : "已同步"}
                    </span>
                  </div>
                  <label>
                    <span>页面标题</span>
                    <input
                      className="title-input"
                      value={draftTitle}
                      onChange={(event) => setDraftTitle(event.target.value)}
                      placeholder="在这里编辑本页标题"
                    />
                  </label>
                  <label>
                    <span>页面原文</span>
                    <textarea className="raw-text" value={selectedSlide?.raw_text ?? ""} readOnly />
                  </label>
                  <label>
                    <span>讲稿编辑</span>
                    <textarea
                      className="narration-text"
                      value={draftNarration}
                      onChange={(event) => setDraftNarration(event.target.value)}
                      placeholder="在这里编辑这一页的口播讲稿。"
                    />
                  </label>
                  <div className="script-render-action">
                    <div className="tts-header">
                      <span>MP4 导出</span>
                      <span className={`tts-badge ${activeProject.render_status === "ready" ? "tts-ready" : activeProject.render_status === "rendering" ? "tts-generating" : activeProject.render_status === "failed" ? "tts-failed" : "tts-idle"}`}>
                        {activeProject.render_status === "ready"
                          ? "已完成"
                          : activeProject.render_status === "rendering"
                            ? "导出中"
                            : activeProject.render_status === "failed"
                              ? "失败"
                              : "未导出"}
                      </span>
                    </div>
                    <button
                      className="primary-action"
                      type="button"
                      onClick={() => void handleRenderMp4()}
                      disabled={isRenderingMp4 || !activeProject.slides.some((slide) => slide.enabled)}
                    >
                      {isRenderingMp4 ? "导出中..." : "导出 MP4"}
                    </button>
                    {activeProject.render_error ? <p className="subtitle-notice">{activeProject.render_error}</p> : null}
                    {activeProject.render_path ? (
                      <a className="subtitle-link" href={assetUrl(activeProject.render_path) ?? undefined} target="_blank" rel="noreferrer">
                        下载 MP4
                      </a>
                    ) : null}
                  </div>
                </aside>
              </div>
            </>
          ) : (
            <div className="empty-state">
              <h2>等待上传或选择项目</h2>
              <p>上传 PPT 后，可以先检查页面预览，再使用 DeepSeek 生成标题和讲稿初稿。</p>
            </div>
          )}
        </section>
      </section>
    </main>
  );
}
