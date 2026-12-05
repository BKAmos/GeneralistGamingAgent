import { stepBounded, stepHeld } from "../sim/motion.ts"
import { BG, CUE_Y, GOAL, PLAYER, WALL } from "../sim/palette.ts"
import { createSurface } from "../sim/surface.ts"
import type { GameSpec, GameWorld } from "./types.ts"

const WIDTH = 96
const HEIGHT = 64
const SLIT_H = 10
const SLIT_W = 8
const SHUTTLE_H = 8
const SHUTTLE_W = 8

export const slitCurrent: GameSpec = {
  id: "slit-current",
  title: "Slit Current",
  genre: "tracking",
  brief:
    "A slit in the right-hand wall slides up and down. Match the cyan shuttle to the amber slit. A green pixel on the slit shows its next vertical step.",
  controls: "ArrowUp and ArrowDown move the shuttle.",
  create: () => createSlit(),
}

function createSlit(): GameWorld {
  const surface = createSurface(WIDTH, HEIGHT)
  let score = 0
  let slitY = 4
  let slitV = 1
  let shuttleY = 48

  const render = () => {
    surface.fill(BG)
    surface.rect(78, 0, SLIT_W, HEIGHT, WALL)
    surface.rect(78, slitY, SLIT_W, SLIT_H, GOAL)
    const cueY = slitV > 0 ? slitY + SLIT_H - 1 : slitY
    surface.set(78 + Math.floor(SLIT_W / 2), cueY, CUE_Y)
    surface.rect(8, shuttleY, SHUTTLE_W, SHUTTLE_H, PLAYER)
  }

  render()

  return {
    id: "slit-current",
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
      const dir: -1 | 0 | 1 =
        keys.has("ArrowUp") && !keys.has("ArrowDown")
          ? -1
          : keys.has("ArrowDown") && !keys.has("ArrowUp")
            ? 1
            : 0
      shuttleY = stepHeld(shuttleY, SHUTTLE_H, HEIGHT, dir)
      const next = stepBounded(slitY, slitV, SLIT_H, HEIGHT)
      slitY = next.pos
      slitV = next.vel
      const overlap = shuttleY < slitY + SLIT_H && shuttleY + SHUTTLE_H > slitY
      if (overlap) score += 1
      render()
    },
  }
}
