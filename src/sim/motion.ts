/** Shared bounce used by the games and by the latch planner's forward model. */
export function stepBounded(
  pos: number,
  vel: number,
  size: number,
  limit: number,
): { pos: number; vel: number } {
  let next = pos + vel
  let dir = vel
  const max = limit - size
  if (next <= 0) {
    next = 0
    dir = Math.abs(vel) || 1
  } else if (next >= max) {
    next = max
    dir = -(Math.abs(vel) || 1)
  }
  return { pos: next, vel: dir }
}

export function stepHeld(pos: number, size: number, limit: number, dir: -1 | 0 | 1): number {
  return Math.min(limit - size, Math.max(0, pos + dir))
}
