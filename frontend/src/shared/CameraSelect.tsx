import { useDevices } from '../services/camera'
import { useApp } from '../app/state'
export function CameraSelect({ disabled = false }: { disabled?: boolean }) {
  const devices = useDevices()
  const { prefs, update } = useApp()
  return (
    <label className="field">
      Camera
      <select
        disabled={disabled}
        value={prefs.device}
        onChange={(e) => update({ device: e.target.value })}
      >
        <option value="">Default camera</option>
        {devices
          ?.filter((d) => d.deviceId)
          .map((d, i) => (
            <option key={d.deviceId} value={d.deviceId}>
              {d.label || 'Camera ' + (i + 1)}
            </option>
          ))}
        {prefs.device && !devices?.some((d) => d.deviceId === prefs.device) && (
          <option value={prefs.device}>Disconnected camera</option>
        )}
      </select>
    </label>
  )
}
