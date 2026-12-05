import { useEffect, useRef } from "react"

type PixelCanvasProps = {
  pixels: Uint8ClampedArray
  width: number
  height: number
  scale?: number
  label: string
}

export function PixelCanvas({ pixels, width, height, scale = 4, label }: PixelCanvasProps) {
  const ref = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = ref.current
    if (!canvas) return
    const ctx = canvas.getContext("2d")
    if (!ctx || pixels.length !== width * height * 4) return
    ctx.putImageData(new ImageData(new Uint8ClampedArray(pixels), width, height), 0, 0)
  }, [pixels, width, height])

  return (
    <canvas
      ref={ref}
      width={width}
      height={height}
      aria-label={label}
      className="pixel-canvas"
      style={{ width: width * scale, height: height * scale }}
    />
  )
}
