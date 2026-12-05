import { beaconDrift } from "./beacon-drift.ts"
import { cinderOrchard } from "./cinder-orchard.ts"
import { kilnLine } from "./kiln-line.ts"
import { slitCurrent } from "./slit-current.ts"
import type { GameSpec } from "./types.ts"

export const games: readonly GameSpec[] = [kilnLine, beaconDrift, slitCurrent, cinderOrchard]

export function gameById(id: string): GameSpec {
  const found = games.find((game) => game.id === id)
  if (!found) throw new Error(`Unknown game ${id}`)
  return found
}
