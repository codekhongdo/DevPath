import { act, cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ProveAttempt, ProveResult } from './api'
import { ProveStep } from './ProveStep'

const TASKS = [
  {
    id: 't1',
    kind: 'explain' as const,
    prompt: 'Giải thích venv dùng để làm gì.',
    criteria: [
      { id: 'c1', level: 1, statement: 'Nêu được tác dụng của venv.' },
      { id: 'c2', level: 2, statement: 'Nêu vấn đề khi không tách môi trường.' },
    ],
  },
  {
    id: 't2',
    kind: 'read_code' as const,
    prompt: 'Đọc đoạn code và chỉ lỗi.',
    criteria: [{ id: 'c3', level: 2, statement: 'Chỉ ra lỗi ở dòng 3.' }],
  },
]

const PASSING_RESULT: ProveResult = {
  criteria: [
    {
      task_id: 't1',
      criterion_id: 'c1',
      level: 1,
      met: true,
      evidence_quote: 'Tác dụng là kiểm tra dữ liệu.',
      note: 'Đủ ý bậc 1.',
      status: 'verified',
    },
    {
      task_id: 't1',
      criterion_id: 'c2',
      level: 2,
      met: true,
      evidence_quote: 'Vấn đề là thiếu null check.',
      note: 'Đủ ý bậc 2.',
      status: 'verified',
    },
    {
      task_id: 't2',
      criterion_id: 'c3',
      level: 2,
      met: false,
      evidence_quote: '',
      note: 'Chưa chỉ ra dòng 3.',
      status: 'verified',
    },
  ],
  level_awarded: 2,
  missing_points: ['Chỉ ra lỗi ở dòng 3.'],
  suggested_blocker_unit_ids: ['py-basics-2'],
  unverifiable: false,
  model: 'fake-model',
  prompt_version: 'prove-v1',
}

const UNVERIFIABLE_RESULT: ProveResult = {
  criteria: [
    {
      task_id: 't1',
      criterion_id: 'c1',
      level: 1,
      met: true,
      evidence_quote: 'Tác dụng là kiểm tra dữ liệu.',
      note: 'Đủ ý bậc 1.',
      status: 'verified',
    },
    {
      task_id: 't1',
      criterion_id: 'c2',
      level: 2,
      met: false,
      evidence_quote: 'câu không hề có trong bài',
      note: 'Trích dẫn không xác minh được.',
      status: 'unverifiable',
    },
    {
      task_id: 't2',
      criterion_id: 'c3',
      level: 2,
      met: false,
      evidence_quote: '',
      note: 'Chưa đạt.',
      status: 'verified',
    },
  ],
  level_awarded: 1,
  missing_points: ['Chỉ ra lỗi ở dòng 3.'],
  suggested_blocker_unit_ids: [],
  unverifiable: true,
  model: 'fake-model',
  prompt_version: 'prove-v1',
}

function makeAttempt(overrides: Partial<ProveAttempt> = {}): ProveAttempt {
  return {
    id: 1,
    attempt_no: 1,
    status: 'in_progress',
    tasks: TASKS,
    answers: {},
    result: { model: 'fake-model', prompt_version: 'prove-v1' } as unknown as ProveResult,
    created_at: '2026-12-31T10:00:00Z',
    graded_at: null,
    ...overrides,
  }
}

function makeGraded(result: ProveResult = PASSING_RESULT, overrides: Partial<ProveAttempt> = {}) {
  return makeAttempt({
    status: 'graded',
    answers: { t1: 'Tác dụng là kiểm tra dữ liệu.', t2: 'Lỗi ở dòng 3' },
    result,
    graded_at: '2026-12-31T10:05:00Z',
    ...overrides,
  })
}

function okResponse(data: unknown): Response {
  return { ok: true, status: 200, json: async () => data } as unknown as Response
}

function errorResponse(status: number, code: string, message: string, detail?: unknown): Response {
  return {
    ok: false,
    status,
    json: async () => ({ error: { code, message, ...(detail === undefined ? {} : { detail }) } }),
  } as unknown as Response
}

function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (reason?: unknown) => void
  const promise = new Promise<T>((res, rej) => {
    resolve = res
    reject = rej
  })
  return { promise, resolve, reject }
}

type Handler = (url: string, init: RequestInit | undefined) => Response | Promise<Response> | undefined

type ApiOptions = {
  initial?: ProveAttempt | null
  startHandler?: Handler
  putHandler?: (body: { answers: Record<string, string> }, call: number) => Response | Promise<Response>
  submitHandler?: (body: { attempt_id: number; answers: Record<string, string> }, call: number) => Response | Promise<Response>
}

function setupApi(options: ApiOptions = {}) {
  let stored: ProveAttempt | null = options.initial ?? null
  let startCalls = 0
  let putCalls = 0
  let submitCalls = 0
  const putBodies: Array<{ answers: Record<string, string> }> = []
  const putInits: RequestInit[] = []
  const submitBodies: Array<{ attempt_id: number; answers: Record<string, string> }> = []

  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input)
    const method = init?.method ?? 'GET'
    const base = '/api/sessions/py-setup/prove'

    if (url === base && method === 'GET') {
      return okResponse({ attempt: stored })
    }
    if (url === `${base}/start` && method === 'POST') {
      startCalls += 1
      const custom = options.startHandler?.(url, init)
      if (custom) return custom
      const gradedCount = stored?.status === 'graded' ? stored.attempt_no : 0
      stored = makeAttempt({
        id: gradedCount + 1,
        attempt_no: gradedCount + 1,
        status: 'in_progress',
        answers: {},
      })
      return okResponse({ attempt: stored })
    }
    const putMatch = url.match(/\/api\/sessions\/py-setup\/prove\/(\d+)\/answers$/)
    if (putMatch && method === 'PUT') {
      putCalls += 1
      const body = JSON.parse(String(init?.body)) as { answers: Record<string, string> }
      putBodies.push(body)
      putInits.push(init ?? {})
      const custom = options.putHandler?.(body, putCalls)
      if (custom) {
        const response = await custom
        if (response.ok && stored) stored = { ...stored, answers: body.answers }
        return response
      }
      if (stored) stored = { ...stored, answers: body.answers }
      return okResponse({ saved: true })
    }
    if (url === `${base}/submit` && method === 'POST') {
      submitCalls += 1
      const body = JSON.parse(String(init?.body)) as {
        attempt_id: number
        answers: Record<string, string>
      }
      submitBodies.push(body)
      const custom = options.submitHandler?.(body, submitCalls)
      if (custom) return custom
      stored = makeGraded(PASSING_RESULT, { answers: body.answers })
      return okResponse({ attempt: stored })
    }
    return errorResponse(404, 'not_found', `Unexpected ${method} ${url}`)
  })

  vi.stubGlobal('fetch', fetchMock)
  return {
    fetchMock,
    putBodies,
    putInits,
    submitBodies,
    getStored: () => stored,
    setStored: (next: ProveAttempt | null) => {
      stored = next
    },
    getStartCalls: () => startCalls,
    getPutCalls: () => putCalls,
    getSubmitCalls: () => submitCalls,
  }
}

function renderProve(targetLevel = 3) {
  return render(<ProveStep unitId="py-setup" targetLevel={targetLevel} />)
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('ProveStep', () => {
  it('chưa có attempt: hiện loading, bấm Bắt đầu Prove, loading soạn đề rồi hiện task + tiêu chí', async () => {
    const user = userEvent.setup()
    const startDeferred = deferred<Response>()
    const api = setupApi({ initial: null, startHandler: () => startDeferred.promise })
    const { container } = renderProve()

    expect(screen.getByText('Đang tải bước Prove…')).toBeTruthy()
    const startButton = await screen.findByRole('button', { name: 'Bắt đầu Prove' })
    expect(api.getStartCalls()).toBe(0)

    await user.click(startButton)
    expect(screen.getByText('Đang soạn đề Prove…')).toBeTruthy()
    expect(api.getStartCalls()).toBe(1)

    await act(async () => {
      startDeferred.resolve(okResponse({ attempt: makeAttempt() }))
    })

    expect(await screen.findByText('Giải thích venv dùng để làm gì.')).toBeTruthy()
    expect(screen.getByText('Đọc đoạn code và chỉ lỗi.')).toBeTruthy()
    expect(screen.getByText('Nêu được tác dụng của venv.')).toBeTruthy()
    expect(screen.getByText('Chỉ ra lỗi ở dòng 3.')).toBeTruthy()
    expect(screen.getByText('Giải thích')).toBeTruthy()
    expect(screen.getByText('Đọc hiểu code')).toBeTruthy()
    expect(screen.getByLabelText('Câu trả lời cho Task 1')).toBeTruthy()
    expect(screen.getByLabelText('Câu trả lời cho Task 2')).toBeTruthy()
    expect(container.querySelectorAll('.doodle').length).toBe(0)
    expect(container.querySelectorAll('.mark').length).toBe(0)
  })

  it('autosave qua PUT khi blur, lỗi PUT giữ chữ + Thử lại, resume sau remount giữ bài', async () => {
    const user = userEvent.setup()
    const api = setupApi({
      initial: makeAttempt(),
      putHandler: (_body, call) =>
        call === 1
          ? errorResponse(503, 'unavailable', 'Backend bận.')
          : okResponse({ saved: true }),
    })
    const first = renderProve()
    const answer1 = (await screen.findByLabelText('Câu trả lời cho Task 1')) as HTMLTextAreaElement
    await user.type(answer1, 'Tác dụng là kiểm tra dữ liệu.')
    await user.tab()

    expect(await screen.findByText('Không lưu được bài làm')).toBeTruthy()
    expect(answer1.value).toBe('Tác dụng là kiểm tra dữ liệu.')
    expect(api.putBodies[0]?.answers.t1).toBe('Tác dụng là kiểm tra dữ liệu.')

    await user.click(screen.getByRole('button', { name: 'Thử lại' }))
    expect(await screen.findByText('Đã lưu')).toBeTruthy()
    expect(api.getPutCalls()).toBe(2)
    expect(api.getStored()?.answers.t1).toBe('Tác dụng là kiểm tra dữ liệu.')
    first.unmount()

    renderProve()
    const restored = (await screen.findByLabelText('Câu trả lời cho Task 1')) as HTMLTextAreaElement
    expect(restored.value).toBe('Tác dụng là kiểm tra dữ liệu.')
    expect(screen.getByText('Giải thích venv dùng để làm gì.')).toBeTruthy()
  })

  it('debounce 500ms tự lưu khi không blur', async () => {
    const user = userEvent.setup()
    const api = setupApi({ initial: makeAttempt() })
    renderProve()
    const answer1 = (await screen.findByLabelText('Câu trả lời cho Task 1')) as HTMLTextAreaElement
    await user.type(answer1, 'venv')
    expect(api.getPutCalls()).toBe(0)
    await waitFor(() => expect(api.getPutCalls()).toBe(1), { timeout: 1500 })
    expect(api.putBodies[0]?.answers.t1).toBe('venv')
    expect(await screen.findByText('Đã lưu')).toBeTruthy()
  })

  it('nút Nộp bài disable khi còn task trống, bật khi đủ; submit loading rồi hiện kết quả đầy đủ', async () => {
    const user = userEvent.setup()
    const submitDeferred = deferred<Response>()
    const api = setupApi({
      initial: makeAttempt(),
      submitHandler: () => submitDeferred.promise,
    })
    const { container } = renderProve()
    const submit = (await screen.findByRole('button', { name: 'Nộp bài' })) as HTMLButtonElement
    expect(submit.disabled).toBe(true)
    expect(screen.getByText(/Còn thiếu câu trả lời cho: Task 1, Task 2\./)).toBeTruthy()

    const answer1 = screen.getByLabelText('Câu trả lời cho Task 1')
    const answer2 = screen.getByLabelText('Câu trả lời cho Task 2')
    await user.type(answer1, 'Tác dụng là kiểm tra dữ liệu. Vấn đề là thiếu null check.')
    expect(submit.disabled).toBe(true)
    await user.type(answer2, 'Lỗi ở dòng 3')
    expect(submit.disabled).toBe(false)

    await user.click(submit)
    expect(await screen.findByText('Đang chấm bài…')).toBeTruthy()
    expect(api.submitBodies[0]).toEqual({
      attempt_id: 1,
      answers: {
        t1: 'Tác dụng là kiểm tra dữ liệu. Vấn đề là thiếu null check.',
        t2: 'Lỗi ở dòng 3',
      },
    })

    await act(async () => {
      submitDeferred.resolve(
        okResponse({
          attempt: makeGraded(PASSING_RESULT, {
            answers: api.submitBodies[0]!.answers,
          }),
        }),
      )
    })

    expect(await screen.findByText('Bậc đạt được: 2 / 3')).toBeTruthy()
    expect(screen.getByText('M5 chỉ chấm, chưa ghi bằng chứng — Commit ở M6.')).toBeTruthy()
    expect(screen.getByText('Nêu được tác dụng của venv.')).toBeTruthy()
    expect(screen.getByText('Căn cứ: “Tác dụng là kiểm tra dữ liệu.”')).toBeTruthy()
    expect(screen.getByText('Đủ ý bậc 2.')).toBeTruthy()
    expect(screen.getAllByText('Đạt').length).toBe(2)
    expect(screen.getAllByText('Chưa đạt').length).toBe(1)
    expect(screen.getByText('Ý còn thiếu')).toBeTruthy()
    expect(screen.getAllByText('Chỉ ra lỗi ở dòng 3.').length).toBe(2)
    expect(screen.getByText('Unit nên xem lại')).toBeTruthy()
    expect(screen.getByText('py-basics-2')).toBeTruthy()
    expect(screen.getByText('Chỉ là gợi ý — chưa tạo nợ hay detour.')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Làm lại Prove' })).toBeTruthy()
    expect(container.querySelectorAll('.doodle').length).toBe(0)
    expect(container.querySelectorAll('.mark').length).toBe(0)
  })

  it('kết quả unverifiable hiện nhãn Chưa xác minh được + cảnh báo không tính bậc', async () => {
    setupApi({ initial: makeGraded(UNVERIFIABLE_RESULT) })
    renderProve()
    expect(await screen.findByText('Bậc đạt được: 1 / 3')).toBeTruthy()
    expect(screen.getByText('Chưa xác minh được')).toBeTruthy()
    expect(
      screen.getByText(
        'Có tiêu chí không xác minh được trích dẫn từ bài làm nên không được tính bậc.',
      ),
    ).toBeTruthy()
  })

  it('thiếu env khi bắt đầu: hiện tên biến + hướng dẫn .env, Thử lại thành công', async () => {
    const user = userEvent.setup()
    const api = setupApi({
      initial: null,
      startHandler: (_url, _init) => undefined,
    })
    let first = true
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      if (url === '/api/sessions/py-setup/prove' && (init?.method ?? 'GET') === 'GET') {
        return okResponse({ attempt: null })
      }
      if (url === '/api/sessions/py-setup/prove/start' && init?.method === 'POST') {
        if (first) {
          first = false
          return errorResponse(
            503,
            'llm_not_configured',
            'Thiếu cấu hình LLM trong .env: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL.',
            { missing_env: ['LLM_BASE_URL', 'LLM_API_KEY', 'LLM_MODEL'] },
          )
        }
        return okResponse({ attempt: makeAttempt() })
      }
      return api.fetchMock(input, init)
    })
    vi.stubGlobal('fetch', fetchMock)
    renderProve()

    await user.click(await screen.findByRole('button', { name: 'Bắt đầu Prove' }))
    expect(await screen.findByText('Thiếu cấu hình AI')).toBeTruthy()
    expect(screen.getByText(/LLM_BASE_URL, LLM_API_KEY, LLM_MODEL/)).toBeTruthy()
    expect(screen.getByText(/\.env/)).toBeTruthy()
    expect(screen.getByText(/\.env\.example/)).toBeTruthy()

    await user.click(screen.getByRole('button', { name: 'Thử lại' }))
    expect(await screen.findByText('Giải thích venv dùng để làm gì.')).toBeTruthy()
  })

  it('lỗi AI khi soạn đề và khi chấm bài: báo lỗi + Thử lại, giữ nguyên câu trả lời', async () => {
    const user = userEvent.setup()
    let submitFail = true
    const api = setupApi({
      initial: makeAttempt(),
      submitHandler: () =>
        submitFail
          ? errorResponse(502, 'ai_error', 'LLM không phản hồi sau 2 lần thử.')
          : okResponse({ attempt: makeGraded() }),
    })
    renderProve()
    const answer1 = (await screen.findByLabelText('Câu trả lời cho Task 1')) as HTMLTextAreaElement
    const answer2 = screen.getByLabelText('Câu trả lời cho Task 2') as HTMLTextAreaElement
    await user.type(answer1, 'Bài làm đang gõ')
    await user.type(answer2, 'Lỗi ở dòng 3')
    await user.tab()

    await user.click(screen.getByRole('button', { name: 'Nộp bài' }))
    expect(await screen.findByText('Không chấm được bài')).toBeTruthy()
    expect(screen.getByText('LLM không phản hồi sau 2 lần thử.')).toBeTruthy()
    expect(answer1.value).toBe('Bài làm đang gõ')
    expect(api.getStored()?.status).toBe('in_progress')

    submitFail = false
    await user.click(screen.getByRole('button', { name: 'Thử lại' }))
    expect(await screen.findByText('M5 chỉ chấm, chưa ghi bằng chứng — Commit ở M6.')).toBeTruthy()
    expect(api.getSubmitCalls()).toBe(2)
  })

  it('lỗi AI khi bắt đầu đề hiện thông báo và Thử lại', async () => {
    const user = userEvent.setup()
    let fail = true
    const api = setupApi({
      initial: null,
      startHandler: () =>
        fail
          ? errorResponse(502, 'ai_error', 'Không gọi được LLM.')
          : okResponse({ attempt: makeAttempt() }),
    })
    renderProve()
    await user.click(await screen.findByRole('button', { name: 'Bắt đầu Prove' }))
    expect(await screen.findByText('Không soạn được đề Prove')).toBeTruthy()
    expect(screen.getByText('Không gọi được LLM.')).toBeTruthy()
    fail = false
    await user.click(screen.getByRole('button', { name: 'Thử lại' }))
    expect(await screen.findByText('Giải thích venv dùng để làm gì.')).toBeTruthy()
    expect(api.getStartCalls()).toBe(2)
  })

  it('resume attempt in_progress khôi phục đề + câu trả lời mà không gọi start', async () => {
    const api = setupApi({
      initial: makeAttempt({ answers: { t1: 'bài cũ', t2: 'lỗi cũ' } }),
    })
    renderProve()
    const answer1 = (await screen.findByLabelText(
      'Câu trả lời cho Task 1',
    )) as HTMLTextAreaElement
    const answer2 = screen.getByLabelText('Câu trả lời cho Task 2') as HTMLTextAreaElement
    expect(answer1.value).toBe('bài cũ')
    expect(answer2.value).toBe('lỗi cũ')
    expect(api.getStartCalls()).toBe(0)
    expect(api.getPutCalls()).toBe(0)
  })

  it('lỗi tải bước Prove hiện thông báo + Thử lại tải lại thành công', async () => {
    const user = userEvent.setup()
    let fail = true
    const base = setupApi({ initial: makeAttempt({ answers: { t1: 'đã có' } }) })
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      if (url === '/api/sessions/py-setup/prove' && (init?.method ?? 'GET') === 'GET' && fail) {
        fail = false
        return errorResponse(500, 'internal_error', 'Lỗi máy chủ tạm thời.')
      }
      return base.fetchMock(input, init)
    })
    vi.stubGlobal('fetch', fetchMock)
    renderProve()

    expect(await screen.findByText('Không tải được bước Prove')).toBeTruthy()
    expect(screen.getByText('Lỗi máy chủ tạm thời.')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Thử lại' }))
    expect(await screen.findByText('Giải thích venv dùng để làm gì.')).toBeTruthy()
    expect(
      (screen.getByLabelText('Câu trả lời cho Task 1') as HTMLTextAreaElement).value,
    ).toBe('đã có')
  })

  it('autosave gửi tuần tự: chữ mới trong lúc PUT đang bay chờ PUT trước xong mới gửi', async () => {
    const user = userEvent.setup()
    const firstPut = deferred<Response>()
    const api = setupApi({
      initial: makeAttempt(),
      putHandler: (_body, call) =>
        call === 1 ? firstPut.promise : okResponse({ saved: true }),
    })
    renderProve()
    const answer1 = (await screen.findByLabelText('Câu trả lời cho Task 1')) as HTMLTextAreaElement

    await user.type(answer1, 'A')
    await user.tab()
    await waitFor(() => expect(api.getPutCalls()).toBe(1))
    expect(api.putBodies[0]?.answers.t1).toBe('A')
    expect(screen.getByText('Đang lưu…')).toBeTruthy()

    await user.type(answer1, 'B')
    await user.tab()
    expect(api.getPutCalls()).toBe(1)

    await act(async () => {
      firstPut.resolve(okResponse({ saved: true }))
    })
    await waitFor(() => expect(api.getPutCalls()).toBe(2))
    expect(api.putBodies[1]?.answers.t1).toBe('AB')
    expect(await screen.findByText('Đã lưu')).toBeTruthy()
  })

  it('pagehide gửi keepalive bản mới nhất khi còn thay đổi chưa lưu', async () => {
    const user = userEvent.setup()
    const api = setupApi({ initial: makeAttempt() })
    renderProve()
    const answer1 = (await screen.findByLabelText('Câu trả lời cho Task 1')) as HTMLTextAreaElement
    await user.type(answer1, 'gõ dở chưa blur')
    expect(api.getPutCalls()).toBe(0)

    act(() => {
      window.dispatchEvent(new Event('pagehide'))
    })
    expect(api.getPutCalls()).toBe(1)
    expect(api.putInits[0]?.keepalive).toBe(true)
    expect(api.putBodies[0]?.answers.t1).toBe('gõ dở chưa blur')
  })

  it('làm lại sau graded gọi start mới và hiện đề mới', async () => {
    const user = userEvent.setup()
    let startCount = 0
    const api = setupApi({
      initial: makeGraded(),
      startHandler: () => {
        startCount += 1
        return okResponse({
          attempt: makeAttempt({
            id: 2,
            attempt_no: 2,
            tasks: [
              {
                id: 't9',
                kind: 'write_snippet',
                prompt: 'Viết hàm kiểm tra null.',
                criteria: [{ id: 'c9', level: 1, statement: 'Hàm trả về bool.' }],
              },
            ],
            answers: {},
          }),
        })
      },
    })
    renderProve()
    await user.click(await screen.findByRole('button', { name: 'Làm lại Prove' }))
    expect(await screen.findByText('Viết hàm kiểm tra null.')).toBeTruthy()
    expect(screen.getByText('Viết đoạn code')).toBeTruthy()
    expect(startCount).toBe(1)
    expect(api.getStored()?.status).toBe('graded')
  })
})
