import { KILN_CELL } from "../games/kiln-line.ts"
import type { Rgb } from "../sim/palette.ts"
import { BRACKET, CUE_X, CUE_Y, GOAL, GOAL_B, MARK, PLAYER } from "../sim/palette.ts"

export type Box = { x: number; y: number; w: number; h: number; vx: number; vy: number }

function matches(pixels: Uint8ClampedArray, index: number, color: Rgb): boolean {
  return pixels[index] === color[0] && pixels[index + 1] === color[1] && pixels[index + 2] === color[2]
}

export function boundsOf(
  pixels: Uint8ClampedArray,
  width: number,
  height: number,
  color: Rgb,
): { x: number; y: number; w: number; h: number } | null {
  let minX = width
  let minY = height
  let maxX = -1
  let maxY = -1
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const i = (y * width + x) * 4
      if (!matches(pixels, i, color)) continue
      if (x < minX) minX = x
      if (y < minY) minY = y
      if (x > maxX) maxX = x
      if (y > maxY) maxY = y
    }
  }
  if (maxX < 0) return null
  return { x: minX, y: minY, w: maxX - minX + 1, h: maxY - minY + 1 }
}

function cueSign(
  pixels: Uint8ClampedArray,
  width: number,
  height: number,
  box: { x: number; y: number; w: number; h: number },
  color: Rgb,
  axis: "x" | "y",
): number {
  const center = axis === "x" ? box.x + (box.w - 1) / 2 : box.y + (box.h - 1) / 2
  let found = 0
  for (let y = box.y; y < box.y + box.h; y++) {
    for (let x = box.x; x < box.x + box.w; x++) {
      if (x < 0 || y < 0 || x >= width || y >= height) continue
      const i = (y * width + x) * 4
      if (!matches(pixels, i, color)) continue
      const value = axis === "x" ? x : y
      found = value >= center ? 1 : -1
    }
  }
  return found
}

function boxOf(
  pixels: Uint8ClampedArray,
  width: number,
  height: number,
  color: Rgb,
  axes: "x" | "y" | "xy",
): Box | null {
  const bounds = boundsOf(pixels, width, height, color)
  if (!bounds) return null
  const vx = axes === "y" ? 0 : cueSign(pixels, width, height, bounds, CUE_X, "x")
  const vy = axes === "x" ? 0 : cueSign(pixels, width, height, bounds, CUE_Y, "y")
  return { ...bounds, vx: vx || (axes === "y" ? 0 : 1), vy: vy || (axes === "x" ? 0 : 1) }
}

export function readPlayer(
  pixels: Uint8ClampedArray,
  width: number,
  height: number,
): { x: number; y: number; w: number; h: number } | null {
  return boundsOf(pixels, width, height, PLAYER)
}

export function readGoals(
  pixels: Uint8ClampedArray,
  width: number,
  height: number,
  gameId: string,
): Box[] {
  if (gameId === "cinder-orchard") {
    const goals = [
      boxOf(pixels, width, height, GOAL, "xy"),
      boxOf(pixels, width, height, GOAL_B, "xy"),
    ]
    return goals.filter((goal): goal is Box => goal !== null)
  }
  if (gameId === "slit-current") {
    const goal = boxOf(pixels, width, height, GOAL, "y")
    return goal ? [goal] : []
  }
  const goal = boxOf(pixels, width, height, GOAL, "x")
  return goal ? [goal] : []
}

export function readKiln(pixels: Uint8ClampedArray, width: number, height: number): {
  windowCell: number
  markCells: number[]
} | null {
  const bracket = boundsOf(pixels, width, height, BRACKET)
  if (!bracket) return null
  const windowCell = Math.floor(bracket.x / KILN_CELL)
  const marks = new Set<number>()
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const i = (y * width + x) * 4
      if (!matches(pixels, i, MARK)) continue
      marks.add(Math.floor(x / KILN_CELL))
    }
  }
  return { windowCell, markCells: [...marks].sort((a, b) => a - b) }
}
