import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { renderApp } from '../test/renderApp'

const healthOkResponse = {
  ok: true,
  json: async () => ({ status: 'ok' }),
}

const sessionUnitResponse = {
  ok: true,
  json: async () => ({
    id: 'py-functions',
    module: 'mod-python',
    order_hint: 1,
    title: 'Hàm trong Python',
    summary: 'Định nghĩa và gọi hàm.',
    domain: 'python',
    target_level: 2,
    prereq_ids: [],
    status: 'active',
    current_level: 0,
    last_observed_at: null,
    learning_status: 'not_started',
    prereqs: [],
    probe: 'Hàm là gì?',
    learn: { why: 'Vì sao', key_points: ['Ý 1'], self_questions: [] },
  }),
}

const sessionDraftResponse = {
  ok: true,
  json: async () => ({
    stage: 'probe',
    probe_answer: '',
    learn_note: '',
    probe_done: false,
    learn_done: false,
    updated_at: null,
  }),
}

beforeEach(() => {
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL) => {
      const url = String(input)
      if (url.startsWith('/api/units/')) return Promise.resolve(sessionUnitResponse)
      if (url.startsWith('/api/sessions/')) return Promise.resolve(sessionDraftResponse)
      return Promise.resolve(healthOkResponse)
    }),
  )
})

afterEach(() => {
  vi.unstubAllGlobals()
})

type ActiveTab = 'Today' | 'Roadmap' | 'Projects' | 'Settings' | null

const routeCases: Array<{
  path: string
  heading: string
  activeTab: ActiveTab
  badge: string | null
  hasHeader: boolean
  marks: number
  doodles: number
}> = [
  { path: '/', heading: 'Today', activeTab: 'Today', badge: 'Sẽ có ở M7', hasHeader: true, marks: 1, doodles: 1 },
  { path: '/onboarding', heading: 'Onboarding', activeTab: null, badge: 'Sẽ có ở M19', hasHeader: false, marks: 0, doodles: 1 },
  { path: '/roadmap', heading: 'Roadmap', activeTab: 'Roadmap', badge: 'Sẽ có ở M8', hasHeader: true, marks: 0, doodles: 1 },
  { path: '/roadmap/units/u-101', heading: 'Unit u-101', activeTab: 'Roadmap', badge: 'Sẽ có ở M8', hasHeader: true, marks: 0, doodles: 1 },
  { path: '/projects', heading: 'Projects', activeTab: 'Projects', badge: 'Sẽ có ở M27', hasHeader: true, marks: 0, doodles: 1 },
  { path: '/projects/p-7', heading: 'Project p-7', activeTab: 'Projects', badge: 'Sẽ có ở M27', hasHeader: true, marks: 0, doodles: 1 },
  { path: '/settings', heading: 'Settings', activeTab: 'Settings', badge: 'Sẽ có ở M33', hasHeader: true, marks: 0, doodles: 0 },
  { path: '/settings/khong-co', heading: 'Không tìm thấy trang', activeTab: null, badge: null, hasHeader: true, marks: 0, doodles: 1 },
  { path: '/khong-co', heading: 'Không tìm thấy trang', activeTab: null, badge: null, hasHeader: true, marks: 0, doodles: 1 },
]

function activeTabLabel(container: HTMLElement): string | null {
  const active = container.querySelector('.nav-link[aria-current="page"]')
  return active?.textContent?.trim() ?? null
}

describe('AppRoutes', () => {
  it.each(routeCases)(
    'route $path hiển thị đúng trang, tab active và dấu ấn',
    ({ path, heading, activeTab, badge, hasHeader, marks, doodles }) => {
      const { container } = renderApp(path)

      expect(screen.getByRole('heading', { level: 1 }).textContent).toBe(heading)
      expect(activeTabLabel(container)).toBe(activeTab)
      expect(container.querySelectorAll('.nav-link[aria-current="page"]').length).toBe(
        activeTab ? 1 : 0,
      )
      expect(container.querySelector('.app-header') !== null).toBe(hasHeader)

      const badges = Array.from(container.querySelectorAll('.badge')).map((el) => el.textContent)
      expect(badges).toEqual(badge ? [badge] : [])

      const markEls = container.querySelectorAll('.mark')
      expect(markEls.length).toBe(marks)
      expect(markEls.length).toBeLessThanOrEqual(1)

      const doodleEls = Array.from(container.querySelectorAll('.doodle'))
      expect(doodleEls.length).toBe(doodles)
      expect(doodleEls.length).toBeLessThanOrEqual(1)
      for (const doodle of doodleEls) {
        expect(doodle.getAttribute('aria-hidden')).toBe('true')
      }
    },
  )

  it('route /session/:unitId tải phiên học thật, không highlight/doodle', async () => {
    const { container } = renderApp('/session/py-functions')

    expect(await screen.findByRole('heading', { level: 1, name: 'Hàm trong Python' })).toBeTruthy()
    expect(screen.getByRole('navigation', { name: 'Các bước phiên học' })).toBeTruthy()
    expect(activeTabLabel(container)).toBeNull()
    expect(container.querySelectorAll('.mark').length).toBe(0)
    expect(container.querySelectorAll('.doodle').length).toBe(0)
    expect(container.querySelectorAll('.badge').length).toBe(0)
  })

  it('click qua lại 3 tab và Settings đổi route đúng, pill active đổi theo', async () => {
    const user = userEvent.setup()
    const { container } = renderApp('/')

    expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Today')

    await user.click(screen.getByRole('link', { name: 'Roadmap' }))
    expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Roadmap')
    expect(activeTabLabel(container)).toBe('Roadmap')

    await user.click(screen.getByRole('link', { name: 'Projects' }))
    expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Projects')
    expect(activeTabLabel(container)).toBe('Projects')

    await user.click(screen.getByRole('link', { name: 'Settings' }))
    expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Settings')
    expect(activeTabLabel(container)).toBe('Settings')

    await user.click(screen.getByRole('link', { name: 'Today' }))
    expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Today')
    expect(activeTabLabel(container)).toBe('Today')
  })

  it('404: nút "Về Today" dẫn về trang Today', async () => {
    const user = userEvent.setup()
    const { container } = renderApp('/khong-co')

    expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Không tìm thấy trang')
    expect(activeTabLabel(container)).toBeNull()
    const cta = screen.getByRole('link', { name: 'Về Today' })
    expect(cta.getAttribute('href')).toBe('/')

    await user.click(cta)
    expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Today')
    expect(activeTabLabel(container)).toBe('Today')
  })

  it('Settings gộp một card với 2 phần, chấm Backend OK và không highlight', async () => {
    const { container } = renderApp('/settings')

    expect(await screen.findByText('Backend OK')).toBeTruthy()
    expect(container.querySelectorAll('.card').length).toBe(1)
    expect(container.querySelectorAll('.settings-section').length).toBe(2)
    expect(container.querySelectorAll('.mark').length).toBe(0)
    expect(container.querySelector('.health-dot')).toBeTruthy()
  })
})
