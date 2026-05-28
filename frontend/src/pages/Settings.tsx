import { useState, useEffect } from 'react'
import { getSettings, updateSettings, setupXAccount } from '../api'
import type { Settings as SettingsType } from '../types'
import {
  Key, User, Clock, Folder, CheckCircle, AlertCircle,
  Eye, EyeOff, Loader2, Save, Shield, Download, ExternalLink
} from 'lucide-react'

export default function Settings() {
  const [settings, setSettings] = useState<SettingsType | null>(null)
  const [apiKey, setApiKey] = useState('')
  const [showApiKey, setShowApiKey] = useState(false)
  const [times, setTimes] = useState({ t1: '07:00', t2: '15:00', t3: '23:00' })

  // X account setup
  const [xUsername, setXUsername] = useState('')
  const [xPassword, setXPassword] = useState('')
  const [xEmail, setXEmail] = useState('')
  const [xEmailPw, setXEmailPw] = useState('')
  const [showXPw, setShowXPw] = useState(false)

  const [saving, setSaving] = useState(false)
  const [settingUpX, setSettingUpX] = useState(false)
  const [saveMsg, setSaveMsg] = useState('')
  const [saveErr, setSaveErr] = useState('')
  const [xMsg, setXMsg] = useState('')
  const [xErr, setXErr] = useState('')

  useEffect(() => {
    getSettings().then(s => {
      setSettings(s)
      setTimes({ t1: s.monitor_time_1, t2: s.monitor_time_2, t3: s.monitor_time_3 })
    }).catch(() => {})
  }, [])

  const handleSaveSettings = async () => {
    setSaving(true)
    setSaveMsg('')
    setSaveErr('')
    try {
      const updates: Record<string, string> = {
        monitor_time_1: times.t1,
        monitor_time_2: times.t2,
        monitor_time_3: times.t3,
      }
      if (apiKey) updates.anthropic_api_key = apiKey
      await updateSettings(updates)
      setSaveMsg('설정 저장 완료!')
      if (apiKey) setApiKey('')
      const s = await getSettings()
      setSettings(s)
      setTimeout(() => setSaveMsg(''), 3000)
    } catch (e: any) {
      setSaveErr(e.message)
    } finally {
      setSaving(false)
    }
  }

  const handleSetupX = async () => {
    if (!xUsername || !xPassword || !xEmail || !xEmailPw) {
      setXErr('모든 필드를 입력하세요')
      return
    }
    setSettingUpX(true)
    setXMsg('')
    setXErr('')
    try {
      await setupXAccount(xUsername, xPassword, xEmail, xEmailPw)
      setXMsg(`@${xUsername} 로그인 성공!`)
      setXUsername('')
      setXPassword('')
      setXEmail('')
      setXEmailPw('')
    } catch (e: any) {
      setXErr(e.message)
    } finally {
      setSettingUpX(false)
    }
  }

  return (
    <div className="max-w-2xl mx-auto px-6 py-8">
      {/* Header */}
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-white mb-1">설정</h1>
        <p className="text-gray-400 text-sm">API 키, 계정 정보, 모니터링 스케줄을 관리합니다</p>
      </div>

      <div className="space-y-6">

        {/* Status overview */}
        {settings && (
          <div className="card p-5">
            <h2 className="font-semibold text-sm text-gray-300 mb-4 flex items-center gap-2">
              <Shield size={15} className="text-x-blue" />
              현재 상태
            </h2>
            <div className="grid grid-cols-2 gap-3">
              <StatusItem
                label="활성 AI"
                ok={settings.ai_provider !== 'none'}
                okText={`${providerEmoji(settings.ai_provider)} ${settings.ai_model}`}
                failText="키 없음"
              />
              <StatusItem
                label="yt-dlp"
                ok={settings.yt_dlp_available}
                okText="설치됨"
                failText="미설치"
              />
              <StatusItem
                label="X 계정"
                ok={!!settings.x_username && settings.x_username !== 'your_x_username'}
                okText={`@${settings.x_username}`}
                failText="미설정"
              />
              <StatusItem
                label="미디어 저장"
                ok={true}
                okText={settings.download_dir.split('\\').pop() || 'downloads'}
                failText=""
              />
            </div>
          </div>
        )}

        {/* AI Provider 설정 */}
        <div className="card p-5">
          <h2 className="font-semibold text-sm text-gray-300 mb-4 flex items-center gap-2">
            <Key size={15} className="text-x-blue" />
            AI 번역 프로바이더
          </h2>

          {/* Provider selector */}
          <div className="grid grid-cols-3 gap-2 mb-4">
            {([
              { id: 'gemini',    label: 'Gemini',    emoji: '🟦', hint: 'gemini-2.5-flash', link: 'https://aistudio.google.com/app/apikey' },
              { id: 'openai',    label: 'OpenAI',    emoji: '🟩', hint: 'gpt-4o-mini', link: 'https://platform.openai.com/api-keys' },
              { id: 'anthropic', label: 'Claude',    emoji: '🟧', hint: 'claude-opus-4-5', link: 'https://console.anthropic.com/' },
            ] as const).map(p => (
              <div key={p.id}
                className={`rounded-xl p-3 border cursor-pointer transition-all ${
                  settings?.ai_provider === p.id
                    ? 'border-x-blue bg-x-blue/10'
                    : 'border-surface-border bg-surface-overlay hover:border-gray-500'
                }`}
              >
                <div className="flex items-center justify-between mb-1">
                  <span className="text-sm font-medium">{p.emoji} {p.label}</span>
                  {settings?.ai_provider === p.id && (
                    <span className="badge-blue text-[10px]">활성</span>
                  )}
                </div>
                <div className="text-[11px] text-gray-500">{p.hint}</div>
                <a href={p.link} target="_blank" rel="noreferrer"
                  className="text-[10px] text-x-blue hover:underline mt-1 block"
                  onClick={e => e.stopPropagation()}>
                  키 발급 →
                </a>
              </div>
            ))}
          </div>

          <p className="text-xs text-gray-500 mb-3">
            현재 사용 중: <span className="text-white font-medium">
              {settings ? `${providerEmoji(settings.ai_provider)} ${settings.ai_provider} / ${settings.ai_model}` : '로딩 중...'}
            </span>
            &nbsp;— .env의 <code className="text-green-400">AI_PROVIDER</code> / <code className="text-green-400">AI_MODEL</code>로 변경
          </p>
        </div>

        {/* Monitor schedule */}
        <div className="card p-5">
          <h2 className="font-semibold text-sm text-gray-300 mb-4 flex items-center gap-2">
            <Clock size={15} className="text-x-blue" />
            모니터링 시각 (KST 기준)
          </h2>
          <div className="grid grid-cols-3 gap-3">
            {(['t1', 't2', 't3'] as const).map((key, i) => (
              <div key={key}>
                <label className="block text-xs text-gray-500 mb-1.5">{i + 1}차 확인</label>
                <input
                  type="time"
                  className="input text-sm"
                  value={times[key]}
                  onChange={e => setTimes(prev => ({ ...prev, [key]: e.target.value }))}
                />
              </div>
            ))}
          </div>
        </div>

        {/* Save button */}
        <div className="flex items-center gap-3">
          <button
            className="btn-primary flex items-center gap-2"
            onClick={handleSaveSettings}
            disabled={saving}
          >
            {saving ? <Loader2 size={15} className="animate-spin" /> : <Save size={15} />}
            설정 저장
          </button>
          {saveMsg && (
            <span className="flex items-center gap-1.5 text-sm text-green-400">
              <CheckCircle size={14} />
              {saveMsg}
            </span>
          )}
          {saveErr && (
            <span className="flex items-center gap-1.5 text-sm text-red-400">
              <AlertCircle size={14} />
              {saveErr}
            </span>
          )}
        </div>

        {/* Divider */}
        <div className="divider" />

        {/* X Account setup */}
        <div className="card p-5">
          <h2 className="font-semibold text-sm text-gray-300 mb-1 flex items-center gap-2">
            <User size={15} className="text-x-blue" />
            X (Twitter) 계정 설정
          </h2>
          <p className="text-xs text-gray-500 mb-4">
            트윗 수집을 위한 X 계정입니다. 전용 부계정 사용을 권장합니다.<br />
            2단계 인증(2FA)이 활성화된 계정은 사용할 수 없습니다.
          </p>

          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs text-gray-500 mb-1.5">X 아이디</label>
                <input
                  className="input text-sm"
                  placeholder="username"
                  value={xUsername}
                  onChange={e => setXUsername(e.target.value)}
                />
              </div>
              <div>
                <label className="block text-xs text-gray-500 mb-1.5">X 이메일</label>
                <input
                  className="input text-sm"
                  placeholder="user@email.com"
                  value={xEmail}
                  onChange={e => setXEmail(e.target.value)}
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs text-gray-500 mb-1.5">X 비밀번호</label>
                <div className="relative">
                  <input
                    type={showXPw ? 'text' : 'password'}
                    className="input text-sm pr-10"
                    placeholder="••••••••"
                    value={xPassword}
                    onChange={e => setXPassword(e.target.value)}
                  />
                  <button
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-500 hover:text-gray-300"
                    onClick={() => setShowXPw(!showXPw)}
                  >
                    {showXPw ? <EyeOff size={13} /> : <Eye size={13} />}
                  </button>
                </div>
              </div>
              <div>
                <label className="block text-xs text-gray-500 mb-1.5">이메일 비밀번호</label>
                <input
                  type="password"
                  className="input text-sm"
                  placeholder="••••••••"
                  value={xEmailPw}
                  onChange={e => setXEmailPw(e.target.value)}
                />
              </div>
            </div>

            <div className="flex items-center gap-3 pt-1">
              <button
                className="btn-primary flex items-center gap-2 text-sm"
                onClick={handleSetupX}
                disabled={settingUpX}
              >
                {settingUpX ? <Loader2 size={14} className="animate-spin" /> : <User size={14} />}
                {settingUpX ? '로그인 중...' : 'X 계정 연결'}
              </button>
              {xMsg && (
                <span className="flex items-center gap-1.5 text-sm text-green-400">
                  <CheckCircle size={14} />
                  {xMsg}
                </span>
              )}
              {xErr && (
                <span className="flex items-center gap-1.5 text-sm text-red-400">
                  <AlertCircle size={14} />
                  {xErr}
                </span>
              )}
            </div>
          </div>
        </div>

        {/* yt-dlp */}
        {settings && !settings.yt_dlp_available && (
          <div className="card p-5 border-yellow-500/20">
            <h2 className="font-semibold text-sm text-yellow-400 mb-2 flex items-center gap-2">
              <Download size={15} />
              yt-dlp 미설치
            </h2>
            <p className="text-gray-400 text-sm mb-3">
              미디어(이미지/영상) 다운로드를 위해 yt-dlp 설치가 필요합니다
            </p>
            <code className="block bg-surface-overlay px-4 py-2.5 rounded-xl text-sm text-green-400 font-mono">
              pip install yt-dlp
            </code>
          </div>
        )}

        {/* Output dirs */}
        {settings && (
          <div className="card p-5">
            <h2 className="font-semibold text-sm text-gray-300 mb-3 flex items-center gap-2">
              <Folder size={15} className="text-x-blue" />
              저장 경로
            </h2>
            <div className="space-y-2 text-sm">
              <div className="flex items-center justify-between py-2 border-b border-surface-border">
                <span className="text-gray-500">번역 결과 (마크다운)</span>
                <code className="text-gray-300 text-xs bg-surface-overlay px-2 py-1 rounded">
                  {settings.output_dir}
                </code>
              </div>
              <div className="flex items-center justify-between py-2">
                <span className="text-gray-500">다운로드 미디어</span>
                <code className="text-gray-300 text-xs bg-surface-overlay px-2 py-1 rounded">
                  {settings.download_dir}
                </code>
              </div>
            </div>
          </div>
        )}

      </div>
    </div>
  )
}

function providerEmoji(p: string) {
  return { gemini: '🟦', openai: '🟩', anthropic: '🟧' }[p] ?? '🤖'
}

function StatusItem({ label, ok, okText, failText }: {
  label: string; ok: boolean; okText: string; failText: string
}) {
  return (
    <div className="bg-surface-overlay rounded-xl p-3 flex items-center justify-between">
      <span className="text-xs text-gray-500">{label}</span>
      <span className={`flex items-center gap-1.5 text-xs font-medium ${ok ? 'text-green-400' : 'text-red-400'}`}>
        <span className={`w-1.5 h-1.5 rounded-full ${ok ? 'bg-green-400' : 'bg-red-400'}`} />
        {ok ? okText : failText}
      </span>
    </div>
  )
}
