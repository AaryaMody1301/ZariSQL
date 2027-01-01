import { toGrids } from './table.ts'
import { solveFields } from './solve.ts'
import { readPNG, Rejection } from './png.ts'
import { decode } from './reader.ts'

self.onmessage = async ({ data }: MessageEvent<Blob>) => {
  try {
    const pixels = await readPNG(data)
    const table = decode(pixels)
    const findings = solveFields(toGrids(table), table.header.profile === 'manufacturing', table.weighted)
    self.postMessage({ pixels, table, findings }, { transfer: [pixels.buffer] })
  } catch (error) {
    const message =
      error instanceof Rejection
        ? error.message
        : 'Unable to read this file. Try an original PNG in a current browser.'
    self.postMessage({ error: message })
  }
}
