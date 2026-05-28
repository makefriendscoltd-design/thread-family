import { useState, useEffect, useCallback } from 'react'
import { getAccounts, addAccount, removeAccount, triggerCheck, getMonitorStatus } from '../api'
import type { MonitoredAccount } from '../types'
import {
  UserPlus, Trash2, RefreshCw, Clock, Users, ExternalLink,
  Loader2, AlertCircle, CheckCircle, Calendar, Play,
  Bell, BellOff
} from 'lucide-react'

export default function Monitor() {
  const [accounts, setAccounts] = useState<MonitoredAccount[]>([])
  const [url, setUrl] = useState('')
  const [loading, setLoading] = useState(false)
  const [checkingNow, setCheckingNow] = useState(false)
  const [addError, setAddError] = useState('')
  const [addSuccess, setAddSuccess] = useState('')
  const [status, setStatus] = useState<{
    account_count: number
    schedule_times: string[]
    next_runs: string[]
    scheduler_running: boolean
  } | null>(null)

  const load = useCallback(async () => {
    const [accs, stat] = await Promise.all([
      getAccounts().catch(() => []),
      getMonitorStatus().catch(() => null),
    ])
    setAccounts(accs)
    setStatus(stat)
  }, [])

  useEffect(() => { load() }, [load])

  const handleAdd = async () => {
    if (!url.trim()) return
    setLoading(true)
    setAddError('')
    setAddSuccess('')
    try {
      const res = await addAccount(url.trim())
      const prefix = res.username.startsWith('reddit:') ? '' : '@'
      setAddSuccess(`${prefix}${res.display_name} 팔로우 추가됨!`)
      setUrl('')
      await load()
    } catch (e: any) {
      setAddError(e.message)
    } finally {
      setLoading(false)
    }
  }

  const handleRemove = async (username: string) => {
    const label = username.startsWith('reddit:') ? username.replace('reddit:', '') : `@${username}`
    if (!confirm(`${label} 팔로우를 해제할까요?`)) return
    await removeAccount(username).catch(() => {})
    await load()
  }

  const isRedditAccount = (username: string) => username.startsWith('reddit:')
  const getAccountLabel = (acc: MonitoredAccount) => {
    if (isRedditAccount(acc.username)) {
      return acc.username.replace('reddit:', '')
    }
    return `@${acc.username}`
  }

  const handleCheck = async () => {
    setCheckingNow(true)
    try {
      await triggerCheck()
      setTimeout(() => { setCheckingNow(false); load() }, 3000)
    } catch {
      setCheckingNow(false)
    }
  }

  const formatDate = (s: string | null) => {
    if (!s) return '확인 안함'
    const d = new Date(s)
    return d.toLocaleDateString('ko-KR', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
  }

  return (
    <div className="max-w-3xl mx-auto px-6 py-8">
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold text-white mb-1">계정 모니터링</h1>
          <p className="text-gray-400 text-sm">X.com·Reddit 계정의 새 게시글을 하루 3회 자동으로 번역합니다</p>
        </div>
        <button
          className="btn-primary flex items-center gap-2 text-sm"
          onClick={handleCheck}
          disabled={checkingNow || accounts.length === 0}
        >
          {checkingNow
            ? <Loader2 size={15} className="animate-spin" />
            : <Play size={15} />
          }
          {checkingNow ? '확인 중...' : '지금 확인'}
        </button>
      </div>

      {/* Schedule status */}
      {status && (
        <div className="card p-5 mb-6">
          <div className="flex items-center gap-2 mb-4">
            <Clock size={16} className="text-x-blue" />
            <span className="font-semibold text-sm">자동 모니터링 스케줄</span>
            <span className={`badge ml-auto ${status.scheduler_running ? 'badge-green' : 'badge-yellow'}`}>
              {status.scheduler_running ? '실행 중' : '대기'}
            </span>
          </div>
          <div className="flex gap-3">
            {status.schedule_times.map((t, i) => (
              <div key={i} className="flex-1 bg-surface-overlay rounded-xl p-3 text-center">
                <div className="text-x-blue font-bold text-lg">{t}</div>
                <div className="text-gray-500 text-xs mt-0.5">
                  {['1차', '2차', '3차'][i] || `${i+1}차`}
                </div>
              </div>
            ))}
          </div>
          {status.next_runs.length > 0 && (
            <div className="mt-3 flex items-center gap-2 text-xs text-gray-500">
              <Calendar size={11} />
              다음 확인: {status.next_runs[0]}
            </div>
          )}
        </div>
      )}

      {/* Add account */}
      <div className="card p-5 mb-6">
        <div className="flex items-center gap-2 mb-3">
          <UserPlus size={16} className="text-x-blue" />
          <span className="text-sm font-medium text-gray-300">계정 추가</span>
          <span className="text-xs text-gray-600 ml-auto flex items-center gap-2">
            <span className="bg-surface-overlay px-2 py-0.5 rounded text-gray-500">𝕏 Twitter</span>
            <span className="bg-surface-overlay px-2 py-0.5 rounded text-gray-500">Reddit</span>
          </span>
        </div>
        <div className="flex gap-3">
          <input
            className="input text-sm"
            placeholder="https://x.com/username 또는 https://reddit.com/r/subreddit"
            value={url}
            onChange={e => setUrl(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && handleAdd()}
            disabled={loading}
          />
          <button
            className="btn-primary text-sm shrink-0 flex items-center gap-2"
            onClick={handleAdd}
            disabled={!url.trim() || loading}
          >
            {loading ? <Loader2 size={15} className="animate-spin" /> : <UserPlus size={15} />}
            추가
          </button>
        </div>
        {addError && (
          <div className="mt-2 flex items-center gap-2 text-sm text-red-400">
            <AlertCircle size={13} />
            {addError}
          </div>
        )}
        {addSuccess && (
          <div className="mt-2 flex items-center gap-2 text-sm text-green-400">
            <CheckCircle size={13} />
            {addSuccess}
          </div>
        )}
      </div>

      {/* Account list */}
      <div className="space-y-3">
        <div className="flex items-center gap-2">
          <Users size={15} className="text-gray-500" />
          <span className="text-sm text-gray-500">팔로우 중인 계정 {accounts.length}개</span>
        </div>

        {accounts.length === 0 ? (
          <div className="card p-10 text-center">
            <div className="w-12 h-12 bg-surface-overlay rounded-full flex items-center justify-center mx-auto mb-4">
              <BellOff size={20} className="text-gray-500" />
            </div>
            <p className="text-gray-400 mb-1">팔로우 중인 계정이 없습니다</p>
            <p className="text-gray-600 text-sm">X.com 또는 Reddit URL을 입력해서 모니터링을 시작하세요</p>
          </div>
        ) : (
          accounts.map((acc) => {
            const reddit = isRedditAccount(acc.username)
            const avatarColor = reddit ? 'bg-orange-500/20 text-orange-400' : 'bg-x-blue/20 text-x-blue'
            return (
              <div key={acc.id} className="card p-4 flex items-center gap-4 group">
                {/* Avatar */}
                <div className={`w-10 h-10 ${avatarColor} rounded-full flex items-center justify-center shrink-0 font-bold text-sm`}>
                  {(acc.display_name || acc.username)[0].toUpperCase()}
                </div>

                {/* Info */}
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-semibold text-white text-sm">{acc.display_name || getAccountLabel(acc)}</span>
                    <span className="text-gray-500 text-sm">{getAccountLabel(acc)}</span>
                    {reddit && (
                      <span className="text-xs bg-orange-500/20 text-orange-400 px-1.5 py-0.5 rounded font-medium">Reddit</span>
                    )}
                  </div>
                  <div className="flex items-center gap-3 mt-0.5 text-xs text-gray-600">
                    <span className="flex items-center gap-1">
                      <Clock size={10} />
                      {formatDate(acc.last_checked_at)}
                    </span>
                    {acc.last_tweet_id && (
                      <span className="flex items-center gap-1">
                        <Bell size={10} className="text-green-500" />
                        마지막 포스트 확인됨
                      </span>
                    )}
                  </div>
                </div>

                {/* Actions */}
                <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                  <a
                    href={acc.profile_url}
                    target="_blank"
                    rel="noreferrer"
                    className="p-2 rounded-lg hover:bg-surface-overlay text-gray-500 hover:text-gray-300 transition-colors"
                    title="원문 보기"
                  >
                    <ExternalLink size={14} />
                  </a>
                  <button
                    className="p-2 rounded-lg hover:bg-red-500/10 text-gray-500 hover:text-red-400 transition-colors"
                    onClick={() => handleRemove(acc.username)}
                    title="팔로우 해제"
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              </div>
            )
          })
        )}
      </div>
    </div>
  )
}
