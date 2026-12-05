import { stepBounded, stepHeld } from "../sim/motion.ts"
import { BG, CUE_X, GOAL, PLAYER } from "../sim/palette.ts"
import { createSurface } from "../sim/surface.ts"
import type { GameSpec, GameWorld } from "./types.ts"

const WIDTH = 96
const HEIGHT = 54
const BEACON_W = 5
const BEACON_H = 5
const CATCHER_W = 12
const CATCHER_H = 4

export const beaconDrift: GameSpec = {
  id: "beacon-drift",
  title: "Beacon Drift",
  genre: "tracking",
  brief:
    "An amber beacon drifts across the ceiling and bounces off the walls. Keep the cyan catcher under it. An orange pixel on the beacon shows which way it will move next.",
  controls: "ArrowLeft and ArrowRight move the catcher.",
  create: () => createBeacon(),
}

function paintBody(
  surface: ReturnType<typeof createSurface>,
  x: number,
  y: number,
  w: number,
  h: number,
  vx: number,
) {
  surface.rect(x, y, w, h, GOAL)
  const cueX = vx > 0 ? x + w - 1 : x
  surface.set(cueX, y + Math.floor(h / 2), CUE_X)
}

function createBeacon(): GameWorld {
  const surface = createSurface(WIDTH, HEIGHT)
  let score = 0
  let beaconX = 6
  let beaconV = 1
  let catcherX = 74

  const render = () => {
    surface.fill(BG)
    paintBody(surface, beaconX, 8, BEACON_W, BEACON_H, beaconV)
    surface.rect(catcherX, 46, CATCHER_W, CATCHER_H, PLAYER)
  }

  render()

  return {
    id: "beacon-drift",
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
        keys.has("ArrowLeft") && !keys.has("ArrowRight")
          ? -1
          : keys.has("ArrowRight") && !keys.has("ArrowLeft")
            ? 1
            : 0
      catcherX = stepHeld(catcherX, CATCHER_W, WIDTH, dir)
      const next = stepBounded(beaconX, beaconV, BEACON_W, WIDTH)
      beaconX = next.pos
      beaconV = next.vel
      const overlap = catcherX < beaconX + BEACON_W && catcherX + CATCHER_W > beaconX
      if (overlap) score += 1
      render()
    },
  }
}
