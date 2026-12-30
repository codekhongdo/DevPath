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
  probe: string | null
  learn: LearnBrief | null
}

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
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
  return {
    id: value.id,
    title: value.title,
    summary: typeof value.summary === 'string' ? value.summary : '',
    probe: typeof probe === 'string' ? probe : null,
    learn: parseLearnBrief(value.learn),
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

async function requestJson(url: string, init?: RequestInit): Promise<unknown> {
  const response = await fetch(url, init)
  const data = await readJson(response)
  if (!response.ok) {
    throw new ApiError(response.status, errorMessage(data, response.status))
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
