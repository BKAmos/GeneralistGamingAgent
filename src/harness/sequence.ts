import { MAX_SEQUENCE_STEPS } from "./clock.ts"

export type SequenceStep = {
  frames: number
  keys: readonly string[]
}

export type Reply = { tool: "skip" } | { tool: "sequence"; steps: readonly SequenceStep[] }

export type CompiledSequence = {
  origin: number
  spans: { start: number; end: number; keys: readonly string[] }[]
}

export function compileSequence(reply: Reply, origin: number): CompiledSequence | null {
  if (reply.tool === "skip") return null
  const spans: CompiledSequence["spans"] = []
  let cursor = origin
  const steps = reply.steps.slice(0, MAX_SEQUENCE_STEPS)
  for (const step of steps) {
    const frames = Math.max(0, Math.floor(step.frames))
    if (frames === 0) continue
    spans.push({ start: cursor, end: cursor + frames, keys: step.keys })
    cursor += frames
  }
  return { origin, spans }
}

export function keysAt(program: CompiledSequence | null, frame: number): readonly string[] {
  if (!program) return []
  for (const span of program.spans) {
    if (frame >= span.start && frame < span.end) return span.keys
  }
  return []
}

export function sameKeys(a: readonly string[], b: readonly string[]): boolean {
  if (a.length !== b.length) return false
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return false
  return true
}

export function compressKeys(frames: readonly (readonly string[])[]): SequenceStep[] {
  const steps: SequenceStep[] = []
  for (const keys of frames) {
    const last = steps[steps.length - 1]
    if (last && sameKeys(last.keys, keys)) last.frames += 1
    else steps.push({ frames: 1, keys: [...keys] })
  }
  return steps.slice(0, MAX_SEQUENCE_STEPS)
}
