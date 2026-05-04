export type ProjectStatus = "draft" | "parsed" | "failed";
export type TtsStatus = "idle" | "generating" | "ready" | "failed" | "stale";

export interface SubtitleSegment {
  index: number;
  text: string;
  start_ms: number;
  end_ms: number;
}

export interface SlideTimeline {
  start_ms: number;
  end_ms: number;
  duration_ms: number;
}

export interface Slide {
  index: number;
  title: string;
  raw_text: string;
  narration_text: string;
  notes: string;
  image_path: string | null;
  audio_path: string | null;
  tts_status: TtsStatus;
  tts_voice: string | null;
  audio_duration_ms: number | null;
  tts_error: string | null;
  tts_updated_at: string | null;
  subtitle_path: string | null;
  subtitles: SubtitleSegment[];
  timeline: SlideTimeline | null;
  enabled: boolean;
}

export interface Project {
  id: string;
  title: string;
  pinned: boolean;
  status: ProjectStatus;
  source_file: string | null;
  parse_warning: string | null;
  slides: Slide[];
  total_duration_ms: number | null;
  render_path: string | null;
  render_status: "idle" | "rendering" | "ready" | "failed";
  render_error: string | null;
  render_updated_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ProjectSummary {
  id: string;
  title: string;
  pinned: boolean;
  status: ProjectStatus;
  slide_count: number;
  created_at: string;
  updated_at: string;
}
