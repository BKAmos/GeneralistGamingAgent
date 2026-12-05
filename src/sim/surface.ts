import type { Rgb } from "./palette.ts"

export type Surface = {
  pixels: Uint8ClampedArray
  width: number
  height: number
  fill: (color: Rgb) => void
  rect: (x: number, y: number, w: number, h: number, color: Rgb) => void
  set: (x: number, y: number, color: Rgb) => void
}

export function createSurface(width: number, height: number): Surface {
  const pixels = new Uint8ClampedArray(width * height * 4)
  const set = (x: number, y: number, color: Rgb) => {
    if (x < 0 || y < 0 || x >= width || y >= height) return
    const i = (y * width + x) * 4
    pixels[i] = color[0]
    pixels[i + 1] = color[1]
    pixels[i + 2] = color[2]
    pixels[i + 3] = 255
  }
  const fill = (color: Rgb) => {
    for (let i = 0; i < pixels.length; i += 4) {
      pixels[i] = color[0]
      pixels[i + 1] = color[1]
      pixels[i + 2] = color[2]
      pixels[i + 3] = 255
    }
  }
  const rect = (x: number, y: number, w: number, h: number, color: Rgb) => {
    const x0 = Math.max(0, x)
    const y0 = Math.max(0, y)
    const x1 = Math.min(width, x + w)
    const y1 = Math.min(height, y + h)
    for (let yy = y0; yy < y1; yy++) {
      for (let xx = x0; xx < x1; xx++) set(xx, yy, color)
    }
  }
  return { pixels, width, height, fill, rect, set }
}
