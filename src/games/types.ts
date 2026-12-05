export type GameWorld = {
  readonly id: string
  readonly width: number
  readonly height: number
  readonly pixels: Uint8ClampedArray
  score: number
  tick: (keys: ReadonlySet<string>) => void
}

export type GameSpec = {
  id: string
  title: string
  genre: string
  brief: string
  controls: string
  create: () => GameWorld
}
