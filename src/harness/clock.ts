/** Game loop analog of the public timing rule: 20 fps, decision every 4 frames. */
export const FPS = 20
export const FRAME_MS = 1000 / FPS
export const FRAMES_PER_DECISION = 4
export const DECISION_MS = FRAME_MS * FRAMES_PER_DECISION
export const MAX_SEQUENCE_STEPS = 200

export function isDecisionFrame(frame: number): boolean {
  return frame % FRAMES_PER_DECISION === 0
}

/** First decision frame strictly after `frame`. A reply that lands on a decision frame waits for the next one. */
export function nextDecisionAfter(frame: number): number {
  const remainder = frame % FRAMES_PER_DECISION
  if (remainder === 0) return frame + FRAMES_PER_DECISION
  return frame + (FRAMES_PER_DECISION - remainder)
}

export function applyFrameFor(observationFrame: number, delayFrames: number): number {
  return nextDecisionAfter(observationFrame + delayFrames)
}

export function framesUntilApply(observationFrame: number, delayFrames: number): number {
  return applyFrameFor(observationFrame, delayFrames) - observationFrame
}

export function openLoopLength(observationFrame: number, delayFrames: number): number {
  const apply = applyFrameFor(observationFrame, delayFrames)
  return applyFrameFor(apply, delayFrames) - apply
}
