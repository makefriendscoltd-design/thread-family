import { useState, useCallback } from 'react'
import { translateViaWS } from '../api'
import type { ProgressEvent, TranslationResult } from '../types'
import {
  Link2, Download, Copy, ExternalLink, ChevronDown, ChevronUp,
  CheckCircle, AlertCircle, Loader2, RefreshCw, Image, Video, FileText
} from 'lucide-react'

type Phase = 'idle' | 'working' | 'done' | 'error'

interface StepInfo {
  status: string
  message: string
  step?: number
  total?: number
}

export default function Translate() {
  const [url, setUrl] = useState('')
  const [downloadMedia, setDownloadMedia] = useState(true)
  const [phase, setPhase] = useState<Phase>('idle')
  const [steps, setSteps] = useState<StepInfo[]>([])
  const [result, setResult] = useState<TranslationResult | null>(null)
  const [error, setError] = useState('')
  const [cancelFn, setCancelFn] = useState<(() => void) | null>(null)
  const [expandedOriginals, setExpandedOriginals] = useState<Set<number>>(new Set())
  const [copiedIndex, setCopiedIndex] = useState<number | null>(null)

  const handleTranslate = useCallback(() => {
    if (!url.trim()) return
    setPhase('working')
    setSteps([])
    setResult(null)
    setError('')
    setExpandedOriginals(new Set())

    const cancel = translateViaWS(
      url.trim(),
      downloadMedia,
      (e: ProgressEvent) => {
        setSteps(prev => [...prev, { status: e.status, message: e.message, step: e.step, total: e.total }])
      },
      (res: TranslationResult) => {
        setResult(res)
        setPhase('done')
      },
      (msg: string) => {
        setError(msg)
        setPhase('error')
      }
    )
    setCancelFn(() => cancel)
  }, [url, downloadMedia])

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) handleTranslate()
  }

  const handleReset = () => {
    setPhase('idle')
    setSteps([])
    setResult(null)
    setError('')
    setUrl('')
  }

  const copyText = async (text: string, idx: number) => {
    await navigator.clipboard.writeText(text)
    setCopiedIndex(idx)
    setTimeout(() => setCopiedIndex(null), 2000)
  }

  const copyAllTranslations = async () => {
    if (!result) return
    const all = result.thread.map(t => t.translated).join('\n\n')
    await navigator.clipboard.writeText(all)
    setCopiedIndex(-1)
    setTimeout(() => setCopiedIndex(null), 2000)
  }

  const toggleOriginal = (idx: number) => {
    setExpandedOriginals(prev => {
      const next = new Set(prev)
      next.has(idx) ? next.delete(idx) : next.add(idx)
      return next
    })
  }

  const currentStep = steps[steps.length - 1]
  const progressPct = currentStep?.step && currentStep?.total
    ? (currentStep.step / currentStep.total) * 100
    : 0

  return (
    <div className="max-w-3xl mx-auto px-6 py-8">
      {/* Header */}
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-white mb-1">번역하기</h1>
        <p className="text-gray-400 text-sm">X.com 또는 Reddit 링크를 붙여넣으면 자연스러운 한국어로 번역합니다</p>
      </div>

      {/* Input card */}
      <div className="card p-5 mb-6">
        <div className="flex items-center gap-2 mb-3">
          <Link2 size={16} className="text-x-blue shrink-0" />
          <span className="text-sm font-medium text-gray-300">링크 붙여넣기</span>
          <span className="text-xs text-gray-600 ml-auto flex items-center gap-2">
            <span className="bg-surface-overlay px-2 py-0.5 rounded text-gray-500">𝕏 Twitter</span>
            <span className="bg-surface-overlay px-2 py-0.5 rounded text-gray-500">Reddit</span>
          </span>
        </div>
        <div className="flex gap-3">
          <input
            className="input text-sm"
            placeholder="https://x.com/... 또는 https://reddit.com/r/.../comments/..."
            value={url}
            onChange={e => setUrl(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={phase === 'working'}
          />
          <button
            className="btn-primary flex items-center gap-2 shrink-0"
            onClick={handleTranslate}
            disabled={!url.trim() || phase === 'working'}
          >
            {phase === 'working' ? (
              <Loader2 size={16} className="animate-spin" />
            ) : (
              <span>번역</span>
            )}
            {phase !== 'working' && <span>↵</span>}
          </button>
        </div>

        {/* Options */}
        <div className="flex items-center gap-4 mt-3 pt-3 border-t border-surface-border">
          <label className="flex items-center gap-2 cursor-pointer select-none">
            <input
              type="checkbox"
              className="w-4 h-4 rounded accent-x-blue"
              checked={downloadMedia}
              onChange={e => setDownloadMedia(e.target.checked)}
              disabled={phase === 'working'}
            />
            <span className="text-sm text-gray-400 flex items-center gap-1.5">
              <Download size={13} />
              미디어 자동 다운로드
            </span>
          </label>
          <span className="text-xs text-gray-600 ml-auto">Ctrl+Enter로 번역</span>
        </div>
      </div>

      {/* Progress */}
      {phase === 'working' && (
        <div className="card p-5 mb-6 animate-fade-in">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2 text-sm font-medium text-gray-300">
              <Loader2 size={16} className="animate-spin text-x-blue" />
              {currentStep?.message || '처리 중...'}
            </div>
            {cancelFn && (
              <button className="btn-ghost text-xs py-1.5 px-3" onClick={() => { cancelFn(); setPhase('error'); setError('취소됨') }}>
                취소
              </button>
            )}
          </div>
          <div className="progress-bar">
            <div className="progress-bar-fill" style={{ width: `${progressPct || 20}%` }} />
          </div>
          <div className="mt-3 space-y-1.5">
            {steps.map((s, i) => (
              <div key={i} className={`flex items-center gap-2 text-xs ${i === steps.length - 1 ? 'text-gray-300' : 'text-gray-600'}`}>
                {i === steps.length - 1
                  ? <Loader2 size={11} className="animate-spin text-x-blue" />
                  : <CheckCircle size={11} className="text-green-500" />
                }
                {s.message}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Error */}
      {phase === 'error' && (
        <div className="card p-5 mb-6 border-red-500/30 animate-fade-in">
          <div className="flex items-start gap-3">
            <AlertCircle size={18} className="text-red-400 shrink-0 mt-0.5" />
            <div className="flex-1">
              <p className="font-medium text-red-400 text-sm mb-1">오류 발생</p>
              <p className="text-gray-400 text-sm">{error}</p>
              {error.includes('ANTHROPIC_API_KEY') && (
                <p className="text-gray-500 text-xs mt-2">
                  → 설정 페이지에서 Claude API 키를 입력해주세요
                </p>
              )}
            </div>
            <button className="btn-ghost text-xs py-1.5 px-3" onClick={handleReset}>
              <RefreshCw size={13} />
            </button>
          </div>
        </div>
      )}

      {/* Result */}
      {phase === 'done' && result && (
        <div className="animate-slide-up space-y-4">
          {/* Meta */}
          <div className="card p-5">
            <div className="flex items-center justify-between">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-bold text-white">{result.author}</span>
                  {result.platform !== 'reddit' && (
                    <span className="text-gray-500 text-sm">@{result.username}</span>
                  )}
                  {result.is_thread && (
                    <span className="badge-blue">
                      {result.platform === 'reddit' ? `댓글 포함 ${result.tweet_count}개` : `타래 ${result.tweet_count}개`}
                    </span>
                  )}
                  {result.platform === 'reddit' && (
                    <span className="text-xs bg-orange-500/20 text-orange-400 px-2 py-0.5 rounded-full font-medium">Reddit</span>
                  )}
                </div>
                <a
                  href={result.tweet_url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-xs text-gray-500 hover:text-x-blue transition-colors flex items-center gap-1 mt-1"
                >
                  <ExternalLink size={11} />
                  원문 보기
                </a>
              </div>
              <div className="flex items-center gap-2">
                <button
                  className="btn-ghost text-xs py-1.5 px-3 flex items-center gap-1.5"
                  onClick={copyAllTranslations}
                >
                  {copiedIndex === -1 ? <CheckCircle size={13} className="text-green-400" /> : <Copy size={13} />}
                  {copiedIndex === -1 ? '복사됨!' : '전체 복사'}
                </button>
                <button className="btn-ghost text-xs py-1.5 px-3 flex items-center gap-1.5" onClick={handleReset}>
                  <RefreshCw size={13} />
                  새로
                </button>
              </div>
            </div>

            {/* Media info */}
            {result.media_paths.length > 0 && (
              <div className="mt-4 pt-4 border-t border-surface-border">
                <div className="flex items-center gap-2 text-xs text-gray-500 mb-2">
                  <Download size={12} className="text-green-400" />
                  <span className="text-green-400 font-medium">{result.media_paths.length}개 미디어 다운로드 완료</span>
                </div>
                <div className="flex flex-wrap gap-2">
                  {result.media_paths.map((p, i) => {
                    const ext = p.split('.').pop()?.toLowerCase() || ''
                    const isVideo = ['mp4', 'mkv', 'webm', 'gif'].includes(ext)
                    return (
                      <div key={i} className="flex items-center gap-1.5 bg-surface-overlay px-2.5 py-1.5 rounded-lg text-xs text-gray-400">
                        {isVideo ? <Video size={11} className="text-x-blue" /> : <Image size={11} className="text-x-blue" />}
                        {p.split('\\').pop()?.split('/').pop()}
                      </div>
                    )
                  })}
                </div>
              </div>
            )}
          </div>

          {/* Thread items */}
          {result.thread.map((item, i) => (
            <div key={item.tweet_id} className="card overflow-hidden">
              {/* Thread indicator */}
              {result.is_thread && (
                <div className="px-5 pt-3 pb-1 flex items-center gap-2">
                  <div className="w-1.5 h-1.5 rounded-full bg-x-blue" />
                  <span className="text-xs text-gray-500">
                    {i + 1} / {result.tweet_count}
                  </span>
                </div>
              )}

              <div className="p-5">
                {/* Korean translation */}
                <div className="bg-surface-overlay rounded-xl p-4 mb-3">
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex-1">
                      <div className="flex items-center gap-2 mb-2">
                        <span className="text-lg">🇰🇷</span>
                        <span className="text-xs font-semibold text-gray-400 uppercase tracking-wide">번역</span>
                      </div>
                      <p className="text-gray-100 text-[15px] leading-relaxed whitespace-pre-wrap">
                        {item.translated}
                      </p>
                    </div>
                    <button
                      className="shrink-0 p-2 rounded-lg hover:bg-surface-border transition-colors text-gray-500 hover:text-gray-300"
                      onClick={() => copyText(item.translated, i)}
                      title="복사"
                    >
                      {copiedIndex === i
                        ? <CheckCircle size={15} className="text-green-400" />
                        : <Copy size={15} />
                      }
                    </button>
                  </div>
                </div>

                {/* Original toggle */}
                <button
                  className="flex items-center gap-1.5 text-xs text-gray-500 hover:text-gray-400 transition-colors"
                  onClick={() => toggleOriginal(i)}
                >
                  {expandedOriginals.has(i) ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
                  원문 {expandedOriginals.has(i) ? '접기' : '보기'}
                  <span className="text-gray-600">🇺🇸</span>
                </button>

                {expandedOriginals.has(i) && (
                  <div className="mt-2 px-4 py-3 bg-surface-overlay/50 rounded-xl border-l-2 border-surface-border">
                    <p className="text-gray-500 text-sm leading-relaxed whitespace-pre-wrap">
                      {item.original}
                    </p>
                  </div>
                )}

                {/* Media thumbnails */}
                {item.media_urls.length > 0 && (
                  <div className="mt-3 flex gap-2 flex-wrap">
                    {item.media_urls.map((m, mi) => (
                      <a key={mi} href={m.url} target="_blank" rel="noreferrer"
                        className="flex items-center gap-1 bg-surface-overlay px-2.5 py-1.5 rounded-lg text-xs text-x-blue hover:bg-surface-border transition-colors">
                        {m.type === 'video' || m.type === 'gif'
                          ? <Video size={11} />
                          : <Image size={11} />}
                        {m.type === 'gif' ? 'GIF' : m.type === 'video' ? '동영상' : '이미지'}
                        <ExternalLink size={9} />
                      </a>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))}

          {/* Save info */}
          <div className="flex items-center gap-2 text-xs text-gray-600 px-1">
            <FileText size={11} />
            저장됨: {result.output_path.split('\\').pop()?.split('/').pop()}
          </div>
        </div>
      )}
    </div>
  )
}
