import type { Project, ProjectSummary } from "../types";

const API_BASE =
  import.meta.env.VITE_API_BASE ??
  `${window.location.protocol}//127.0.0.1:8000`;

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, options);
  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || `Request failed: ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export function listProjects(): Promise<ProjectSummary[]> {
  return request<ProjectSummary[]>("/projects");
}

export function getProject(projectId: string): Promise<Project> {
  return request<Project>(`/projects/${projectId}`);
}

export function deleteProject(projectId: string): Promise<{ status: string }> {
  return request<{ status: string }>(`/projects/${projectId}`, {
    method: "DELETE",
  });
}

export function updateProject(
  projectId: string,
  payload: { title?: string; pinned?: boolean },
): Promise<Project> {
  return request<Project>(`/projects/${projectId}`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
}

export function uploadPptx(file: File): Promise<Project> {
  const formData = new FormData();
  formData.append("file", file);
  return request<Project>("/projects/upload-pptx", {
    method: "POST",
    body: formData,
  });
}

export function updateSlide(
  projectId: string,
  slideIndex: number,
  payload: { title?: string; narration_text?: string; enabled?: boolean },
): Promise<Project> {
  return request<Project>(`/projects/${projectId}/slides/${slideIndex}`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
}

export function generateDrafts(
  projectId: string,
  payload: { mode?: "mock" | "deepseek"; teaching_style?: string; target_audience?: string },
): Promise<Project> {
  return request<Project>(`/projects/${projectId}/generate-drafts`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
}

export function listTtsVoices(): Promise<string[]> {
  return request<string[]>("/projects/tts/voices");
}

export function generateSlideAudio(
  projectId: string,
  slideIndex: number,
  payload: { voice?: string },
): Promise<Project> {
  return request<Project>(`/projects/${projectId}/slides/${slideIndex}/generate-audio`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
}

export function generateProjectAudio(
  projectId: string,
  payload: { voice?: string },
): Promise<Project> {
  return request<Project>(`/projects/${projectId}/generate-audio`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
}

export function generateSlideSubtitles(
  projectId: string,
  slideIndex: number,
): Promise<Project> {
  return request<Project>(`/projects/${projectId}/slides/${slideIndex}/generate-subtitles`, {
    method: "POST",
  });
}

export function generateProjectSubtitles(projectId: string): Promise<Project> {
  return request<Project>(`/projects/${projectId}/generate-subtitles`, {
    method: "POST",
  });
}

export function renderProjectMp4(projectId: string): Promise<Project> {
  return request<Project>(`/projects/${projectId}/render-mp4`, {
    method: "POST",
  });
}

export function assetUrl(path: string | null): string | null {
  if (!path) {
    return null;
  }
  return `${API_BASE}${path}`;
}

export function refreshAssetUrl(path: string | null): string | null {
  if (!path) {
    return null;
  }
  return `${API_BASE}${path}${path.includes("?") ? "&" : "?"}v=${Date.now()}`;
}
