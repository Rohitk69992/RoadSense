export function validateFile(file: File) {
  if (!file.size || file.size > 500 * 1024 ** 2) return 'Choose a non-empty video up to 500 MB.'
  if (!(
    (file.type === 'video/mp4' && /\.mp4$/i.test(file.name)) ||
    (file.type === 'video/webm' && /\.webm$/i.test(file.name))
  ))
    return 'Choose an MP4 or WebM video.'
  return ''
}
export function waitForPoll(signal: AbortSignal) {
  return new Promise<void>((resolve, reject) => {
    const cancel = () => {
      clearTimeout(timer)
      reject(new Error('Cancelled'))
    }
    const timer = window.setTimeout(() => {
      signal.removeEventListener('abort', cancel)
      resolve()
    }, 750)
    signal.addEventListener('abort', cancel, { once: true })
  })
}
