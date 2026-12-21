import { readFileSync, readdirSync } from 'node:fs'
import { relative, join } from 'node:path'
import { fileURLToPath, URL } from 'node:url'
import process from 'node:process'

const root = fileURLToPath(new URL('../dist/', import.meta.url))
const forbidden = [
  /__REGISTRY_ARCHIVE__|09_EXPERIMENT|reports[/\\](local_training|model_training)|repository snapshot|experiment comparison|model (registry|analytics)|\/analytics\b|\/owner\b|\/models\b/i,
  /experiment_?id|model_architecture|dataset_version|map5095|mAP50|trainingSeconds|adapterId|peakMemory|deployment candidate|recharts|best_checkpoint_path/i,
  /YOLO(?:11|26)|RF[-_ ]?DETR|D[-_ ]?FINE Large|EXP[-_]\d+|roadsense_pothole|revision["']?\s*:\s*["'][\da-f]{40}|\.onnx\b|\.pt\b/i,
  /owner-build|owner-grid|internal-test|test-detector|Test extension seven|Legacy test street|Analytics-[\w-]+\.js|sourceMappingURL|__fixtures__|test-only|createSimulation|Live Drive|Bengaluru|MG Road/i,
]
const entries = readdirSync(root, { recursive: true, withFileTypes: true })
let count = 0
for (const entry of entries) {
  const file = join(entry.parentPath, entry.name)
  const path = relative(root, file).replaceAll('\\', '/')
  if (entry.isDirectory() && path === 'assets') continue
  if (
    !entry.isFile() ||
    !/^(index\.html|assets\/mark-[\w-]+\.svg|assets\/[\w.-]+\.(js|css|woff2?))$/.test(path)
  ) {
    throw Error('Unexpected public artifact')
  }
  const content = readFileSync(file, 'latin1')
  if (forbidden.some((pattern) => pattern.test(path) || pattern.test(content))) {
    throw Error('Non-public content detected in build')
  }
  count++
}
if (
  !entries.some((item) => item.name === 'index.html') ||
  !entries.some((item) => item.name.endsWith('.js'))
)
  throw Error('Incomplete build')
process.stdout.write('Public artifact audit passed for ' + count + ' files\n')
