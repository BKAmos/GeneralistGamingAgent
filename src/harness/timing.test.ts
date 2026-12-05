import { describe, expect, it } from "vitest"
import type { GameWorld } from "../games/types.ts"
import {
  DECISION_MS,
  FPS,
  FRAME_MS,
  FRAMES_PER_DECISION,
  nextDecisionAfter,
} from "./clock.ts"
import { compileSequence } from "./sequence.ts"
import { Session, type Policy } from "./session.ts"

function tapeWorld(): GameWorld {
  return {
    id: "tape",
    width: 1,
    height: 1,
    pixels: new Uint8ClampedArray(4),
    score: 0,
    tick() {},
  }
}

describe("20 fps harness", () => {
  it("ticks at 50 ms with a decision point every 4 frames", () => {
    expect(FPS).toBe(20)
    expect(FRAME_MS).toBe(50)
    expect(FRAMES_PER_DECISION).toBe(4)
    expect(DECISION_MS).toBe(200)
    expect(nextDecisionAfter(0)).toBe(4)
    expect(nextDecisionAfter(1)).toBe(4)
    expect(nextDecisionAfter(3)).toBe(4)
    expect(nextDecisionAfter(4)).toBe(8)
    expect(nextDecisionAfter(5)).toBe(8)
    expect(nextDecisionAfter(8)).toBe(12)
  })

  it("advances 1000 ms of game time across 20 frames", () => {
    const session = new Session(tapeWorld(), () => ({ tool: "skip" }), 0)
    for (let i = 0; i < 20; i++) session.tick()
    const done = session.tick()
    expect(done.frame).toBe(20)
    expect(done.elapsedMs).toBe(1000)
  })

  it("keeps the reflex sequence running until the next decision point", () => {
    const policy: Policy = () => ({
      tool: "sequence",
      steps: [{ frames: 20, keys: ["ArrowLeft"] }],
    })
    const session = new Session(
      tapeWorld(),
      policy,
      5,
      { tool: "sequence", steps: [{ frames: 40, keys: ["ArrowRight"] }] },
    )
    const views = Array.from({ length: 12 }, () => session.tick())

    for (const frame of [0, 1, 2, 3, 4, 5, 6, 7]) {
      expect(views[frame]?.reflexKeys).toEqual(["ArrowRight"])
    }
    expect(views[5]).toMatchObject({
      planner: "planning",
      planStartedFrame: 0,
      replyReadyFrame: 5,
      replyApplyFrame: 8,
      reflexKeys: ["ArrowRight"],
    })
    expect((views[6]?.frame ?? 0) - (views[6]?.planStartedFrame ?? 0)).toBe(6)
    expect(views[8]?.reflexKeys).toEqual(["ArrowLeft"])
    expect(views[8]?.decision).toBe(true)
  })

  it("does not let a reply change keys on a non-decision frame", () => {
    const session = new Session(
      tapeWorld(),
      () => ({ tool: "sequence", steps: [{ frames: 12, keys: ["Space"] }] }),
      1,
      { tool: "sequence", steps: [{ frames: 30, keys: ["ArrowRight"] }] },
    )
    const views = Array.from({ length: 8 }, () => session.tick())
    const changes = views.flatMap((view, index) => {
      if (index === 0) return []
      const previous = views[index - 1]?.reflexKeys.join("+")
      const current = view.reflexKeys.join("+")
      return previous === current ? [] : [view.frame]
    })
    expect(changes.length).toBeGreaterThan(0)
    for (const frame of changes) expect(frame % FRAMES_PER_DECISION).toBe(0)
    expect(views[1]?.reflexKeys).toEqual(["ArrowRight"])
    expect(views[4]?.reflexKeys).toEqual(["Space"])
  })

  it("lets skip leave the running sequence in place", () => {
    const session = new Session(
      tapeWorld(),
      () => ({ tool: "skip" }),
      5,
      { tool: "sequence", steps: [{ frames: 40, keys: ["ArrowRight"] }] },
    )
    const views = Array.from({ length: 12 }, () => session.tick())
    for (const view of views) expect(view.reflexKeys).toEqual(["ArrowRight"])
  })

  it("truncates a sequence at 200 steps", () => {
    const steps = Array.from({ length: 201 }, () => ({ frames: 1, keys: ["Space"] }))
    const compiled = compileSequence({ tool: "sequence", steps }, 0)
    expect(compiled?.spans).toHaveLength(200)
  })
})
