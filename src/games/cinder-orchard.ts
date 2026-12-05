import { stepBounded, stepHeld } from "../sim/motion.ts"
import type { Rgb } from "../sim/palette.ts"
import { BG, CUE_X, CUE_Y, GOAL, GOAL_B, PLAYER } from "../sim/palette.ts"
import { createSurface } from "../sim/surface.ts"
import type { GameSpec, GameWorld } from "./types.ts"

const WIDTH = 96
const HEIGHT = 64
const LANTERN = 8
const CINDER = 5

type Cinder = { x: number; y: number; vx: number; vy: number; color: Rgb }

export const cinderOrchard: GameSpec = {
  id: "cinder-orchard",
  title: "Cinder Orchard",
  genre: "tracking",
  brief:
    "Two cinders bounce through a dark orchard. Cover a cinder with the cyan lantern to bank it. Orange marks horizontal drift; green marks vertical drift.",
  controls: "Arrow keys move the lantern one pixel per frame.",
  create: () => createOrchard(),
}

function paintCinder(surface: ReturnType<typeof createSurface>, cinder: Cinder) {
  surface.rect(cinder.x, cinder.y, CINDER, CINDER, cinder.color)
  const cueX = cinder.vx > 0 ? cinder.x + CINDER - 1 : cinder.x
  const cueY = cinder.vy > 0 ? cinder.y + CINDER - 1 : cinder.y
  surface.set(cueX, cinder.y + 1, CUE_X)
  surface.set(cinder.x + 1, cueY, CUE_Y)
}

function createOrchard(): GameWorld {
  const surface = createSurface(WIDTH, HEIGHT)
  let score = 0
  let lanternX = 40
  let lanternY = 40
  const cinders: Cinder[] = [
    { x: 8, y: 10, vx: 1, vy: 1, color: GOAL },
    { x: 70, y: 22, vx: -1, vy: 1, color: GOAL_B },
  ]

  const render = () => {
    surface.fill(BG)
    for (const cinder of cinders) paintCinder(surface, cinder)
    surface.rect(lanternX, lanternY, LANTERN, LANTERN, PLAYER)
  }

  render()

  return {
    id: "cinder-orchard",
    width: WIDTH,
    height: HEIGHT,
    pixels: surface.pixels,
    get score() {
      return score
    },
    set score(value: number) {
      score = value
    },
    tick(keys) {
      const hx: -1 | 0 | 1 =
        keys.has("ArrowLeft") && !keys.has("ArrowRight")
          ? -1
          : keys.has("ArrowRight") && !keys.has("ArrowLeft")
            ? 1
            : 0
      const hy: -1 | 0 | 1 =
        keys.has("ArrowUp") && !keys.has("ArrowDown")
          ? -1
          : keys.has("ArrowDown") && !keys.has("ArrowUp")
            ? 1
            : 0
      lanternX = stepHeld(lanternX, LANTERN, WIDTH, hx)
      lanternY = stepHeld(lanternY, LANTERN, HEIGHT, hy)
      for (const cinder of cinders) {
        const nx = stepBounded(cinder.x, cinder.vx, CINDER, WIDTH)
        const ny = stepBounded(cinder.y, cinder.vy, CINDER, HEIGHT)
        cinder.x = nx.pos
        cinder.vx = nx.vel
        cinder.y = ny.pos
        cinder.vy = ny.vel
        const hit =
          lanternX < cinder.x + CINDER &&
          lanternX + LANTERN > cinder.x &&
          lanternY < cinder.y + CINDER &&
          lanternY + LANTERN > cinder.y
        if (hit) score += 1
      }
      render()
    },
  }
}
