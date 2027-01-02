import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { Button } from '../components/Button'
import { Card } from '../components/Card'
import { ErrorState } from '../components/ErrorState'
import { LoadingState } from '../components/LoadingState'
import { PageHeader } from '../components/PageHeader'
import { RichText } from '../components/RichText'
import { ProveStep } from '../features/session/ProveStep'
import {
  ApiError,
  fetchDraft,
  fetchUnit,
  putDraft,
  type DraftStage,
  type DraftState,
  type SessionDraft,
  type UnitDetail,
} from '../features/session/api'

const STEPS: Array<{ stage: DraftStage; label: string }> = [
  { stage: 'probe', label: 'Probe' },
  { stage: 'learn', label: 'Learn' },
  { stage: 'prove', label: 'Prove' },
  { stage: 'commit', label: 'Commit' },
]

const AUTOSAVE_DEBOUNCE_MS = 500

type SaveStatus = 'idle' | 'saving' | 'saved' | 'error'

function stateFromDraft(draft: SessionDraft): DraftState {
  return {
    stage: draft.stage,
    probe_answer: draft.probe_answer,
    learn_note: draft.learn_note,
    probe_done: draft.probe_done,
    learn_done: draft.learn_done,
  }
}

function isUnitNotFound(error: unknown): boolean {
  return error instanceof ApiError && error.status === 404
}

export function SessionPage() {
  const { unitId = '' } = useParams<{ unitId: string }>()
  const [retrying, setRetrying] = useState(false)

  const unitQuery = useQuery({
    queryKey: ['unit', unitId],
    queryFn: ({ signal }) => fetchUnit(unitId, signal),
    retry: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  })
  const draftQuery = useQuery({
    queryKey: ['session-draft', unitId],
    queryFn: ({ signal }) => fetchDraft(unitId, signal),
    retry: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  })

  function handleRetry() {
    setRetrying(true)
    void Promise.allSettled([unitQuery.refetch(), draftQuery.refetch()]).finally(() =>
      setRetrying(false),
    )
  }

  if (unitQuery.isPending || draftQuery.isPending) {
    return <LoadingState message="Đang tải phiên học…" />
  }

  if (
    (unitQuery.isError && isUnitNotFound(unitQuery.error)) ||
    (draftQuery.isError && isUnitNotFound(draftQuery.error))
  ) {
    return (
      <div className="session-column">
        <PageHeader
          title="Không tìm thấy unit"
          description={`Unit '${unitId}' không có trong catalog hoặc đường dẫn bị sai.`}
        />
        <Card>
          <div className="card-body card-body-stack">
            <p className="error-text">Quay về Today để chọn unit khác.</p>
            <Link to="/" className="btn btn-primary">
              Về Today
            </Link>
          </div>
        </Card>
      </div>
    )
  }

  if (
    (unitQuery.isError && !unitQuery.data) ||
    (draftQuery.isError && !draftQuery.data)
  ) {
    return (
      <ErrorState
        title="Không tải được phiên học"
        description="Không tải được nội dung unit hoặc bản nháp. Kiểm tra backend đang chạy rồi bấm Thử lại."
        retrying={retrying}
        onRetry={handleRetry}
      />
    )
  }

  return (
    <SessionWorkspace
      key={`${unitId}:${unitQuery.data.id}`}
      unitId={unitId}
      unit={unitQuery.data}
      initialDraft={draftQuery.data}
    />
  )
}

type SessionWorkspaceProps = {
  unitId: string
  unit: UnitDetail
  initialDraft: SessionDraft
}

function SessionWorkspace({ unitId, unit, initialDraft }: SessionWorkspaceProps) {
  const [draft, setDraft] = useState<DraftState>(() => stateFromDraft(initialDraft))
  const [status, setStatus] = useState<SaveStatus>(
    initialDraft.updated_at === null ? 'idle' : 'saved',
  )

  const latestRef = useRef<DraftState>(draft)
  const revisionRef = useRef(0)
  const savedRevisionRef = useRef(0)
  const savingRef = useRef(false)
  const timerRef = useRef<number | null>(null)
  const mountedRef = useRef(true)

  function clearTimer() {
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current)
      timerRef.current = null
    }
  }

  function flushSave() {
    clearTimer()
    if (savedRevisionRef.current >= revisionRef.current) return
    if (savingRef.current) return

    const snapshot = latestRef.current
    const sentRevision = revisionRef.current
    savingRef.current = true
    setStatus('saving')

    putDraft(unitId, snapshot)
      .then(() => {
        savingRef.current = false
        if (!mountedRef.current) return
        savedRevisionRef.current = sentRevision
        if (revisionRef.current !== sentRevision) {
          flushSave()
        } else {
          setStatus('saved')
        }
      })
      .catch(() => {
        savingRef.current = false
        if (!mountedRef.current) return
        setStatus('error')
      })
  }

  function updateDraft(patch: Partial<DraftState>, immediate = false) {
    const next = { ...latestRef.current, ...patch }
    latestRef.current = next
    revisionRef.current += 1
    setDraft(next)
    setStatus('saving')
    clearTimer()
    if (immediate) {
      flushSave()
    } else {
      timerRef.current = window.setTimeout(flushSave, AUTOSAVE_DEBOUNCE_MS)
    }
  }

  useEffect(() => {
    mountedRef.current = true
    function handlePageHide() {
      if (savedRevisionRef.current >= revisionRef.current) return
      putDraft(unitId, latestRef.current, { keepalive: true }).catch(() => {})
    }
    window.addEventListener('pagehide', handlePageHide)
    return () => {
      mountedRef.current = false
      clearTimer()
      window.removeEventListener('pagehide', handlePageHide)
      if (savedRevisionRef.current < revisionRef.current) {
        putDraft(unitId, latestRef.current, { keepalive: true }).catch(() => {})
      }
    }
  }, [unitId])

  function isReachable(stage: DraftStage): boolean {
    if (stage === 'probe') return true
    if (stage === 'learn') return draft.probe_done
    if (stage === 'prove') return draft.learn_done
    return draft.stage === 'commit'
  }

  function isDone(stage: DraftStage): boolean {
    if (stage === 'probe') return draft.probe_done
    if (stage === 'learn') return draft.learn_done
    return false
  }

  function goToStep(stage: DraftStage) {
    if (stage === draft.stage || !isReachable(stage)) return
    updateDraft({ stage }, true)
  }

  function goToLearn() {
    if (latestRef.current.probe_answer.trim() === '') return
    updateDraft({ stage: 'learn', probe_done: true }, true)
  }

  function finishLearn() {
    updateDraft({ stage: 'prove', learn_done: true }, true)
  }

  const probeDisabled = draft.probe_answer.trim() === ''

  return (
    <div className="session-column">
      <PageHeader title={unit.title} description={unit.summary || undefined} />

      <nav aria-label="Các bước phiên học">
        <ol className="session-stepper">
          {STEPS.map((step, index) => {
            const current = draft.stage === step.stage
            const done = isDone(step.stage)
            const reachable = isReachable(step.stage)
            const stateLabel = done ? 'Đã xong' : reachable ? null : 'Chưa mở'
            return (
              <li key={step.stage}>
                <button
                  type="button"
                  className="session-step"
                  aria-current={current ? 'step' : undefined}
                  disabled={!reachable}
                  onClick={() => goToStep(step.stage)}
                >
                  <span className="session-step-index" aria-hidden="true">
                    {index + 1}
                  </span>
                  <span>{step.label}</span>
                  {stateLabel ? <span className="session-step-state">{stateLabel}</span> : null}
                </button>
              </li>
            )
          })}
        </ol>
      </nav>

      <Card>
        {draft.stage === 'probe' ? (
          <section aria-labelledby="session-step-title">
            <h2 id="session-step-title" className="card-title">
              Probe
            </h2>
            <p className="session-hint">
              Trả lời ngắn những gì bạn đã biết. Câu trả lời chỉ lưu vào nháp, không tính là bằng
              chứng.
            </p>
            <p className="session-question">
              {unit.probe ?? 'Unit này chưa có câu hỏi Probe.'}
            </p>
            <div className="session-field">
              <label htmlFor="probe-answer" className="session-label">
                Câu trả lời của bạn
              </label>
              <textarea
                id="probe-answer"
                className="session-textarea"
                rows={5}
                spellCheck={false}
                placeholder="Viết ngắn gọn, kể cả 'chưa biết' cũng được"
                value={draft.probe_answer}
                onChange={(event) => updateDraft({ probe_answer: event.target.value })}
                onBlur={flushSave}
              />
            </div>
            <div className="session-actions">
              <Button onClick={goToLearn} disabled={probeDisabled}>
                Sang Learn
              </Button>
            </div>
          </section>
        ) : null}

        {draft.stage === 'learn' ? (
          <section aria-labelledby="session-step-title">
            <h2 id="session-step-title" className="card-title">
              Learn
            </h2>
            {unit.learn ? (
              <div className="session-brief">
                <h3 className="session-subtitle">Vì sao học?</h3>
                <div className="session-rich-text">
                  <RichText text={unit.learn.why} />
                </div>
                <h3 className="session-subtitle">Ý chính</h3>
                <ul className="session-list">
                  {unit.learn.key_points.map((point) => (
                    <li key={point}>
                      <RichText text={point} />
                    </li>
                  ))}
                </ul>
                {unit.learn.self_questions.length > 0 ? (
                  <>
                    <h3 className="session-subtitle">Tự hỏi lại</h3>
                    <ul className="session-list">
                      {unit.learn.self_questions.map((question) => (
                        <li key={question}>
                          <RichText text={question} />
                        </li>
                      ))}
                    </ul>
                  </>
                ) : null}
              </div>
            ) : (
              <p className="session-hint">Unit này chưa có nội dung Learn.</p>
            )}
            <div className="session-field">
              <label htmlFor="learn-note" className="session-label">
                Ghi chú của bạn
              </label>
              <textarea
                id="learn-note"
                className="session-textarea"
                rows={4}
                spellCheck={false}
                placeholder="Ghi lại điều bạn muốn nhớ…"
                value={draft.learn_note}
                onChange={(event) => updateDraft({ learn_note: event.target.value })}
                onBlur={flushSave}
              />
            </div>
            <div className="session-actions">
              <Button onClick={finishLearn}>Đã học xong</Button>
            </div>
          </section>
        ) : null}

        {draft.stage === 'prove' ? (
          <ProveStep unitId={unit.id} targetLevel={unit.target_level} />
        ) : null}

        {draft.stage === 'commit' ? (
          <section aria-labelledby="session-step-title">
            <h2 id="session-step-title" className="card-title">
              Commit
            </h2>
            <p className="session-hint">
              Bước Commit sẽ ghi bằng chứng và cập nhật trạng thái unit. Chưa mở trong phiên bản
              này.
            </p>
            <span className="badge">Sẽ có ở M5/M6</span>
          </section>
        ) : null}

        {draft.stage !== 'prove' || status === 'error' ? (
        <div className="session-save">
          {status === 'saving' ? (
            <p className="session-save-text" role="status">
              Đang lưu…
            </p>
          ) : null}
          {status === 'saved' ? (
            <p className="session-save-text" role="status">
              Đã lưu
            </p>
          ) : null}
          {status === 'error' ? (
            <>
              <p className="session-save-text session-save-error" role="alert">
                Không lưu được nháp
              </p>
              <Button variant="secondary" onClick={flushSave}>
                Thử lại
              </Button>
            </>
          ) : null}
        </div>
        ) : null}
      </Card>
    </div>
  )
}
