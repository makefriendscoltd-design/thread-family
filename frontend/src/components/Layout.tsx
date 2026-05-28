import { Outlet, NavLink, useLocation } from 'react-router-dom'
import { useEffect, useState } from 'react'
import { getHealth } from '../api'
import type { HealthStatus } from '../types'
import {
  Globe,
  Users,
  Clock,
  Settings,
  Zap,
  AlertCircle,
} from 'lucide-react'

const navItems = [
  { to: '/translate', icon: Globe, label: '번역하기' },
  { to: '/monitor', icon: Users, label: '계정 모니터링' },
  { to: '/history', icon: Clock, label: '번역 기록' },
  { to: '/settings', icon: Settings, label: '설정' },
]

export default function Layout() {
  const [health, setHealth] = useState<HealthStatus | null>(null)
  const location = useLocation()

  useEffect(() => {
    getHealth().then(setHealth).catch(() => {})
  }, [])

  return (
    <div className="flex min-h-screen bg-x-dark">
      {/* Sidebar */}
      <aside className="w-64 shrink-0 border-r border-surface-border flex flex-col py-6 px-4 sticky top-0 h-screen">
        {/* Logo */}
        <div className="flex items-center gap-3 px-4 mb-8">
          <div className="w-9 h-9 bg-x-blue rounded-full flex items-center justify-center shrink-0">
            <span className="text-white font-bold text-lg">T</span>
          </div>
          <div>
            <div className="font-bold text-white text-[15px] leading-tight">Thread Family</div>
            <div className="text-[11px] text-gray-500">X.com 한국어 번역</div>
          </div>
        </div>

        {/* Nav */}
        <nav className="flex flex-col gap-1 flex-1">
          {navItems.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `sidebar-link ${isActive ? 'active' : ''}`
              }
            >
              <Icon size={20} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        {/* Status footer */}
        <div className="mt-auto px-4 pt-4 border-t border-surface-border">
          {health ? (
            <div className="space-y-2">
              <StatusRow
                label={providerLabel(health.ai_provider)}
                ok={health.ai_ok}
                okText={health.ai_model || '연결됨'}
                failText="키 없음"
              />
              <StatusRow
                label="X 계정"
                ok={health.x_connected}
                okText="연결됨"
                failText="미연결"
              />
              <StatusRow
                label="yt-dlp"
                ok={health.yt_dlp}
                okText="설치됨"
                failText="미설치"
              />
            </div>
          ) : (
            <div className="flex items-center gap-2 text-gray-500 text-xs">
              <div className="w-2 h-2 rounded-full bg-yellow-500 animate-pulse" />
              서버 연결 중...
            </div>
          )}
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-auto">
        <Outlet />
      </main>
    </div>
  )
}

function providerLabel(p: string) {
  return { gemini: '🟦 Gemini', openai: '🟩 OpenAI', anthropic: '🟧 Claude' }[p] ?? '🤖 AI'
}

function StatusRow({ label, ok, okText, failText }: {
  label: string; ok: boolean; okText: string; failText: string
}) {
  return (
    <div className="flex items-center justify-between text-xs">
      <span className="text-gray-500">{label}</span>
      <span className={`flex items-center gap-1 font-medium ${ok ? 'text-green-400' : 'text-red-400'}`}>
        <span className={`w-1.5 h-1.5 rounded-full ${ok ? 'bg-green-400' : 'bg-red-400'}`} />
        {ok ? okText : failText}
      </span>
    </div>
  )
}
