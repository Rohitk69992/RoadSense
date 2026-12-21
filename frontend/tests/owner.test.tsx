import { it, expect, afterEach, vi } from 'vitest'
import { render, screen, fireEvent, cleanup } from '@testing-library/react'
import Analytics from '../owner/model-analytics/Analytics'
import { project } from '../owner/model-analytics/registry'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})
function snapshot() {
  return project(
    'experiment_id,model_architecture,status,dataset_version,updated_at\nX7,Test extension seven,TRAINABLE_OPTIMIZED,test-only,' +
      new Date().toISOString(),
    'a'.repeat(40),
  )
}
it('preserves snapshot provenance and leaves missing measurements blank', () => {
  const data = snapshot()
  const { container } = render(<Analytics source={{ kind: 'snapshot', payload: data }} />)
  expect(screen.getByText('Repository snapshot')).toBeTruthy()
  expect(container.textContent).toContain(data.source)
  expect(container.textContent).toContain(data.revision.slice(0, 12))
  fireEvent.change(screen.getByLabelText('Metric'), { target: { value: 'latency' } })
  expect(screen.getByText(/No measured Latency/)).toBeTruthy()
  expect(container.querySelector('.recharts-bar')).toBeNull()
  expect(container.querySelector('.owner-chart')).toBeNull()
})
it('accepts a new service architecture and refuses stale or malformed data without fallback', () => {
  const payload = { version: 1, asOf: new Date().toISOString(), catalog: snapshot().catalog }
  const { rerender, container } = render(<Analytics source={{ kind: 'service', payload }} />)
  expect(container.querySelector('table')?.textContent).toContain('Test extension seven')
  expect(screen.getAllByText('Not reported').length).toBeGreaterThan(0)
  expect(screen.queryByRole('button')).toBeNull()
  rerender(
    <Analytics
      source={{ kind: 'service', payload: { ...payload, asOf: new Date(0).toISOString() } }}
    />,
  )
  expect(screen.getByText('Registry out of date.')).toBeTruthy()
  rerender(<Analytics source={{ kind: 'service', payload: snapshot() }} />)
  expect(screen.getByText('Registry unavailable.')).toBeTruthy()
  expect(container.querySelector('table')).toBeNull()
})

it('assembles the private layout and draws measured bars only for the selected metric', async () => {
  vi.stubGlobal('matchMedia', () => ({
    matches: false,
    addEventListener() {},
    removeEventListener() {},
  }))
  // jsdom has no layout. The chart reads client dimensions directly on mount.
  vi.spyOn(Element.prototype, 'clientWidth', 'get').mockReturnValue(510)
  vi.spyOn(Element.prototype, 'clientHeight', 'get').mockReturnValue(180)
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe() {}
      disconnect() {}
      unobserve() {}
    },
  )
  const data = project(
    'experiment_id,model_architecture,status,dataset_version,updated_at,image_resolution,val_map50\nX7,Test extension seven,COMPLETE,test-only,' +
      new Date().toISOString() +
      ',640,0.27',
    'a'.repeat(40),
  )
  const { container } = render(<Analytics source={{ kind: 'snapshot', payload: data }} />)
  expect(container.querySelectorAll('.owner-build>.panel')).toHaveLength(2)
  expect(container.querySelector('.owner-chart')).toBeTruthy()
  await vi.waitFor(
    () => expect(container.querySelector('.recharts-bar-rectangle path')).toBeTruthy(),
    { timeout: 3500 },
  )
  fireEvent.change(screen.getByLabelText('Metric'), { target: { value: 'latency' } })
  expect(container.querySelector('.recharts-bar')).toBeNull()
  expect(container.querySelector('.owner-chart')).toBeNull()
})
