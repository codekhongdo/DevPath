import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { UnitDetail } from '../features/session/api'
import { renderApp } from '../test/renderApp'

type DraftBody = {
  stage: string
  probe_answer: string
  learn_note: string
  probe_done: boolean
  learn_done: boolean
}

const UNIT: UnitDetail = {
  id: 'py-setup',
  title: 'Thiết lập môi trường Python',
  summary: 'venv, pip và requirements.txt.',
  target_level: 3,
  probe: 'Nếu hai project cần hai phiên bản thư viện khác nhau, bạn tách môi trường bằng cách nào?',
  learn: {
    why: 'Mỗi project cần môi trường chạy riêng để không xung đột thư viện.',
    key_points: [
      'Tạo môi trường ảo bằng python -m venv .venv.',
      'Khóa phiên bản bằng requirements.txt.',
    ],
    self_questions: ['Làm sao biết terminal đang dùng Python của venv?'],
  },
}

const DEFAULT_DRAFT: DraftBody = {
  stage: 'probe',
  probe_answer: '',
  learn_note: '',
  probe_done: false,
  learn_done: false,
}

function okResponse(data: unknown): Response {
  return { ok: true, status: 200, json: async () => data } as unknown as Response
}

function errorResponse(status: number, code: string, message: string): Response {
  return {
    ok: false,
    status,
    json: async () => ({ error: { code, message } }),
  } as unknown as Response
}

type ApiOptions = {
  unit?: UnitDetail
  missingUnit?: boolean
  draft?: Partial<DraftBody> & { updated_at?: string | null }
  unitHandler?: (call: number) => Response | Promise<Response>
  putHandler?: (body: DraftBody, call: number, init?: RequestInit) => Response | Promise<Response>
}

function setupApi(unitId: string, options: ApiOptions = {}) {
  const puts: DraftBody[] = []
  const putInits: RequestInit[] = []
  const unit = options.unit ?? UNIT
  let stored: DraftBody & { updated_at: string | null } = {
    ...DEFAULT_DRAFT,
    ...options.draft,
    updated_at: options.draft?.updated_at ?? null,
  }
  let unitCalls = 0
  let draftCalls = 0
  let putCalls = 0

  const fetchMock = vi.fn(
    async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
      const url = String(input)
      const method = init?.method ?? 'GET'

      if (url === `/api/units/${unitId}`) {
        unitCalls += 1
        if (options.unitHandler) return options.unitHandler(unitCalls)
        if (options.missingUnit) {
          return errorResponse(404, 'unit_not_found', `Không tìm thấy unit '${unitId}'.`)
        }
        return okResponse(unit)
      }

      if (url === `/api/sessions/${unitId}/draft`) {
        if (method === 'PUT') {
          putCalls += 1
          const body = JSON.parse(String(init?.body)) as DraftBody
          puts.push(body)
          putInits.push(init ?? {})
          if (options.putHandler) return options.putHandler(body, putCalls, init)
          stored = { ...body, updated_at: `2026-12-29T10:00:0${putCalls}` }
          return okResponse(stored)
        }
        draftCalls += 1
        if (options.missingUnit) {
          return errorResponse(404, 'unit_not_found', `Không tìm thấy unit '${unitId}'.`)
        }
        return okResponse(stored)
      }

      if (url === `/api/sessions/${unitId}/prove` && method === 'GET') {
        return okResponse({ attempt: null })
      }

      return okResponse({ status: 'ok' })
    },
  )

  vi.stubGlobal('fetch', fetchMock)
  return {
    fetchMock,
    puts,
    putInits,
    getStored: () => stored,
    getUnitCalls: () => unitCalls,
    getDraftCalls: () => draftCalls,
  }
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

function stepperButton(name: RegExp) {
  const nav = screen.getByRole('navigation', { name: 'Các bước phiên học' })
  return within(nav).getByRole('button', { name })
}

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('SessionPage', () => {
  it('hiển thị LoadingState rồi tải đúng unit, stepper và câu hỏi Probe', async () => {
    const draft = deferred<Response>()
    const api = setupApi('py-setup', {
      putHandler: () => okResponse({ ...DEFAULT_DRAFT, updated_at: null }),
    })
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      if (url === '/api/units/py-setup') return Promise.resolve(okResponse(UNIT))
      if (url === '/api/sessions/py-setup/draft') return draft.promise
      return api.fetchMock(input, init)
    })
    vi.stubGlobal('fetch', fetchMock)

    const { container } = renderApp('/session/py-setup')

    expect(screen.getByRole('status').textContent).toContain('Đang tải phiên học…')

    await act(async () => {
      draft.resolve(okResponse({ ...DEFAULT_DRAFT, updated_at: null }))
    })

    expect(
      await screen.findByRole('heading', { level: 1, name: UNIT.title }),
    ).toBeTruthy()
    expect(screen.getByText(UNIT.probe as string)).toBeTruthy()
    expect(screen.getByLabelText('Câu trả lời của bạn')).toBeTruthy()

    const probeStep = stepperButton(/^Probe/)
    const learnStep = stepperButton(/^Learn/)
    const proveStep = stepperButton(/^Prove/)
    const commitStep = stepperButton(/^Commit/)
    expect(probeStep.getAttribute('aria-current')).toBe('step')
    expect((learnStep as HTMLButtonElement).disabled).toBe(true)
    expect(learnStep.textContent).toContain('Chưa mở')
    expect((proveStep as HTMLButtonElement).disabled).toBe(true)
    expect((commitStep as HTMLButtonElement).disabled).toBe(true)

    expect(container.querySelectorAll('.doodle').length).toBe(0)
    expect(container.querySelectorAll('.mark').length).toBe(0)
  })

  it('window focus không refetch và không làm mất chữ đang gõ', async () => {
    const user = userEvent.setup()
    const api = setupApi('py-setup')
    renderApp('/session/py-setup')

    await screen.findByRole('heading', { level: 1, name: UNIT.title })
    const textarea = screen.getByLabelText('Câu trả lời của bạn')
    await user.type(textarea, 'đang gõ dở')
    const beforeUnitCalls = api.getUnitCalls()
    const beforeDraftCalls = api.getDraftCalls()

    await act(async () => {
      window.dispatchEvent(new Event('focus'))
      document.dispatchEvent(new Event('visibilitychange'))
      await new Promise((resolve) => window.setTimeout(resolve, 50))
    })

    expect(api.getUnitCalls()).toBe(beforeUnitCalls)
    expect(api.getDraftCalls()).toBe(beforeDraftCalls)
    expect((textarea as HTMLTextAreaElement).value).toBe('đang gõ dở')
  })

  it('unit không tồn tại hiện thông báo rõ + nút Về Today, không doodle', async () => {
    setupApi('khong-co', { missingUnit: true })
    const { container } = renderApp('/session/khong-co')

    expect(
      await screen.findByRole('heading', { level: 1, name: 'Không tìm thấy unit' }),
    ).toBeTruthy()
    const link = screen.getByRole('link', { name: 'Về Today' })
    expect(link.getAttribute('href')).toBe('/')
    expect(container.querySelector('.doodle')).toBeNull()
    expect(container.querySelector('.mark')).toBeNull()
  })

  it('lỗi tải hiện ErrorState + Thử lại tải lại thành công', async () => {
    const user = userEvent.setup()
    setupApi('py-setup', {
      unitHandler: (call) =>
        call === 1
          ? errorResponse(503, 'unavailable', 'Backend bận.')
          : okResponse(UNIT),
    })

    renderApp('/session/py-setup')

    expect(await screen.findByText('Không tải được phiên học')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Thử lại' }))

    expect(
      await screen.findByRole('heading', { level: 1, name: UNIT.title }),
    ).toBeTruthy()
  })

  it('Probe: nút Sang Learn bị khoá khi rỗng, blur lưu nháp, sang Learn lưu bước mới', async () => {
    const user = userEvent.setup()
    const api = setupApi('py-setup')
    const { container } = renderApp('/session/py-setup')

    await screen.findByRole('heading', { level: 1, name: UNIT.title })
    const textarea = screen.getByLabelText('Câu trả lời của bạn') as HTMLTextAreaElement
    const nextButton = screen.getByRole('button', { name: 'Sang Learn' }) as HTMLButtonElement
    expect(nextButton.disabled).toBe(true)

    await user.type(textarea, '   ')
    expect(nextButton.disabled).toBe(true)

    await user.clear(textarea)
    await user.type(textarea, 'Dùng venv riêng cho từng project.')
    expect(nextButton.disabled).toBe(false)
    expect(api.puts.length).toBe(0)

    await user.tab()
    await waitFor(() => expect(api.puts.length).toBe(1))
    expect(api.puts[0]).toEqual({
      stage: 'probe',
      probe_answer: 'Dùng venv riêng cho từng project.',
      learn_note: '',
      probe_done: false,
      learn_done: false,
    })
    expect(await screen.findByText('Đã lưu')).toBeTruthy()

    await user.click(nextButton)

    expect(await screen.findByRole('heading', { level: 2, name: 'Learn' })).toBeTruthy()
    await waitFor(() => expect(api.puts.length).toBe(2))
    expect(api.puts[1]).toEqual({
      stage: 'learn',
      probe_answer: 'Dùng venv riêng cho từng project.',
      learn_note: '',
      probe_done: true,
      learn_done: false,
    })
    expect(stepperButton(/^Learn/).getAttribute('aria-current')).toBe('step')
    expect(stepperButton(/^Probe/).textContent).toContain('Đã xong')

    expect(screen.getByText(UNIT.learn!.why)).toBeTruthy()
    for (const point of UNIT.learn!.key_points) {
      expect(screen.getByText(point)).toBeTruthy()
    }
    expect(screen.getByText(UNIT.learn!.self_questions[0])).toBeTruthy()
    expect(screen.getByLabelText('Ghi chú của bạn')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Đã học xong' })).toBeTruthy()
    expect(container.querySelectorAll('.doodle').length).toBe(0)
    expect(container.querySelectorAll('.mark').length).toBe(0)
  })

  it('Learn: ghi chú lưu nháp, Đã học xong sang Prove, quay lại vẫn giữ dữ liệu', async () => {
    const user = userEvent.setup()
    const api = setupApi('py-setup', {
      draft: {
        stage: 'learn',
        probe_answer: 'Tách bằng venv.',
        probe_done: true,
        updated_at: '2026-12-29T09:00:00',
      },
    })
    renderApp('/session/py-setup')

    expect(await screen.findByRole('heading', { level: 2, name: 'Learn' })).toBeTruthy()
    expect(screen.getByText('Đã lưu')).toBeTruthy()
    const note = screen.getByLabelText('Ghi chú của bạn') as HTMLTextAreaElement

    await user.type(note, 'Nhớ bật venv trước khi pip install.')
    await user.tab()
    await waitFor(() => expect(api.puts.length).toBe(1))
    expect(api.puts[0]).toEqual({
      stage: 'learn',
      probe_answer: 'Tách bằng venv.',
      learn_note: 'Nhớ bật venv trước khi pip install.',
      probe_done: true,
      learn_done: false,
    })

    await user.click(screen.getByRole('button', { name: 'Đã học xong' }))
    expect(await screen.findByRole('heading', { level: 2, name: 'Prove' })).toBeTruthy()
    expect(await screen.findByRole('button', { name: 'Bắt đầu Prove' })).toBeTruthy()
    await waitFor(() => expect(api.puts.length).toBe(2))
    expect(api.puts[1]).toEqual({
      stage: 'prove',
      probe_answer: 'Tách bằng venv.',
      learn_note: 'Nhớ bật venv trước khi pip install.',
      probe_done: true,
      learn_done: true,
    })
    expect(stepperButton(/^Prove/).getAttribute('aria-current')).toBe('step')
    expect(stepperButton(/^Learn/).textContent).toContain('Đã xong')

    await user.click(stepperButton(/^Learn/))
    expect(await screen.findByRole('heading', { level: 2, name: 'Learn' })).toBeTruthy()
    expect((screen.getByLabelText('Ghi chú của bạn') as HTMLTextAreaElement).value).toBe(
      'Nhớ bật venv trước khi pip install.',
    )
    expect(stepperButton(/^Learn/).getAttribute('aria-current')).toBe('step')

    await user.click(stepperButton(/^Probe/))
    expect(await screen.findByRole('heading', { level: 2, name: 'Probe' })).toBeTruthy()
    expect((screen.getByLabelText('Câu trả lời của bạn') as HTMLTextAreaElement).value).toBe(
      'Tách bằng venv.',
    )
  })

  it('stepper không cho nhảy cóng qua bước chưa xong', async () => {
    setupApi('py-setup', {
      draft: {
        stage: 'probe',
        probe_answer: 'Đã có câu trả lời',
        probe_done: true,
        learn_done: false,
        updated_at: '2026-12-29T09:00:00',
      },
    })
    renderApp('/session/py-setup')

    await screen.findByRole('heading', { level: 1, name: UNIT.title })
    const probeStep = stepperButton(/^Probe/)
    const learnStep = stepperButton(/^Learn/)
    const proveStep = stepperButton(/^Prove/)
    const commitStep = stepperButton(/^Commit/)
    expect(probeStep.getAttribute('aria-current')).toBe('step')
    expect((learnStep as HTMLButtonElement).disabled).toBe(false)
    expect((proveStep as HTMLButtonElement).disabled).toBe(true)
    expect((commitStep as HTMLButtonElement).disabled).toBe(true)

    fireEvent.click(proveStep)
    fireEvent.click(commitStep)
    expect(screen.getByRole('heading', { level: 2, name: 'Probe' })).toBeTruthy()
  })

  it('resume từ nháp đã có vào đúng bước Prove và giữ dữ liệu', async () => {
    setupApi('py-setup', {
      draft: {
        stage: 'prove',
        probe_answer: 'Tách bằng venv.',
        learn_note: 'Ghi chú cũ',
        probe_done: true,
        learn_done: true,
        updated_at: '2026-12-29T09:00:00',
      },
    })
    renderApp('/session/py-setup')

    expect(await screen.findByRole('heading', { level: 2, name: 'Prove' })).toBeTruthy()
    expect(await screen.findByRole('button', { name: 'Bắt đầu Prove' })).toBeTruthy()
    expect(stepperButton(/^Prove/).getAttribute('aria-current')).toBe('step')
    expect((stepperButton(/^Commit/) as HTMLButtonElement).disabled).toBe(true)

    const user = userEvent.setup()
    await user.click(stepperButton(/^Probe/))
    expect(await screen.findByRole('heading', { level: 2, name: 'Probe' })).toBeTruthy()
    expect((screen.getByLabelText('Câu trả lời của bạn') as HTMLTextAreaElement).value).toBe(
      'Tách bằng venv.',
    )
  })

  it('PUT lỗi hiện thông báo + Thử lại, giữ nguyên chữ, không tự nhảy bước', async () => {
    const user = userEvent.setup()
    const api = setupApi('py-setup', {
      putHandler: (body, call) =>
        call === 1
          ? errorResponse(503, 'unavailable', 'Backend bận.')
          : okResponse({ ...body, updated_at: '2026-12-29T10:00:00' }),
    })
    renderApp('/session/py-setup')

    await screen.findByRole('heading', { level: 1, name: UNIT.title })
    const textarea = screen.getByLabelText('Câu trả lời của bạn') as HTMLTextAreaElement
    await user.type(textarea, 'Câu trả lời đang gõ dở')
    await user.tab()

    expect(await screen.findByText('Không lưu được nháp')).toBeTruthy()
    expect(textarea.value).toBe('Câu trả lời đang gõ dở')
    expect(screen.getByRole('heading', { level: 2, name: 'Probe' })).toBeTruthy()
    expect(api.puts.length).toBe(1)

    await user.click(screen.getByRole('button', { name: 'Thử lại' }))
    expect(await screen.findByText('Đã lưu')).toBeTruthy()
    expect(api.puts.length).toBe(2)
    expect(api.puts[1]?.probe_answer).toBe('Câu trả lời đang gõ dở')
    expect(textarea.value).toBe('Câu trả lời đang gõ dở')
  })

  it('autosave debounce: chưa gửi khi vừa gõ, hẹn giờ 500ms rồi tự lưu', async () => {
    const user = userEvent.setup()
    const api = setupApi('py-setup')
    const setTimeoutSpy = vi.spyOn(window, 'setTimeout')
    renderApp('/session/py-setup')

    await screen.findByRole('heading', { level: 1, name: UNIT.title })
    setTimeoutSpy.mockClear()
    const textarea = screen.getByLabelText('Câu trả lời của bạn')
    await user.type(textarea, 'venv')

    expect(screen.getByText('Đang lưu…')).toBeTruthy()
    expect(api.puts.length).toBe(0)
    expect(
      setTimeoutSpy.mock.calls.some(([, delay]) => delay === 500),
    ).toBe(true)

    await waitFor(() => expect(api.puts.length).toBe(1), { timeout: 1500 })
    expect(api.puts[0]?.probe_answer).toBe('venv')
    expect(await screen.findByText('Đã lưu')).toBeTruthy()
  })

  it('gửi PUT tuần tự, response cũ không đè chữ mới đang gõ', async () => {
    const user = userEvent.setup()
    const firstPut = deferred<Response>()
    const api = setupApi('py-setup', {
      putHandler: (body, call) =>
        call === 1
          ? firstPut.promise
          : okResponse({ ...body, updated_at: '2026-12-29T10:00:02' }),
    })
    renderApp('/session/py-setup')

    await screen.findByRole('heading', { level: 1, name: UNIT.title })
    const textarea = screen.getByLabelText('Câu trả lời của bạn') as HTMLTextAreaElement

    await user.type(textarea, 'A')
    await user.tab()
    await waitFor(() => expect(api.puts.length).toBe(1))
    expect(screen.getByText('Đang lưu…')).toBeTruthy()

    fireEvent.change(textarea, { target: { value: 'AB' } })
    fireEvent.blur(textarea)
    expect(api.puts.length).toBe(1)

    await act(async () => {
      firstPut.resolve(okResponse({ ...DEFAULT_DRAFT, probe_answer: 'A', updated_at: 'x' }))
    })

    await waitFor(() => expect(api.puts.length).toBe(2))
    expect(api.puts[0]?.probe_answer).toBe('A')
    expect(api.puts[1]?.probe_answer).toBe('AB')
    expect(textarea.value).toBe('AB')
    expect(await screen.findByText('Đã lưu')).toBeTruthy()
  })

  it('blur khi không có thay đổi không gửi PUT nháp', async () => {
    const user = userEvent.setup()
    const api = setupApi('py-setup')
    renderApp('/session/py-setup')

    await screen.findByRole('heading', { level: 1, name: UNIT.title })
    const textarea = screen.getByLabelText('Câu trả lời của bạn')
    await user.click(textarea)
    await user.tab()

    expect(api.puts.length).toBe(0)
    expect(screen.queryByText('Đang lưu…')).toBeNull()
    expect(screen.queryByText('Đã lưu')).toBeNull()
  })

  it('rời Session khi còn thay đổi chờ debounce sẽ gửi nốt bằng keepalive', async () => {
    const user = userEvent.setup()
    const api = setupApi('py-setup')
    const { unmount } = renderApp('/session/py-setup')

    await screen.findByRole('heading', { level: 1, name: UNIT.title })
    const textarea = screen.getByLabelText('Câu trả lời của bạn')
    await user.type(textarea, 'gõ dở chưa blur')
    expect(api.puts.length).toBe(0)

    unmount()

    expect(api.puts.length).toBe(1)
    expect(api.putInits[0]?.keepalive).toBe(true)
    expect(api.puts[0]?.probe_answer).toBe('gõ dở chưa blur')
  })

  it('rời trang khi còn thay đổi chưa lưu sẽ gửi nốt bằng keepalive', async () => {
    const user = userEvent.setup()
    const api = setupApi('py-setup')
    renderApp('/session/py-setup')

    await screen.findByRole('heading', { level: 1, name: UNIT.title })
    const textarea = screen.getByLabelText('Câu trả lời của bạn')
    await user.type(textarea, 'chưa blur')
    expect(api.puts.length).toBe(0)

    fireEvent(window, new Event('pagehide'))
    expect(api.puts.length).toBe(1)
    expect(api.putInits[0]?.keepalive).toBe(true)
    expect(api.puts[0]?.probe_answer).toBe('chưa blur')
  })
})
