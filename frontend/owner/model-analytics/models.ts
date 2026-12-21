import { z } from 'zod'
import { amount, envelope, id, label, ratio, timestamp } from '../../src/domain/contracts.ts'
export const identity = z.object({ id, version: label })

export const lifecycle = z.enum([
  'Planned',
  'Compatibility pending',
  'Training',
  'Interrupted',
  'Training completed',
  'Evaluation pending',
  'Evaluated',
  'Registered',
  'Deployment candidate',
  'Active',
  'Retired',
  'Failed',
])
export const measurements = z
  .object({
    precision: ratio,
    recall: ratio,
    f1: ratio,
    map50: ratio,
    map5095: ratio,
    small: ratio,
    medium: ratio,
    large: ratio,
    fnr: ratio,
    fpr: ratio,
    latency: amount,
    fps: amount,
    size: amount,
    peakMemory: amount,
    trainingSeconds: amount,
  })
  .partial()
export type MetricKey = keyof z.infer<typeof measurements>
export const metrics: Record<MetricKey, string> = {
  precision: 'Precision',
  recall: 'Recall',
  f1: 'F1',
  map50: 'mAP50',
  map5095: 'mAP50–95',
  small: 'AP small',
  medium: 'AP medium',
  large: 'AP large',
  fnr: 'False negative rate',
  fpr: 'False positive rate',
  latency: 'Latency (ms)',
  fps: 'Throughput (FPS)',
  size: 'Size (MB)',
  peakMemory: 'Peak GPU memory (GiB)',
  trainingSeconds: 'Training duration (s)',
}
const evaluation = z.object({
  sourceId: id,
  dataset: label,
  split: label,
  configuration: label,
  resolution: z.number().int().positive(),
  evaluatedAt: timestamp.nullish(),
  protocolId: id.nullish(),
  hardware: label.nullish(),
  metrics: measurements,
})
const deployment = z.object({
  compatible: z.boolean(),
  accepted: z.boolean(),
  ready: z.boolean(),
  adapterId: id,
  capabilities: z.array(id),
  rollback: identity.nullable(),
})
export const model = z
  .object({
    id,
    name: label,
    experimentId: id,
    version: label.nullable(),
    status: lifecycle,
    dataset: label,
    updatedAt: timestamp,
    evaluation: evaluation.nullable(),
    deployment: deployment.nullable(),
    trainingCompleted: z.boolean().nullable(),
  })
  .refine((m) => {
    const d = m.deployment
    const eligible =
      m.trainingCompleted === true &&
      !!m.version &&
      !!m.evaluation &&
      !!Object.keys(m.evaluation.metrics).length &&
      !!d?.compatible &&
      d.accepted
    if (
      d?.ready &&
      (!eligible ||
        !['Evaluated', 'Registered', 'Deployment candidate', 'Active'].includes(m.status))
    )
      return false
    if (
      ['Training completed', 'Evaluation pending', 'Evaluated', 'Registered'].includes(m.status) &&
      m.trainingCompleted === false
    )
      return false
    if (m.status === 'Planned' && m.evaluation) return false
    if (
      ['Planned', 'Compatibility pending', 'Training', 'Interrupted'].includes(m.status) &&
      (m.trainingCompleted || d?.ready)
    )
      return false
    if (m.status === 'Active' || m.status === 'Deployment candidate') return !!d?.ready && eligible
    return true
  })
export const catalog = z
  .object({ models: z.array(model).max(500), active: identity.nullable() })
  .refine(({ models, active }) => {
    const live = models.filter((m) => m.status === 'Active')
    if (new Set(models.map((m) => m.id)).size !== models.length) return false
    return active
      ? live.length === 1 && live[0].id === active.id && live[0].version === active.version
      : !live.length
  })
export const registry = envelope.extend({ catalog })
export const archive = z.object({
  revision: z.string().regex(/^[a-f0-9]{40}$/),
  generatedAt: timestamp,
  source: label,
  catalog,
})
// Proposed request only. No client method mutates serving state.
export const selection = z.object({
  champion: identity.nullable(),
  challenger: identity,
  acceptanceReportId: id,
  action: z.enum(['promote', 'rollback']),
})
export type Model = z.infer<typeof model>
export type Registry = z.infer<typeof registry>
export function comparable(a: Model, b: Model) {
  const x = a.evaluation,
    y = b.evaluation
  return !!(
    x &&
    y &&
    x.protocolId &&
    x.protocolId === y.protocolId &&
    x.hardware &&
    x.hardware === y.hardware &&
    x.dataset === y.dataset &&
    x.split === y.split &&
    x.resolution === y.resolution &&
    x.configuration === y.configuration
  )
}
