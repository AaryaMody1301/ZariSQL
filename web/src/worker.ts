import { readPNG, Rejection } from './png.ts'
import { decode } from './reader.ts'

self.onmessage = async ({ data }: MessageEvent<Blob>) => {
  try {
    const pixels = await readPNG(data)
    const table = decode(pixels)
    self.postMessage({ pixels, table }, { transfer: [pixels.buffer] })
  } catch (error) {
    const message =
      error instanceof Rejection
        ? error.message
        : 'Unable to read this file. Try an original PNG in a current browser.'
    self.postMessage({ error: message })
  }
}
