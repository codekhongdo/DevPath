import { useQuery } from '@tanstack/react-query'
import { Route, Routes } from 'react-router-dom'

type HealthResponse = { status: string }

async function fetchHealth(): Promise<HealthResponse> {
  const response = await fetch('/api/health', {
    signal: AbortSignal.timeout(5000),
  })
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`)
  }
  const data: unknown = await response.json()
  if (
    typeof data !== 'object' ||
    data === null ||
    !('status' in data) ||
    data.status !== 'ok'
  ) {
    throw new Error('Phản hồi health không hợp lệ')
  }
  return data as HealthResponse
}

function HealthPage() {
  const { data, isPending, isError, error, refetch, isFetching } = useQuery({
    queryKey: ['health'],
    queryFn: fetchHealth,
    retry: false,
  })

  return (
    <main className="mx-auto flex min-h-screen max-w-2xl flex-col items-center justify-center gap-6 px-8">
      <h1 className="text-3xl font-semibold text-slate-900">DevPath</h1>

      <section className="w-full rounded-lg border border-slate-200 bg-white p-6 text-center shadow-sm">
        {isPending ? (
          <p className="text-slate-600">Đang kiểm tra kết nối backend…</p>
        ) : isError ? (
          <div className="space-y-3">
            <p className="font-medium text-red-700">
              Lỗi kết nối backend: {error instanceof Error ? error.message : 'Không rõ lỗi'}
            </p>
            <p className="text-sm text-slate-600">
              Kiểm tra backend đã chạy chưa rồi thử lại.
            </p>
          </div>
        ) : (
          <p className="font-medium text-green-700">
            Backend OK — <code>{data.status}</code>
          </p>
        )}

        <button
          type="button"
          onClick={() => void refetch()}
          disabled={isFetching}
          className="mt-4 rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isFetching ? 'Đang thử lại…' : 'Thử lại'}
        </button>
      </section>
    </main>
  )
}

function App() {
  return (
    <Routes>
      <Route path="/" element={<HealthPage />} />
    </Routes>
  )
}

export default App
