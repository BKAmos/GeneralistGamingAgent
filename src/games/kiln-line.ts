import { BELT, BG, BRACKET, CARGO, LAMP, MARK } from "../sim/palette.ts"
import { createSurface } from "../sim/surface.ts"
import type { GameSpec, GameWorld } from "./types.ts"

export const KILN_CELLS = 32
export const KILN_CELL = 4
export const KILN_WINDOW = 8
export const KILN_PERIOD = 7

const WIDTH = KILN_CELLS * KILN_CELL
const HEIGHT = 40

function marked(frame: number, cell: number): boolean {
  return (frame + cell) % KILN_PERIOD === 0
}

export const kilnLine: GameSpec = {
  id: "kiln-line",
  title: "Kiln Line",
  genre: "timing",
  brief:
    "A kiln belt carries blank and amber tiles. Stamp with Space only while an amber tile sits in the green bracket. The belt advances one cell every frame.",
  controls: "Space stamps the bracket cell.",
  create: () => createKiln(),
}

function createKiln(): GameWorld {
  const surface = createSurface(WIDTH, HEIGHT)
  let frame = 0
  let score = 0

  const render = (space: boolean) => {
    surface.fill(BG)
    surface.rect(0, 16, WIDTH, 14, BELT)
    for (let cell = 0; cell < KILN_CELLS; cell++) {
      const color = marked(frame, cell) ? MARK : CARGO
      surface.rect(cell * KILN_CELL, 18, KILN_CELL - 1, 10, color)
    }
    surface.rect(KILN_WINDOW * KILN_CELL, 6, KILN_CELL, 6, BRACKET)
    if (space) surface.rect(4, 4, 6, 6, LAMP)
  }

  render(false)

  return {
    id: "kiln-line",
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
      const space = keys.has("Space")
      if (space && marked(frame, KILN_WINDOW)) score += 1
      frame += 1
      render(space)
    },
  }
}
