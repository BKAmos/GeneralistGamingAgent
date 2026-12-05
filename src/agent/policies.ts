import type { PlanInput } from "../harness/session.ts"
import type { Reply } from "../harness/sequence.ts"
import { compressKeys } from "../harness/sequence.ts"
import { stepBounded, stepHeld } from "../sim/motion.ts"
import { readGoals, readKiln, readPlayer } from "./pixels.ts"

export type PolicyName = "latch" | "snapshot"

function emptySequence(frames: number): Reply {
  if (frames <= 0) return { tool: "skip" }
  return { tool: "sequence", steps: [{ frames, keys: [] }] }
}

function latchKiln(input: PlanInput): Reply {
  const scene = readKiln(input.pixels, input.width, input.height)
  if (!scene) return emptySequence(input.openLoopFrames)
  const keys: string[][] = Array.from({ length: input.openLoopFrames }, () => [])
  for (const cell of scene.markCells) {
    const distance = cell - scene.windowCell
    const offset = distance - input.framesUntilApply
    if (offset >= 0 && offset < keys.length) keys[offset] = ["Space"]
  }
  return { tool: "sequence", steps: compressKeys(keys) }
}

function snapshotKiln(input: PlanInput): Reply {
  const scene = readKiln(input.pixels, input.width, input.height)
  if (!scene) return emptySequence(1)
  const windowMarked = scene.markCells.includes(scene.windowCell)
  if (!windowMarked) return emptySequence(input.openLoopFrames)
  return { tool: "sequence", steps: [{ frames: 1, keys: ["Space"] }] }
}

function dirFromDelta(delta: number): -1 | 0 | 1 {
  if (delta > 0.5) return 1
  if (delta < -0.5) return -1
  return 0
}

function keysFor(axis: "x" | "y" | "xy", dx: number, dy: number): string[] {
  const keys: string[] = []
  const useX = axis === "x" || (axis === "xy" && Math.abs(dx) >= Math.abs(dy))
  if (useX) {
    const dir = dirFromDelta(dx)
    if (dir < 0) keys.push("ArrowLeft")
    if (dir > 0) keys.push("ArrowRight")
    return keys
  }
  const dir = dirFromDelta(dy)
  if (dir < 0) keys.push("ArrowUp")
  if (dir > 0) keys.push("ArrowDown")
  return keys
}

function axisOf(gameId: string): "x" | "y" | "xy" {
  if (gameId === "slit-current") return "y"
  if (gameId === "cinder-orchard") return "xy"
  return "x"
}

type Body = { x: number; y: number; w: number; h: number; vx: number; vy: number }

function nearest(player: { x: number; y: number; w: number; h: number }, goals: Body[]): Body | null {
  let best: Body | null = null
  let bestD = Infinity
  for (const goal of goals) {
    const dx = goal.x + goal.w / 2 - (player.x + player.w / 2)
    const dy = goal.y + goal.h / 2 - (player.y + player.h / 2)
    const d = dx * dx + dy * dy
    if (d < bestD) {
      bestD = d
      best = goal
    }
  }
  return best
}

function stepBody(body: Body, width: number, height: number, keys: readonly string[]): Body {
  const hx: -1 | 0 | 1 =
    keys.includes("ArrowLeft") && !keys.includes("ArrowRight")
      ? -1
      : keys.includes("ArrowRight") && !keys.includes("ArrowLeft")
        ? 1
        : 0
  const hy: -1 | 0 | 1 =
    keys.includes("ArrowUp") && !keys.includes("ArrowDown")
      ? -1
      : keys.includes("ArrowDown") && !keys.includes("ArrowUp")
        ? 1
        : 0
  return {
    ...body,
    x: stepHeld(body.x, body.w, width, hx),
    y: stepHeld(body.y, body.h, height, hy),
  }
}

function stepGoal(goal: Body, width: number, height: number): Body {
  const nx = goal.vx === 0 ? { pos: goal.x, vel: 0 } : stepBounded(goal.x, goal.vx, goal.w, width)
  const ny = goal.vy === 0 ? { pos: goal.y, vel: 0 } : stepBounded(goal.y, goal.vy, goal.h, height)
  return { ...goal, x: nx.pos, y: ny.pos, vx: nx.vel, vy: ny.vel }
}

function latchTrack(input: PlanInput): Reply {
  const player0 = readPlayer(input.pixels, input.width, input.height)
  let goals = readGoals(input.pixels, input.width, input.height, input.gameId).map((goal) => ({ ...goal }))
  if (!player0 || goals.length === 0) return emptySequence(input.openLoopFrames)
  let player: Body = { ...player0, vx: 0, vy: 0 }
  for (let i = 0; i < input.framesUntilApply; i++) {
    const keys = input.reflexUntilApply[i] ?? []
    player = stepBody(player, input.width, input.height, keys)
    goals = goals.map((goal) => stepGoal(goal, input.width, input.height))
  }
  const axis = axisOf(input.gameId)
  const planned: string[][] = []
  for (let i = 0; i < input.openLoopFrames; i++) {
    const target = nearest(player, goals)
    if (!target) {
      planned.push([])
      continue
    }
    const dx = target.x + target.w / 2 - (player.x + player.w / 2)
    const dy = target.y + target.h / 2 - (player.y + player.h / 2)
    const keys = keysFor(axis, dx, dy)
    planned.push(keys)
    player = stepBody(player, input.width, input.height, keys)
    goals = goals.map((goal) => stepGoal(goal, input.width, input.height))
  }
  return { tool: "sequence", steps: compressKeys(planned) }
}

function snapshotTrack(input: PlanInput): Reply {
  const player = readPlayer(input.pixels, input.width, input.height)
  const goals = readGoals(input.pixels, input.width, input.height, input.gameId)
  if (!player || goals.length === 0) return emptySequence(input.openLoopFrames)
  const target = nearest(player, goals)
  if (!target) return emptySequence(input.openLoopFrames)
  const dx = target.x + target.w / 2 - (player.x + player.w / 2)
  const dy = target.y + target.h / 2 - (player.y + player.h / 2)
  const keys = keysFor(axisOf(input.gameId), dx, dy)
  return { tool: "sequence", steps: [{ frames: input.openLoopFrames, keys }] }
}

export function makePolicy(name: PolicyName): (input: PlanInput) => Reply {
  return (input) => {
    if (input.gameId === "kiln-line") return name === "latch" ? latchKiln(input) : snapshotKiln(input)
    return name === "latch" ? latchTrack(input) : snapshotTrack(input)
  }
}
