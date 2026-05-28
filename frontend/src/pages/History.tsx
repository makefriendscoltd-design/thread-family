import { useState, useEffect, useCallback } from 'react'
import { getHistory } from '../api'
import type { HistoryItem } from '../types'
import {
  Clock, ExternalLink, ChevronDown, ChevronUp, Copy, CheckCircle,
  Search, Filter, RefreshCw, FileText, Radio, Loader2
} from 'lucide-react'

export default function History() {
  const [items, setItems] = useState<HistoryItem[]>([])
  const [loading, setLoading] = useState(true)
  const [expanded, setExpanded] = useState<Set<number>>(new Set())
  const [copied, setCopied] = useState<number | null>(null)
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState<'all' | 'manual' | 'monitor'>('all')

  const load = useCallback(async () => {
    setLoading(true)
    const data = await getHistory(100).catch(() => [])
    setItems(data)
    setLoading(false)
  }, [])

  useEffect(() => { load() }, [load])

  const toggleExpand = (id: number) => {
    setExpanded(prev => {
      const next = new Set(prev)
      next.has(id) ? next.delete(id) : next.add(id)
      return next
    })
  }

  const copy = async (text: string, id: number) => {
    await navigator.clipboard.writeText(text)
    setCopied(id)
    setTimeout(() => setCopied(null), 2000)
  }

  const formatDate = (s: string) => {
    if (!s) return ''
    const d = new Date(s)
    return d.toLocaleDateString('ko-KR', {
      year: 'numeric', month: 'short', day: 'numeric',
      hour: '2-digit', minute: '2-digit'
    })
  }

  const filtered = items.filter(item => {
    if (filter !== 'all' && item.source !== filter) return false
    if (query) {
      const q = query.toLowerCase()
      return (
        item.author_username.toLowerCase().includes(q) ||
        item.author_display_name.toLowerCase().includes(q) ||
        item.translated_text.toLowerCase().includes(q) ||
        item.original_text.toLowerCase().includes(q)
      )
    }
    return true
  })

  return (
    <div className="max-w-3xl mx-auto px-6 py-8">
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold text-white mb-1">번역 기록</h1>
          <p className="text-gray-400 text-sm">지금까지 번역한 게시글 {items.length}개</p>
        </div>
        <button className="btn-ghost flex items-center gap-1.5 text-sm" onClick={load}>
          <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
          새로고침
        </button>
      </div>

      {/* Filters */}
      <div className="flex items-center gap-3 mb-6">
        <div className="relative flex-1">
          <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
          <input
            className="input text-sm pl-9"
            placeholder="계정명, 번역 내용 검색..."
            value={query}
            onChange={e => setQuery(e.target.value)}
          />
        </div>
        <div className="flex gap-1 bg-surface-raised border border-surface-border rounded-xl p-1">
          {(['all', 'manual', 'monitor'] as const).map(f => (
            <button
              key={f}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
                filter === f
                  ? 'bg-x-blue text-white'
                  : 'text-gray-400 hover:text-gray-200'
              }`}
              onClick={() => setFilter(f)}
            >
              {f === 'all' ? '전체' : f === 'manual' ? '✋ 수동' : '📡 모니터'}
            </button>
          ))}
        </div>
      </div>

      {/* List */}
      {loading ? (
        <div className="flex items-center justify-center py-20 text-gray-500">
          <Loader2 size={24} className="animate-spin" />
        </div>
      ) : filtered.length === 0 ? (
        <div className="card p-10 text-center">
          <FileText size={32} className="text-gray-600 mx-auto mb-4" />
          <p className="text-gray-400">
            {query ? '검색 결과가 없습니다' : '번역 기록이 없습니다'}
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map(item => (
            <div key={item.id} className="card overflow-hidden hover:border-surface-overlay transition-colors">
              {/* Header */}
              <div
                className="p-4 cursor-pointer flex items-center gap-4"
                onClick={() => toggleExpand(item.id)}
              >
                {/* Avatar */}
                <div className="w-9 h-9 bg-x-blue/20 rounded-full flex items-center justify-center shrink-0 text-x-blue font-bold text-sm">
                  {(item.author_display_name || item.author_username)[0].toUpperCase()}
                </div>

                {/* Info */}
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-semibold text-white text-sm">{item.author_display_name}</span>
                    <span className="text-gray-500 text-xs">@{item.author_username}</span>
                    {item.is_thread === 1 && (
                      <span className="badge-blue">타래 {item.thread_total}개</span>
                    )}
                    <span className={`badge ml-auto ${item.source === 'monitor' ? 'badge-green' : 'badge-yellow'}`}>
                      {item.source === 'monitor' ? '📡 자동' : '✋ 수동'}
                    </span>
                  </div>
                  <p className="text-gray-400 text-sm mt-0.5 truncate">
                    {item.translated_text.slice(0, 100)}
                    {item.translated_text.length > 100 && '...'}
                  </p>
                </div>

                {/* Date + toggle */}
                <div className="flex items-center gap-3 shrink-0">
                  <span className="text-xs text-gray-600 hidden sm:block">
                    {formatDate(item.translated_at)}
                  </span>
                  {expanded.has(item.id)
                    ? <ChevronUp size={16} className="text-gray-500" />
                    : <ChevronDown size={16} className="text-gray-500" />
                  }
                </div>
              </div>

              {/* Expanded content */}
              {expanded.has(item.id) && (
                <div className="border-t border-surface-border">
                  {/* Translation */}
                  <div className="p-4 bg-surface-overlay/30">
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-xs text-gray-500 flex items-center gap-1.5">
                        🇰🇷 번역
                      </span>
                      <div className="flex items-center gap-2">
                        {item.tweet_url && (
                          <a
                            href={item.tweet_url}
                            target="_blank"
                            rel="noreferrer"
                            className="text-xs text-gray-500 hover:text-x-blue flex items-center gap-1"
                            onClick={e => e.stopPropagation()}
                          >
                            <ExternalLink size={11} />
                            원문
                          </a>
                        )}
                        <button
                          className="text-gray-500 hover:text-gray-300 transition-colors p-1"
                          onClick={e => { e.stopPropagation(); copy(item.translated_text, item.id) }}
                        >
                          {copied === item.id
                            ? <CheckCircle size={14} className="text-green-400" />
                            : <Copy size={14} />
                          }
                        </button>
                      </div>
                    </div>
                    <p className="text-gray-200 text-sm leading-relaxed whitespace-pre-wrap">
                      {item.translated_text}
                    </p>
                  </div>

                  {/* Original */}
                  <div className="p-4 border-t border-surface-border">
                    <div className="flex items-center gap-1.5 mb-2">
                      <span className="text-xs text-gray-600">🇺🇸 원문</span>
                    </div>
                    <p className="text-gray-600 text-sm leading-relaxed whitespace-pre-wrap">
                      {item.original_text}
                    </p>
                  </div>

                  {/* Footer */}
                  <div className="px-4 py-2 bg-surface-overlay/20 flex items-center gap-3 text-xs text-gray-600">
                    <Clock size={10} />
                    {formatDate(item.translated_at)}
                    <span className="text-gray-700">·</span>
                    트윗 ID: {item.tweet_id}
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
