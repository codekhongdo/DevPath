import { useEffect, useRef, useState } from 'react'
import { Button } from '../../components/Button'
import { RichText } from '../../components/RichText'
import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'
import {
  ApiError,
  fetchProve,
  putProveAnswers,
  startProve,
  submitProve,
  type ProveAttempt,
  type ProveTask,
  type TaskKind,
} from './api'

const AUTOSAVE_DEBOUNCE_MS = 500

const KIND_LABELS: Record<TaskKind, string> = {
  explain: 'Giải thích',
  read_code: 'Đọc hiểu code',
  write_snippet: 'Viết đoạn code',
}

type SaveStatus = 'idle' | 'saving' | 'saved' | 'error'

type LoadPhase = 'loading' | 'load-error' | 'ready'

type Action = 'idle' | 'starting' | 'submitting'

type ActionError = {
  kind: 'start' | 'submit'
  code?: string
  message: string
  missingEnv: string[]
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function toActionError(kind: 'start' | 'submit', error: unknown): ActionError {
  if (error instanceof ApiError) {
    let missingEnv: string[] = []
    if (isRecord(error.detail) && Array.isArray(error.detail.missing_env)) {
      missingEnv = error.detail.missing_env.filter(
        (item): item is string => typeof item === 'string',
      )
    }
    return { kind, code: error.code, message: error.message, missingEnv }
  }
  return {
    kind,
    message: error instanceof Error ? error.message : 'Có lỗi không xác định.',
    missingEnv: [],
  }
}

function actionErrorTitle(error: ActionError): string {
  if (error.code === 'llm_not_configured') return 'Thiếu cấu hình AI'
  return error.kind === 'start' ? 'Không soạn được đề Prove' : 'Không chấm được bài'
}

function actionErrorDescription(error: ActionError): string {
  if (error.code === 'llm_not_configured' && error.missingEnv.length > 0) {
    return `Thiếu biến ${error.missingEnv.join(', ')} trong file .env ở thư mục gốc repo (xem mẫu .env.example). Thêm biến rồi khởi động lại backend, sau đó bấm Thử lại.`
  }
  return error.message
}

function taskLabel(taskId: string, tasks: ProveTask[]): string {
  const index = tasks.findIndex((task) => task.id === taskId)
  return index >= 0 ? `Task ${index + 1}` : taskId
}

type ProveStepProps = {
  unitId: string
  targetLevel: number
}

export function ProveStep({ unitId, targetLevel }: ProveStepProps) {
  const [phase, setPhase] = useState<LoadPhase>('loading')
  const [loadError, setLoadError] = useState<string | null>(null)
  const [loadNonce, setLoadNonce] = useState(0)
  const [attempt, setAttempt] = useState<ProveAttempt | null>(null)
  const [action, setAction] = useState<Action>('idle')
  const [actionError, setActionError] = useState<ActionError | null>(null)

  const [answers, setAnswers] = useState<Record<string, string>>({})
  const [saveStatus, setSaveStatus] = useState<SaveStatus>('idle')

  const attemptRef = useRef<ProveAttempt | null>(null)
  const answersRef = useRef<Record<string, string>>({})
  const revisionRef = useRef(0)
  const savedRevisionRef = useRef(0)
  const failedRef = useRef(false)
  const savePromiseRef = useRef<Promise<void> | null>(null)
  const timerRef = useRef<number | null>(null)
  const mountedRef = useRef(true)

  function clearTimer() {
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current)
      timerRef.current = null
    }
  }

  function applyAttempt(next: ProveAttempt | null) {
    attemptRef.current = next
    setAttempt(next)
  }

  function beginEditing(next: ProveAttempt) {
    clearTimer()
    const base: Record<string, string> = {}
    for (const task of next.tasks) {
      base[task.id] = next.answers[task.id] ?? ''
    }
    answersRef.current = base
    setAnswers(base)
    revisionRef.current = 0
    savedRevisionRef.current = 0
    failedRef.current = false
    setSaveStatus('idle')
  }

  function retryLoad() {
    setPhase('loading')
    setLoadError(null)
    setActionError(null)
    setAction('idle')
    setLoadNonce((value) => value + 1)
  }

  useEffect(() => {
    let cancelled = false
    fetchProve(unitId)
      .then((result) => {
        if (cancelled) return
        applyAttempt(result)
        if (result && result.status === 'in_progress') beginEditing(result)
        setPhase('ready')
      })
      .catch((error: unknown) => {
        if (cancelled) return
        setLoadError(error instanceof Error ? error.message : 'Không tải được bước Prove.')
        setPhase('load-error')
      })
    return () => {
      cancelled = true
    }
  }, [unitId, loadNonce])

  async function doSaveLoop(): Promise<void> {
    while (true) {
      const current = attemptRef.current
      if (!current || current.status !== 'in_progress') return
      if (savedRevisionRef.current >= revisionRef.current) return
      if (failedRef.current) return
      const snapshot = { ...answersRef.current }
      const sentRevision = revisionRef.current
      if (mountedRef.current) setSaveStatus('saving')
      try {
        await putProveAnswers(unitId, current.id, snapshot)
      } catch {
        failedRef.current = true
        if (mountedRef.current && attemptRef.current?.id === current.id) {
          setSaveStatus('error')
        }
        return
      }
      savedRevisionRef.current = Math.max(savedRevisionRef.current, sentRevision)
      if (attemptRef.current?.id !== current.id) return
      if (savedRevisionRef.current >= revisionRef.current) {
        if (mountedRef.current) setSaveStatus('saved')
        return
      }
      // Còn thay đổi mới hơn (kể cả khi vừa rời bước Prove): gửi nốt tuần tự.
    }
  }

  function runSave(force = false): Promise<void> {
    if (savePromiseRef.current) return savePromiseRef.current
    if (force) failedRef.current = false
    const promise = doSaveLoop().finally(() => {
      if (savePromiseRef.current === promise) savePromiseRef.current = null
    })
    savePromiseRef.current = promise
    return promise
  }

  function flushSave() {
    clearTimer()
    void runSave(false)
  }

  useEffect(() => {
    function sendKeepaliveIfUnsaved() {
      const current = attemptRef.current
      if (!current || current.status !== 'in_progress') return
      if (savedRevisionRef.current >= revisionRef.current) return
      putProveAnswers(unitId, current.id, answersRef.current, { keepalive: true }).catch(() => {})
    }

    mountedRef.current = true
    function handlePageHide() {
      // Trang sắp đóng: gửi keepalive bản mới nhất kể cả khi đang có PUT bay.
      sendKeepaliveIfUnsaved()
    }
    window.addEventListener('pagehide', handlePageHide)
    return () => {
      mountedRef.current = false
      clearTimer()
      window.removeEventListener('pagehide', handlePageHide)
      // Rời bước trong SPA: nếu đang có PUT bay thì vòng lưu sẽ tự gửi nốt
      // bản mới hơn theo thứ tự; tránh gửi keepalive song song gây ghi đè ngược.
      if (!savePromiseRef.current) sendKeepaliveIfUnsaved()
    }
  }, [unitId])

  function updateAnswer(taskId: string, value: string) {
    const next = { ...answersRef.current, [taskId]: value }
    answersRef.current = next
    revisionRef.current += 1
    failedRef.current = false
    setAnswers(next)
    setActionError((current) => (current?.kind === 'submit' ? null : current))
    setSaveStatus('saving')
    clearTimer()
    timerRef.current = window.setTimeout(flushSave, AUTOSAVE_DEBOUNCE_MS)
  }

  function retrySave() {
    failedRef.current = false
    void runSave(true)
  }

  async function handleStart() {
    if (action !== 'idle') return
    clearTimer()
    setAction('starting')
    setActionError(null)
    try {
      const result = await startProve(unitId)
      if (!mountedRef.current) return
      applyAttempt(result)
      if (result.status === 'in_progress') beginEditing(result)
      setAction('idle')
    } catch (error) {
      if (!mountedRef.current) return
      setAction('idle')
      setActionError(toActionError('start', error))
    }
  }

  async function handleSubmit() {
    const current = attemptRef.current
    if (!current || current.status !== 'in_progress' || action !== 'idle') return
    clearTimer()
    setAction('submitting')
    setActionError(null)
    const snapshot = { ...answersRef.current }
    try {
      await runSave(true)
    } catch {
      // Không chặn nộp bài nếu autosave lỗi: submit gửi toàn bộ câu trả lời.
    }
    if (!mountedRef.current) return
    try {
      const result = await submitProve(unitId, current.id, snapshot)
      if (!mountedRef.current) return
      applyAttempt(result)
      setAction('idle')
    } catch (error) {
      if (!mountedRef.current) return
      setAction('idle')
      setActionError(toActionError('submit', error))
    }
  }

  function renderStartError(error: ActionError) {
    return (
      <div className="prove-state">
        <ErrorState
          title={actionErrorTitle(error)}
          description={actionErrorDescription(error)}
          onRetry={handleStart}
        />
      </div>
    )
  }

  return (
    <section aria-labelledby="session-step-title">
      <h2 id="session-step-title" className="card-title">
        Prove
      </h2>

      {phase === 'loading' ? (
        <div className="prove-state">
          <LoadingState message="Đang tải bước Prove…" />
        </div>
      ) : null}

      {phase === 'load-error' ? (
        <div className="prove-state">
          <ErrorState
            title="Không tải được bước Prove"
            description={loadError ?? 'Kiểm tra backend đang chạy rồi bấm Thử lại.'}
            onRetry={retryLoad}
          />
        </div>
      ) : null}

      {phase === 'ready' && action === 'starting' ? (
        <div className="prove-state">
          <LoadingState message="Đang soạn đề Prove…" />
        </div>
      ) : null}

      {phase === 'ready' && action !== 'starting' && !attempt ? (
        actionError?.kind === 'start' ? (
          renderStartError(actionError)
        ) : (
          <>
            <p className="session-hint">
              Bài Prove gồm 1–3 task ngắn có tiêu chí rõ ràng, soạn riêng cho unit này. Bài làm
              được lưu tự động.
            </p>
            <div className="session-actions">
              <Button onClick={() => void handleStart()}>Bắt đầu Prove</Button>
            </div>
          </>
        )
      ) : null}

      {phase === 'ready' &&
      action !== 'starting' &&
      attempt &&
      attempt.status === 'in_progress' ? (
        action === 'submitting' ? (
          <div className="prove-state">
            <LoadingState message="Đang chấm bài…" />
          </div>
        ) : (
          <ProveEditor
            attempt={attempt}
            answers={answers}
            saveStatus={saveStatus}
            actionError={actionError?.kind === 'submit' ? actionError : null}
            onChange={updateAnswer}
            onBlur={flushSave}
            onRetrySave={retrySave}
            onSubmit={() => void handleSubmit()}
            onRetrySubmit={() => void handleSubmit()}
          />
        )
      ) : null}

      {phase === 'ready' && action !== 'starting' && attempt && attempt.status === 'graded' ? (
        <>
          {actionError?.kind === 'start' ? renderStartError(actionError) : null}
          <ProveResultView
            attempt={attempt}
            targetLevel={targetLevel}
            onRestart={() => void handleStart()}
          />
        </>
      ) : null}
    </section>
  )
}

type ProveEditorProps = {
  attempt: ProveAttempt
  answers: Record<string, string>
  saveStatus: SaveStatus
  actionError: ActionError | null
  onChange: (taskId: string, value: string) => void
  onBlur: () => void
  onRetrySave: () => void
  onSubmit: () => void
  onRetrySubmit: () => void
}

function ProveEditor({
  attempt,
  answers,
  saveStatus,
  actionError,
  onChange,
  onBlur,
  onRetrySave,
  onSubmit,
  onRetrySubmit,
}: ProveEditorProps) {
  const missingTasks = attempt.tasks.filter((task) => (answers[task.id] ?? '').trim() === '')

  return (
    <>
      <p className="session-hint">
        Trả lời từng task bên dưới. Bài được lưu tự động; khi nộp, hệ thống chấm theo từng tiêu
        chí.
      </p>

      <div className="prove-tasks">
        {attempt.tasks.map((task, index) => {
          const answerId = `prove-answer-${task.id}`
          return (
            <article key={task.id} className="prove-task">
              <div className="prove-task-head">
                <span className="badge">{KIND_LABELS[task.kind]}</span>
                <h3 className="session-subtitle">Task {index + 1}</h3>
              </div>
              <div className="prove-prompt">
                <RichText text={task.prompt} />
              </div>
              <div className="prove-criteria">
                <p className="prove-criteria-title">Tiêu chí chấm</p>
                <ul className="session-list">
                  {task.criteria.map((criterion) => (
                    <li key={criterion.id}>
                      <span className="prove-level">Bậc {criterion.level}:</span>{' '}
                      <RichText text={criterion.statement} />
                    </li>
                  ))}
                </ul>
              </div>
              <div className="session-field">
                <label htmlFor={answerId} className="session-label">
                  Câu trả lời cho Task {index + 1}
                </label>
                <textarea
                  id={answerId}
                  className="session-textarea"
                  rows={5}
                  spellCheck={false}
                  value={answers[task.id] ?? ''}
                  onChange={(event) => onChange(task.id, event.target.value)}
                  onBlur={onBlur}
                />
              </div>
            </article>
          )
        })}
      </div>

      {actionError ? (
        <div className="prove-state">
          <ErrorState
            title={actionErrorTitle(actionError)}
            description={actionErrorDescription(actionError)}
            onRetry={onRetrySubmit}
          />
        </div>
      ) : null}

      {missingTasks.length > 0 ? (
        <p className="session-hint">
          Còn thiếu câu trả lời cho: {missingTasks.map((task) => taskLabel(task.id, attempt.tasks)).join(', ')}.
        </p>
      ) : null}

      <div className="session-actions session-actions-save">
        <Button onClick={onSubmit} disabled={missingTasks.length > 0}>
          Nộp bài
        </Button>
        {saveStatus === 'saving' ? (
          <p className="session-save-text" role="status">
            Đang lưu…
          </p>
        ) : null}
        {saveStatus === 'saved' ? (
          <p className="session-save-text" role="status">
            Đã lưu
          </p>
        ) : null}
        {saveStatus === 'error' ? (
          <>
            <p className="session-save-text session-save-error" role="alert">
              Không lưu được bài làm
            </p>
            <Button variant="secondary" onClick={onRetrySave}>
              Thử lại
            </Button>
          </>
        ) : null}
      </div>
    </>
  )
}

type ProveResultViewProps = {
  attempt: ProveAttempt
  targetLevel: number
  onRestart: () => void
}

function ProveResultView({ attempt, targetLevel, onRestart }: ProveResultViewProps) {
  const result = attempt.result
  const criterionStatements = new Map<string, string>()
  for (const task of attempt.tasks) {
    for (const criterion of task.criteria) {
      criterionStatements.set(`${task.id}:${criterion.id}`, criterion.statement)
    }
  }

  return (
    <>
      <p className="prove-m5-note">
        M5 chỉ chấm, chưa ghi bằng chứng — Commit ở M6.
      </p>

      {result ? (
        <>
          <p className="prove-result-meta">
            Bậc đạt được: {result.level_awarded} / {targetLevel}
          </p>
          {result.unverifiable ? (
            <p className="prove-warning" role="status">
              Có tiêu chí không xác minh được trích dẫn từ bài làm nên không được tính bậc.
            </p>
          ) : null}

          <h3 className="prove-section-title">Từng tiêu chí</h3>
          <ul className="prove-criteria-list">
            {result.criteria.map((item) => {
              const passed = item.met && item.status === 'verified'
              const statusLabel =
                item.status === 'unverifiable'
                  ? 'Chưa xác minh được'
                  : item.met
                    ? 'Đạt'
                    : 'Chưa đạt'
              return (
                <li key={`${item.task_id}-${item.criterion_id}`} className="prove-criterion">
                  <div className="prove-criterion-head">
                    <span className="badge">{taskLabel(item.task_id, attempt.tasks)}</span>
                    <span className="badge">Bậc {item.level}</span>
                    <span
                      className={
                        passed ? 'prove-pill prove-pill-ok' : 'prove-pill prove-pill-fail'
                      }
                    >
                      {statusLabel}
                    </span>
                  </div>
                  {criterionStatements.get(`${item.task_id}:${item.criterion_id}`) ? (
                    <div className="prove-criterion-statement">
                      <RichText
                        text={criterionStatements.get(`${item.task_id}:${item.criterion_id}`) ?? ''}
                      />
                    </div>
                  ) : null}
                  {item.evidence_quote ? (
                    <p className="prove-quote">
                      Căn cứ: “<RichText text={item.evidence_quote} />”
                    </p>
                  ) : null}
                  {item.note ? (
                    <div className="prove-criterion-note">
                      <RichText text={item.note} />
                    </div>
                  ) : null}
                </li>
              )
            })}
          </ul>

          {result.missing_points.length > 0 ? (
            <>
              <h3 className="prove-section-title">Ý còn thiếu</h3>
              <ul className="session-list">
                {result.missing_points.map((point) => (
                  <li key={point}>
                    <RichText text={point} />
                  </li>
                ))}
              </ul>
            </>
          ) : null}

          {result.suggested_blocker_unit_ids.length > 0 ? (
            <>
              <h3 className="prove-section-title">Unit nên xem lại</h3>
              <ul className="session-list">
                {result.suggested_blocker_unit_ids.map((id) => (
                  <li key={id}>{id}</li>
                ))}
              </ul>
              <p className="prove-blocker-note">
                Chỉ là gợi ý — chưa tạo nợ hay detour.
              </p>
            </>
          ) : null}
        </>
      ) : (
        <p className="session-hint">Chưa có kết quả chấm cho bài này.</p>
      )}

      <div className="session-actions">
        <Button onClick={onRestart}>Làm lại Prove</Button>
      </div>
    </>
  )
}
