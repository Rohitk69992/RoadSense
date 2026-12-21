export function beep(context: AudioContext) {
  const tone = context.createOscillator(),
    gain = context.createGain()
  tone.type = 'sine'
  tone.frequency.value = 720
  gain.gain.setValueAtTime(0.085, context.currentTime)
  gain.gain.exponentialRampToValueAtTime(0.001, context.currentTime + 0.24)
  tone.connect(gain).connect(context.destination)
  tone.start()
  tone.stop(context.currentTime + 0.25)
}
