import { useState, useEffect } from 'react'
export function release(stream: MediaStream | null) {
  stream?.getTracks().forEach((track) => track.stop())
}
export function useDevices() {
  const [devices, set] = useState<MediaDeviceInfo[]>()
  useEffect(() => {
    let disposed = false
    const abort = new AbortController()
    const media = navigator.mediaDevices
    if (!media?.enumerateDevices) return
    const read = () =>
      void media
        .enumerateDevices()
        .then((list) => {
          if (!disposed) set(list.filter((d) => d.kind === 'videoinput'))
        })
        .catch(() => {
          if (!disposed) set(undefined)
        })
    read()
    media.addEventListener('devicechange', read)
    navigator.permissions
      ?.query({ name: 'camera' as PermissionName })
      .then((p) => {
        if (!disposed) p.addEventListener('change', read, { signal: abort.signal })
      })
      .catch(() => {})
    return () => {
      disposed = true
      abort.abort()
      media.removeEventListener('devicechange', read)
    }
  }, [])
  return devices
}
export async function openCamera(device: string) {
  if (!navigator.mediaDevices?.getUserMedia)
    throw Error('Camera unavailable. Use HTTPS or localhost.')
  try {
    return await navigator.mediaDevices.getUserMedia({
      video: device ? { deviceId: { exact: device } } : { facingMode: { ideal: 'environment' } },
      audio: false,
    })
  } catch (e) {
    throw Error(
      e instanceof DOMException && e.name === 'NotAllowedError'
        ? 'Camera permission denied. Allow access in browser settings.'
        : 'Camera unavailable or busy. Check the device and try again.',
      { cause: e },
    )
  }
}
