export type DraftStage = 'probe' | 'learn' | 'prove' | 'commit'

export type DraftState = {
  stage: DraftStage
  probe_answer: string
  learn_note: string
  probe_done: boolean
  learn_done: boolean
}

export type SessionDraft = DraftState & {
  updated_at: string | null
}

export type LearnBrief = {
  why: string
  key_points: string[]
  self_questions: string[]
}

export type UnitDetail = {
  id: string
  title: string
  summary: string
  target_level: number
  probe: string | null
  learn: LearnBrief | null
}

export type TaskKind = 'explain' | 'read_code' | 'write_snippet'

export type ProveCriterion = {
  id: string
  level: number
  statement: string
}

export type ProveTask = {
  id: string
  kind: TaskKind
  prompt: string
  criteria: ProveCriterion[]
}

export type ProveCriterionResult = {
  task_id: string
  criterion_id: string
  level: number
  met: boolean
  evidence_quote: string
  note: string
  status: 'verified' | 'unverifiable'
}

export type ProveResult = {
  criteria: ProveCriterionResult[]
  level_awarded: number
  missing_points: string[]
  suggested_blocker_unit_ids: string[]
  unverifiable: boolean
  model: string
  prompt_version: string
}

export type ProveAttempt = {
  id: number
  attempt_no: number
  status: string
  tasks: ProveTask[]
  answers: Record<string, string>
  result: ProveResult | null
  created_at: string
  graded_at: string | null
}

export class ApiError extends Error {
  status: number
  code?: string
  detail?: unknown

  constructor(status: number, message: string, code?: string, detail?: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.detail = detail
  }
}

const STAGES: DraftStage[] = ['probe', 'learn', 'prove', 'commit']

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((item) => typeof item === 'string')
}

function parseLearnBrief(value: unknown): LearnBrief | null {
  if (value === null || value === undefined) return null
  if (
    !isRecord(value) ||
    typeof value.why !== 'string' ||
    !isStringArray(value.key_points) ||
    !isStringArray(value.self_questions)
  ) {
    throw new Error('Dữ liệu Learn không hợp lệ.')
  }
  return {
    why: value.why,
    key_points: value.key_points,
    self_questions: value.self_questions,
  }
}

function parseUnitDetail(value: unknown): UnitDetail {
  if (!isRecord(value) || typeof value.id !== 'string' || typeof value.title !== 'string') {
    throw new Error('Dữ liệu unit không hợp lệ.')
  }
  const probe = value.probe
  if (probe !== null && probe !== undefined && typeof probe !== 'string') {
    throw new Error('Dữ liệu Probe không hợp lệ.')
  }
  if (
    typeof value.target_level !== 'number' ||
    !Number.isInteger(value.target_level) ||
    value.target_level < 1 ||
    value.target_level > 3
  ) {
    throw new Error('Dữ liệu unit không hợp lệ.')
  }
  return {
    id: value.id,
    title: value.title,
    summary: typeof value.summary === 'string' ? value.summary : '',
    target_level: value.target_level,
    probe: typeof probe === 'string' ? probe : null,
    learn: parseLearnBrief(value.learn),
  }
}

const TASK_KINDS: TaskKind[] = ['explain', 'read_code', 'write_snippet']

function parseProveCriterion(value: unknown): ProveCriterion {
  if (
    !isRecord(value) ||
    typeof value.id !== 'string' ||
    typeof value.level !== 'number' ||
    typeof value.statement !== 'string'
  ) {
    throw new Error('Dữ liệu đề Prove không hợp lệ.')
  }
  return { id: value.id, level: value.level, statement: value.statement }
}

function parseProveTask(value: unknown): ProveTask {
  if (
    !isRecord(value) ||
    typeof value.id !== 'string' ||
    !TASK_KINDS.includes(value.kind as TaskKind) ||
    typeof value.prompt !== 'string' ||
    !Array.isArray(value.criteria)
  ) {
    throw new Error('Dữ liệu đề Prove không hợp lệ.')
  }
  return {
    id: value.id,
    kind: value.kind as TaskKind,
    prompt: value.prompt,
    criteria: value.criteria.map(parseProveCriterion),
  }
}

function parseAnswers(value: unknown): Record<string, string> {
  if (!isRecord(value)) throw new Error('Dữ liệu bài làm Prove không hợp lệ.')
  const answers: Record<string, string> = {}
  for (const [key, item] of Object.entries(value)) {
    if (typeof item !== 'string') {
      throw new Error('Dữ liệu bài làm Prove không hợp lệ.')
    }
    answers[key] = item
  }
  return answers
}

function parseCriterionResult(value: unknown): ProveCriterionResult {
  if (
    !isRecord(value) ||
    typeof value.task_id !== 'string' ||
    typeof value.criterion_id !== 'string' ||
    typeof value.level !== 'number' ||
    typeof value.met !== 'boolean' ||
    typeof value.evidence_quote !== 'string' ||
    typeof value.note !== 'string' ||
    (value.status !== 'verified' && value.status !== 'unverifiable')
  ) {
    throw new Error('Dữ liệu kết quả Prove không hợp lệ.')
  }
  return {
    task_id: value.task_id,
    criterion_id: value.criterion_id,
    level: value.level,
    met: value.met,
    evidence_quote: value.evidence_quote,
    note: value.note,
    status: value.status,
  }
}

function parseProveResult(value: unknown, status: string): ProveResult | null {
  if (value === null || value === undefined) {
    if (status === 'graded') throw new Error('Dữ liệu kết quả Prove không hợp lệ.')
    return null
  }
  // Khi `in_progress`, backend chỉ lưu metadata model/prompt_version.
  if (!isRecord(value) || !Array.isArray(value.criteria)) {
    if (status === 'graded') throw new Error('Dữ liệu kết quả Prove không hợp lệ.')
    return null
  }
  if (
    typeof value.level_awarded !== 'number' ||
    !isStringArray(value.missing_points) ||
    !isStringArray(value.suggested_blocker_unit_ids) ||
    typeof value.unverifiable !== 'boolean' ||
    typeof value.model !== 'string' ||
    typeof value.prompt_version !== 'string'
  ) {
    throw new Error('Dữ liệu kết quả Prove không hợp lệ.')
  }
  return {
    criteria: value.criteria.map(parseCriterionResult),
    level_awarded: value.level_awarded,
    missing_points: value.missing_points,
    suggested_blocker_unit_ids: value.suggested_blocker_unit_ids,
    unverifiable: value.unverifiable,
    model: value.model,
    prompt_version: value.prompt_version,
  }
}

function parseProveAttempt(value: unknown): ProveAttempt {
  if (
    !isRecord(value) ||
    typeof value.id !== 'number' ||
    typeof value.attempt_no !== 'number' ||
    typeof value.status !== 'string' ||
    !Array.isArray(value.tasks) ||
    typeof value.created_at !== 'string' ||
    (value.graded_at !== null && value.graded_at !== undefined && typeof value.graded_at !== 'string')
  ) {
    throw new Error('Dữ liệu Prove không hợp lệ.')
  }
  return {
    id: value.id,
    attempt_no: value.attempt_no,
    status: value.status,
    tasks: value.tasks.map(parseProveTask),
    answers: parseAnswers(value.answers),
    result: parseProveResult(value.result, value.status),
    created_at: value.created_at,
    graded_at: typeof value.graded_at === 'string' ? value.graded_at : null,
  }
}

function parseDraftState(value: unknown): DraftState {
  if (
    !isRecord(value) ||
    !STAGES.includes(value.stage as DraftStage) ||
    typeof value.probe_answer !== 'string' ||
    typeof value.learn_note !== 'string' ||
    typeof value.probe_done !== 'boolean' ||
    typeof value.learn_done !== 'boolean'
  ) {
    throw new Error('Dữ liệu nháp không hợp lệ.')
  }
  return {
    stage: value.stage as DraftStage,
    probe_answer: value.probe_answer,
    learn_note: value.learn_note,
    probe_done: value.probe_done,
    learn_done: value.learn_done,
  }
}

function parseSessionDraft(value: unknown): SessionDraft {
  const state = parseDraftState(value)
  if (!isRecord(value)) throw new Error('Dữ liệu nháp không hợp lệ.')
  const updatedAt = value.updated_at
  if (updatedAt !== null && updatedAt !== undefined && typeof updatedAt !== 'string') {
    throw new Error('Dữ liệu nháp không hợp lệ.')
  }
  return { ...state, updated_at: typeof updatedAt === 'string' ? updatedAt : null }
}

async function readJson(response: Response): Promise<unknown> {
  try {
    return await response.json()
  } catch {
    return null
  }
}

function errorMessage(data: unknown, status: number): string {
  if (isRecord(data) && isRecord(data.error) && typeof data.error.message === 'string') {
    return data.error.message
  }
  return `Request thất bại: HTTP ${status}`
}

function errorCode(data: unknown): string | undefined {
  if (isRecord(data) && isRecord(data.error) && typeof data.error.code === 'string') {
    return data.error.code
  }
  return undefined
}

function errorDetail(data: unknown): unknown {
  if (isRecord(data) && isRecord(data.error)) return data.error.detail
  return undefined
}

async function requestJson(url: string, init?: RequestInit): Promise<unknown> {
  const response = await fetch(url, init)
  const data = await readJson(response)
  if (!response.ok) {
    throw new ApiError(
      response.status,
      errorMessage(data, response.status),
      errorCode(data),
      errorDetail(data),
    )
  }
  return data
}

export async function fetchUnit(unitId: string, signal?: AbortSignal): Promise<UnitDetail> {
  const data = await requestJson(`/api/units/${encodeURIComponent(unitId)}`, { signal })
  return parseUnitDetail(data)
}

export async function fetchDraft(unitId: string, signal?: AbortSignal): Promise<SessionDraft> {
  const data = await requestJson(`/api/sessions/${encodeURIComponent(unitId)}/draft`, { signal })
  return parseSessionDraft(data)
}

export async function putDraft(
  unitId: string,
  state: DraftState,
  options?: { keepalive?: boolean },
): Promise<SessionDraft> {
  const body: DraftState = {
    stage: state.stage,
    probe_answer: state.probe_answer,
    learn_note: state.learn_note,
    probe_done: state.probe_done,
    learn_done: state.learn_done,
  }
  const data = await requestJson(`/api/sessions/${encodeURIComponent(unitId)}/draft`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    keepalive: options?.keepalive ?? false,
  })
  return parseSessionDraft(data)
}

export async function fetchProve(
  unitId: string,
  signal?: AbortSignal,
): Promise<ProveAttempt | null> {
  const data = await requestJson(`/api/sessions/${encodeURIComponent(unitId)}/prove`, { signal })
  if (!isRecord(data) || !('attempt' in data)) {
    throw new Error('Dữ liệu Prove không hợp lệ.')
  }
  if (data.attempt === null || data.attempt === undefined) return null
  return parseProveAttempt(data.attempt)
}

export async function startProve(unitId: string): Promise<ProveAttempt> {
  const data = await requestJson(`/api/sessions/${encodeURIComponent(unitId)}/prove/start`, {
    method: 'POST',
  })
  if (!isRecord(data) || !('attempt' in data)) {
    throw new Error('Dữ liệu Prove không hợp lệ.')
  }
  return parseProveAttempt(data.attempt)
}

export async function putProveAnswers(
  unitId: string,
  attemptId: number,
  answers: Record<string, string>,
  options?: { keepalive?: boolean },
): Promise<void> {
  await requestJson(`/api/sessions/${encodeURIComponent(unitId)}/prove/${attemptId}/answers`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ answers }),
    keepalive: options?.keepalive ?? false,
  })
}

export async function submitProve(
  unitId: string,
  attemptId: number,
  answers: Record<string, string>,
): Promise<ProveAttempt> {
  const data = await requestJson(`/api/sessions/${encodeURIComponent(unitId)}/prove/submit`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ attempt_id: attemptId, answers }),
  })
  if (!isRecord(data) || !('attempt' in data)) {
    throw new Error('Dữ liệu Prove không hợp lệ.')
  }
  return parseProveAttempt(data.attempt)
}
