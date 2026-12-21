export type CameraDevice = {
  deviceId: string
  label: string
  facingHint: 'environment' | 'user' | 'unknown'
}

export type CameraErrorKind =
  | 'unsupported'
  | 'insecure_context'
  | 'permission_denied'
  | 'not_found'
  | 'in_use'
  | 'disconnected'
  | 'unknown'

export function isCameraSupported(): boolean {
  return typeof navigator !== 'undefined' && !!navigator.mediaDevices?.getUserMedia
}

export function classifyCameraError(err: unknown): { kind: CameraErrorKind; message: string } {
  const name = err instanceof DOMException || err instanceof Error ? err.name : ''
  if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
    return {
      kind: 'permission_denied',
      message: 'Camera permission denied. Allow camera access in your browser site settings and retry.',
    }
  }
  if (name === 'NotFoundError' || name === 'DevicesNotFoundError') {
    return {
      kind: 'not_found',
      message: 'No compatible camera device was detected.',
    }
  }
  if (name === 'NotReadableError' || name === 'TrackStartError') {
    return {
      kind: 'in_use',
      message: 'Camera is already in use by another application or could not be opened.',
    }
  }
  if (name === 'OverconstrainedError') {
    return {
      kind: 'not_found',
      message: 'Selected camera does not support the requested constraints. Try another source.',
    }
  }
  return {
    kind: 'unknown',
    message: 'Unable to start camera stream.',
  }
}

export async function listVideoInputs(): Promise<CameraDevice[]> {
  if (!navigator.mediaDevices?.enumerateDevices) return []
  const devices = await navigator.mediaDevices.enumerateDevices()
  return devices
    .filter((d) => d.kind === 'videoinput')
    .map((d, i) => {
      const lower = d.label.toLowerCase()
      const facingHint =
        lower.includes('back') || lower.includes('rear') || lower.includes('environment')
          ? 'environment'
          : lower.includes('front') || lower.includes('user') || lower.includes('facetime')
            ? 'user'
            : 'unknown'
      return {
        deviceId: d.deviceId,
        label: d.label || `Camera ${i + 1}`,
        facingHint,
      }
    })
}

export async function openCameraStream(deviceId?: string): Promise<MediaStream> {
  if (!window.isSecureContext) {
    throw new DOMException('Camera requires HTTPS or localhost.', 'SecurityError')
  }
  if (!isCameraSupported()) {
    throw new DOMException('MediaDevices API unavailable.', 'NotSupportedError')
  }
  const constraints: MediaStreamConstraints = {
    audio: false,
    video: deviceId
      ? {
          deviceId: { exact: deviceId },
          width: { ideal: 1280 },
          height: { ideal: 720 },
        }
      : {
          facingMode: { ideal: 'environment' },
          width: { ideal: 1280 },
          height: { ideal: 720 },
        },
  }
  return navigator.mediaDevices.getUserMedia(constraints)
}

export function stopCameraStream(stream: MediaStream | null): void {
  if (!stream) return
  for (const track of stream.getTracks()) {
    try {
      track.stop()
    } catch {
      // Ignore already-ended tracks
    }
  }
}
