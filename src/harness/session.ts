import type { GameWorld } from "../games/types.ts"
import { applyFrameFor, FRAME_MS, framesUntilApply, openLoopLength } from "./clock.ts"
import { compileSequence, keysAt, type CompiledSequence, type Reply } from "./sequence.ts"

export type PlanInput = {
  gameId: string
  pixels: Uint8ClampedArray
  width: number
  height: number
  frame: number
  framesUntilApply: number
  openLoopFrames: number
  reflexUntilApply: readonly (readonly string[])[]
}

export type Policy = (input: PlanInput) => Reply

export type ClockView = {
  frame: number
  elapsedMs: number
  decision: boolean
  reflexKeys: readonly string[]
  planner: "planning" | "idle"
  planStartedFrame: number | null
  replyReadyFrame: number | null
  replyApplyFrame: number | null
  score: number
}

type Pending = {
  reply: Reply
  startedFrame: number
  readyFrame: number
  applyFrame: number
}

export class Session {
  readonly world: GameWorld
  private readonly policy: Policy
  private readonly delayFrames: number
  private frame = 0
  private program: CompiledSequence | null
  private pending: Pending | null = null

  constructor(world: GameWorld, policy: Policy, delayFrames: number, initial?: Reply) {
    this.world = world
    this.policy = policy
    this.delayFrames = delayFrames
    this.program = initial ? compileSequence(initial, 0) : null
  }

  get score(): number {
    return this.world.score
  }

  tick(): ClockView {
    this.applyIfDue()
    this.startPlanIfIdle()
    const reflexKeys = keysAt(this.program, this.frame)
    const view = this.view(reflexKeys)
    this.world.tick(new Set(reflexKeys))
    this.frame += 1
    return view
  }

  private applyIfDue() {
    if (!this.pending || this.pending.applyFrame !== this.frame) return
    if (this.pending.reply.tool !== "skip") {
      this.program = compileSequence(this.pending.reply, this.frame)
    }
    this.pending = null
  }

  private startPlanIfIdle() {
    if (this.pending) return
    const until = framesUntilApply(this.frame, this.delayFrames)
    const reflexUntilApply: string[][] = []
    for (let offset = 0; offset < until; offset++) {
      reflexUntilApply.push([...keysAt(this.program, this.frame + offset)])
    }
    const reply = this.policy({
      gameId: this.world.id,
      pixels: this.world.pixels,
      width: this.world.width,
      height: this.world.height,
      frame: this.frame,
      framesUntilApply: until,
      openLoopFrames: openLoopLength(this.frame, this.delayFrames),
      reflexUntilApply,
    })
    const readyFrame = this.frame + this.delayFrames
    this.pending = {
      reply,
      startedFrame: this.frame,
      readyFrame,
      applyFrame: applyFrameFor(this.frame, this.delayFrames),
    }
  }

  private view(reflexKeys: readonly string[]): ClockView {
    return {
      frame: this.frame,
      elapsedMs: this.frame * FRAME_MS,
      decision: this.frame % 4 === 0,
      reflexKeys,
      planner: this.pending ? "planning" : "idle",
      planStartedFrame: this.pending?.startedFrame ?? null,
      replyReadyFrame: this.pending?.readyFrame ?? null,
      replyApplyFrame: this.pending?.applyFrame ?? null,
      score: this.world.score,
    }
  }
}

export function runMatch(world: GameWorld, policy: Policy, delayFrames: number, frames: number): number {
  const session = new Session(world, policy, delayFrames)
  for (let i = 0; i < frames; i++) session.tick()
  return session.score
}
