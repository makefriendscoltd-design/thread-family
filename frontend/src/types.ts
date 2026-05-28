export interface ThreadItem {
  index: number
  tweet_id: string
  original: string
  translated: string
  tweet_url: string
  media_urls: Array<{ url: string; type: 'photo' | 'video' | 'gif' }>
}

export interface TranslationResult {
  tweet_id: string
  author: string
  username: string
  is_thread: boolean
  tweet_count: number
  thread: ThreadItem[]
  media_paths: string[]
  output_path: string
  tweet_url: string
  platform?: 'x' | 'reddit'
}

export interface ProgressEvent {
  status: 'fetching' | 'fetched' | 'translating' | 'downloading' | 'saving' | 'done' | 'error' | 'warning'
  message: string
  step?: number
  total?: number
  author?: string
  username?: string
  tweet_count?: number
  data?: TranslationResult
}

export interface MonitoredAccount {
  id: number
  username: string
  display_name: string
  profile_url: string
  last_tweet_id: string | null
  last_checked_at: string | null
  added_at: string
  is_active: number
}

export interface HistoryItem {
  id: number
  tweet_id: string
  author_username: string
  author_display_name: string
  original_text: string
  translated_text: string
  thread_position: number
  thread_total: number
  is_thread: number
  tweet_url: string
  media_paths: string
  created_at: string
  translated_at: string
  source: 'manual' | 'monitor'
}

export interface HealthStatus {
  status: string
  api_key_set: boolean
  ai_ok: boolean
  ai_provider: 'gemini' | 'openai' | 'anthropic' | 'none'
  ai_model: string
  yt_dlp: boolean
  x_connected: boolean
  output_dir: string
  download_dir: string
}

export interface Settings {
  anthropic_api_key_set: boolean
  gemini_key_set: boolean
  openai_key_set: boolean
  ai_provider: string
  ai_model: string
  x_username: string
  x_email: string
  monitor_time_1: string
  monitor_time_2: string
  monitor_time_3: string
  output_dir: string
  download_dir: string
  yt_dlp_available: boolean
}
