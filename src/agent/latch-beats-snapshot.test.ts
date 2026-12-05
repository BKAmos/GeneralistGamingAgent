import { describe, expect, it } from "vitest"
import { beaconDrift } from "../games/beacon-drift.ts"
import { cinderOrchard } from "../games/cinder-orchard.ts"
import { kilnLine } from "../games/kiln-line.ts"
import { slitCurrent } from "../games/slit-current.ts"
import { runMatch } from "../harness/session.ts"
import { makePolicy } from "./policies.ts"

const FRAMES = 400
const DELAY = 8

function scores(create: () => Parameters<typeof runMatch>[0]) {
  return {
    latch: runMatch(create(), makePolicy("latch"), DELAY, FRAMES),
    snapshot: runMatch(create(), makePolicy("snapshot"), DELAY, FRAMES),
  }
}

describe("latch versus snapshot under delay", () => {
  it("latch stamps future kiln tiles and snapshot misses them", () => {
    const result = scores(() => kilnLine.create())
    expect(result.snapshot).toBe(0)
    expect(result.latch).toBeGreaterThan(result.snapshot)
  })

  it("latch stays with the beacon while snapshot chases a stale frame", () => {
    const result = scores(() => beaconDrift.create())
    expect(result.latch).toBeGreaterThan(result.snapshot)
  })

  it("latch leads the slit and the cinders under the same delay", () => {
    const slit = scores(() => slitCurrent.create())
    const cinder = scores(() => cinderOrchard.create())
    expect(slit.latch).toBeGreaterThan(slit.snapshot)
    expect(cinder.latch).toBeGreaterThan(cinder.snapshot)
  })
})
