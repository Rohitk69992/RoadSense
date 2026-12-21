// Offline owner-only projection of the tracked registry. Never read a live training directory.
import { execFileSync } from 'node:child_process'
import { z } from 'zod'
import { archive, lifecycle } from './models.ts'

const source = 'reports/local_training/09_EXPERIMENT_REGISTRY.csv'
const name = z.string().regex(/^[A-Za-z0-9][A-Za-z0-9_ .+-]{0,79}$/)
const states: Record<string, z.infer<typeof lifecycle>> = {
  TRAINABLE_OPTIMIZED: 'Planned',
  BLOCKED_PENDING_COMPATIBILITY: 'Compatibility pending',
  COMPLETE: 'Training completed',
  TRAINING: 'Training',
  INTERRUPTED: 'Interrupted',
  INTERRUPTED_RECOVERED: 'Interrupted',
  FAILED: 'Failed',
  PENDING: 'Planned',
  EVALUATION_PENDING: 'Evaluation pending',
}
function numeric(raw: string) {
  if (!raw || ['UNKNOWN', 'PENDING'].includes(raw)) return undefined
  if (!/^\d+(\.\d+)?$/.test(raw)) throw Error('Invalid registry number')
  return Number(raw)
}
export function project(csv: string, revision: string) {
  // The registry currently uses single-line CSV. Reject unsupported rows instead of shifting fields.
  const [header, ...rows] = csv.trim().split(/\r?\n/)
  const columns = header.split(',')
  if (new Set(columns).size !== columns.length) throw Error('Duplicate column')
  const parsed = rows
    .map((line) => {
      const cells = line
        .match(/(?:^|,)(?:"(?:[^"]|"")*"|[^",]*)/g)
        ?.map((c) => c.replace(/^,/, '').replace(/^"|"$/g, '').replaceAll('""', '"'))
      if (
        !cells ||
        cells.length !== columns.length ||
        !/^(?:"(?:[^"]|"")*"|[^",]*)(?:,(?:"(?:[^"]|"")*"|[^",]*))*$/.test(line)
      )
        throw Error('Invalid CSV')
      return Object.fromEntries(columns.map((k, i) => [k, cells[i]]))
    })
    .filter((r) => !/(?:^|[-_])SMOKE(?:$|[-_])/i.test(r.experiment_id))
  // A completed continuation supersedes its parent, never an unrelated experiment.
  const parents = new Set(
    parsed
      .filter((r) => r.status === 'COMPLETE' && r.parent_experiment_id)
      .map((r) => r.parent_experiment_id),
  )
  const models = parsed
    .filter((r) => !parents.has(r.experiment_id))
    .map((r) => {
      const completed = r.status === 'COMPLETE'
      const resolution = numeric(r.image_resolution)
      const metrics = Object.fromEntries(
        Object.entries({
          precision: r.val_precision,
          recall: r.val_recall,
          f1: r.val_f1,
          map50: r.val_map50,
          map5095: r.val_map50_95,
          peakMemory: r.peak_gpu_memory_gib,
          trainingSeconds: r.training_duration_sec,
        }).flatMap(([key, raw]) => {
          const n = numeric(raw)
          return n === undefined ? [] : [[key, n]]
        }),
      )
      const dataset = name.parse(r.dataset_version)
      return {
        id: r.experiment_id,
        name: name.parse(r.model_architecture),
        experimentId: r.experiment_id,
        version: null,
        status: states[r.status],
        updatedAt: r.updated_at,
        dataset,
        trainingCompleted: completed ? true : null,
        deployment: null,
        evaluation:
          completed && resolution && Object.keys(metrics).length
            ? {
                sourceId: r.experiment_id,
                dataset,
                split: 'val',
                configuration: 'Training registry validation · protocol unspecified',
                resolution,
                metrics,
              }
            : null,
      }
    })
  if (!models.length) throw Error('Missing registry')
  return archive.parse({
    source,
    revision,
    generatedAt: new Date().toISOString(),
    catalog: { models, active: null },
  })
}
export function buildArchive() {
  const git = (args: string[]) =>
    execFileSync('git', args, {
      encoding: 'utf8',
      stdio: ['ignore', 'pipe', 'ignore'],
      maxBuffer: 2_000_000,
    })
  try {
    const revision = git(['rev-parse', 'HEAD']).trim()
    return project(git(['show', revision + ':' + source]), revision)
  } catch {
    return null
  }
}
