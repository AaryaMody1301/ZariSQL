import { WIDTH } from './png.ts'
import type { Point, Tile } from './table.ts'

export type Step = { label: string; centers: Point[]; flip?: boolean }

export function randomDays(days: Tile[], seed: number) {
  const pool = days.filter((t) => t.state === 'direct')
  const chosen: Tile[] = []
  while (chosen.length < 12 && pool.length) {
    seed = (Math.imul(1664525, seed) + 1013904223) >>> 0
    chosen.push(...pool.splice(Math.floor((seed * pool.length) / 2 ** 32), 1))
  }
  return chosen
}

// Change the native samples, including the entire check area on erasure.
export function damage(source: Uint8ClampedArray, steps: Step[]) {
  const copy = source.slice()
  const pixels = new Uint32Array(copy.buffer)
  for (const step of steps)
    for (const [x, y] of step.centers) {
      if (step.flip) {
        // Mirror only the low bit of the north petal. Leave its CRC stale.
        for (let v = y - 17; v <= y - 11; v++) {
          const mid = v * WIDTH + x
          for (let u = 1; u <= 3; u++) {
            const temp = pixels[mid + u]
            pixels[mid + u] = pixels[mid - u]
            pixels[mid - u] = temp
          }
        }
      } else
        for (let v = y - 64; v < y + 64; v++) {
          for (let u = x - 64; u < x + 64; u++) copy.set([20, 20, 20, 255], (v * WIDTH + u) * 4)
        }
    }
  return copy
}
