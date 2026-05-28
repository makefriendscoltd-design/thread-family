import type { MonitoredAccount, HistoryItem, HealthStatus, Settings, ProgressEvent, TranslationResult } from './types'

const BASE = '/api'

async function req<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || `HTTP ${res.status}`)
  }
  return res.json()
}

// ── health ───────────────────────────────────────────────────────────────────
export const getHealth = () => req<HealthStatus>('/health')

// ── translate via WebSocket ───────────────────────────────────────────────────
export function translateViaWS(
  url: string,
  downloadMedia: boolean,
  onProgress: (e: ProgressEvent) => void,
  onDone: (result: TranslationResult) => void,
  onError: (msg: string) => void,
): () => void {
  const sessionId = Math.random().toString(36).slice(2)
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  const wsUrl = `${protocol}//${window.location.host}/ws/translate/${sessionId}`

  const ws = new WebSocket(wsUrl)

  ws.onopen = () => {
    ws.send(JSON.stringify({ url, download_media: downloadMedia }))
  }

  ws.onmessage = (e) => {
    try {
      const data: ProgressEvent = JSON.parse(e.data)
      onProgress(data)
      if (data.status === 'done' && data.data) {
        onDone(data.data)
        ws.close()
      } else if (data.status === 'error') {
        onError(data.message)
        ws.close()
      }
    } catch {
      onError('응답 파싱 오류')
    }
  }

  ws.onerror = () => onError('WebSocket 연결 오류')
  ws.onclose = () => {}

  // return cancel function
  return () => ws.readyState === WebSocket.OPEN && ws.close()
}

// ── accounts ─────────────────────────────────────────────────────────────────
export const getAccounts = () => req<MonitoredAccount[]>('/accounts')

export const addAccount = (url: string) =>
  req<{ ok: boolean; username: string; display_name: string }>('/accounts', {
    method: 'POST',
    body: JSON.stringify({ url }),
  })

export const removeAccount = (username: string) =>
  req<{ ok: boolean }>(`/accounts/${username}`, { method: 'DELETE' })

// ── monitor ───────────────────────────────────────────────────────────────────
export const triggerCheck = () =>
  req<{ ok: boolean; message: string; new_posts: number }>('/check', { method: 'POST' })

export const getMonitorStatus = () =>
  req<{ account_count: number; schedule_times: string[]; next_runs: string[]; scheduler_running: boolean }>('/monitor/status')

// ── history ───────────────────────────────────────────────────────────────────
export const getHistory = (limit = 50, offset = 0) =>
  req<HistoryItem[]>(`/history?limit=${limit}&offset=${offset}`)

// ── settings ──────────────────────────────────────────────────────────────────
export const getSettings = () => req<Settings>('/settings')

export const updateSettings = (data: Partial<Settings & { anthropic_api_key: string }>) =>
  req<{ ok: boolean; updated: string[] }>('/settings', {
    method: 'POST',
    body: JSON.stringify(data),
  })

export const setupXAccount = (username: string, password: string, email: string, email_password: string) =>
  req<{ ok: boolean; username: string }>('/setup', {
    method: 'POST',
    body: JSON.stringify({ username, password, email, email_password }),
  })
