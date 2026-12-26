/** Zero-dependency Web Audio synthesizer for crisp Ludo game SFX. */

let sharedCtx: AudioContext | null = null;

function getCtx(): AudioContext | null {
  if (typeof window === 'undefined') return null;
  const AudioCtor =
    window.AudioContext ||
    (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
  if (!AudioCtor) return null;
  if (!sharedCtx) sharedCtx = new AudioCtor();
  if (sharedCtx.state === 'suspended') {
    sharedCtx.resume().catch(() => {});
  }
  return sharedCtx;
}

function tone(
  freq: number,
  duration: number,
  type: OscillatorType = 'sine',
  volume = 0.1,
  delay = 0,
  endFreq?: number,
): void {
  const ctx = getCtx();
  if (!ctx) return;
  const start = ctx.currentTime + delay;
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(freq, start);
  if (endFreq !== undefined) {
    osc.frequency.exponentialRampToValueAtTime(Math.max(40, endFreq), start + duration);
  }
  gain.gain.setValueAtTime(0.0001, start);
  gain.gain.linearRampToValueAtTime(volume, start + 0.01);
  gain.gain.exponentialRampToValueAtTime(0.0001, start + duration);
  osc.connect(gain);
  gain.connect(ctx.destination);
  osc.start(start);
  osc.stop(start + duration + 0.02);
}

export function playDiceRoll(enabled: boolean): void {
  if (!enabled) return;
  const clicks = [0, 0.05, 0.1, 0.16, 0.22, 0.29];
  clicks.forEach((d, i) => {
    tone(260 + (i % 3) * 90, 0.04, 'triangle', 0.08, d, 140);
  });
  // Final landing thud
  tone(150, 0.09, 'sine', 0.14, 0.34, 70);
}

export function playCoinHop(enabled: boolean, stepIndex = 0): void {
  if (!enabled) return;
  const base = 440 + (stepIndex % 4) * 35;
  tone(base, 0.065, 'triangle', 0.11, 0, base * 0.72);
}

export function playCoinUnlock(enabled: boolean): void {
  if (!enabled) return;
  tone(523.25, 0.12, 'sine', 0.12, 0);
  tone(783.99, 0.18, 'sine', 0.12, 0.09);
}

export function playCapture(enabled: boolean): void {
  if (!enabled) return;
  tone(560, 0.16, 'sawtooth', 0.11, 0, 120);
  tone(190, 0.22, 'square', 0.08, 0.08, 70);
}

export function playHome(enabled: boolean): void {
  if (!enabled) return;
  [523.25, 659.25, 783.99, 1046.5].forEach((f, i) => {
    tone(f, 0.16, 'triangle', 0.1, i * 0.07);
  });
}

export function playWin(enabled: boolean): void {
  if (!enabled) return;
  [523.25, 659.25, 783.99, 1046.5, 783.99, 1046.5].forEach((f, i) => {
    tone(f, 0.22, 'triangle', 0.12, i * 0.1);
  });
}
