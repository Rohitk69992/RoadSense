import { it, expect, afterEach } from 'vitest'
import { render, screen, fireEvent, cleanup } from '@testing-library/react'
import Analytics from '../owner/model-analytics/Analytics'
import { project } from '../owner/model-analytics/registry'

afterEach(cleanup)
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
