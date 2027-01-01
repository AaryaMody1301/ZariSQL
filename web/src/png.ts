// Only the opaque, single-image RGB8 subset in docs/FORMAT.md.
export const WIDTH = 5120,
  HEIGHT = 1920,
  MAX_BYTES = 32 * 1024 * 1024
const signature = [137, 80, 78, 71, 13, 10, 26, 10]
const crcTable = Uint32Array.from({ length: 256 }, (_, n) => {
  for (let i = 0; i < 8; i++) n = (n >>> 1) ^ (n & 1 ? 0xedb88320 : 0)
  return n
})

export class Rejection extends Error {}

function checkHeader(bytes: Uint8Array) {
  if (bytes.length < 33 || signature.some((v, i) => v !== bytes[i]))
    throw new Rejection('Choose an original ZariSQL PNG. The signature is missing or incomplete.')
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  if (view.getUint32(8) !== 13 || view.getUint32(12) !== 0x49484452)
    throw new Rejection('The PNG header is missing or malformed.')
  if (view.getUint32(16) !== WIDTH || view.getUint32(20) !== HEIGHT)
    throw new Rejection('Expected an upright 5120 × 1920 panel. Check for rotation or resizing.')
  if (bytes[24] !== 8 || bytes[25] !== 2 || bytes[26] || bytes[27] || bytes[28] > 1)
    throw new Rejection('Use an opaque, 8-bit RGB original without a palette or alpha channel.')
}

function imageStream(bytes: Uint8Array) {
  checkHeader(bytes)
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  const compressed = new Uint8Array(bytes.length)
  let used = 0
  for (let p = 8; p + 12 <= bytes.length; ) {
    const length = view.getUint32(p),
      type = view.getUint32(p + 4),
      end = p + 8 + length
    if (end + 4 > bytes.length) break
    let crc = -1
    for (let i = p + 4; i < end; i++) crc = (crc >>> 8) ^ crcTable[(crc ^ bytes[i]) & 255]
    if (~crc >>> 0 !== view.getUint32(end))
      throw new Rejection('A PNG chunk failed its checksum. Choose an intact copy.')
    if (p !== 8) {
      if (type === 0x49444154) {
        // IDAT
        compressed.set(bytes.subarray(p + 8, end), used)
        used += length
      } else if (type === 0x49454e44 && length === 0 && end + 4 === bytes.length && used) {
        return compressed.subarray(0, used)
      } else {
        throw new Rejection('Unexpected PNG metadata, chunk or trailing bytes. Use the original export.')
      }
    }
    p = end + 4
  }
  throw new Rejection('The PNG is truncated. Its complete image and end marker are required.')
}

async function inflate(data: Uint8Array<ArrayBuffer>, size: number) {
  // Feed bounded slices with backpressure. Stop at the exact scanline budget.
  let offset = 0
  const source = new ReadableStream<Uint8Array<ArrayBuffer>>({
    pull(controller) {
      if (offset >= data.length) return controller.close()
      controller.enqueue(data.subarray(offset, offset + 4096))
      offset += 4096
    },
  })
  const reader = source.pipeThrough(new DecompressionStream('deflate')).getReader()
  const output = new Uint8Array(size)
  let count = 0
  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      if (count + value.length > size) {
        await reader.cancel()
        throw new Rejection('The expanded PNG exceeds the pixel budget.')
      }
      output.set(value, count)
      count += value.length
    }
  } catch (error) {
    if (error instanceof Rejection) throw error
    throw new Rejection('The compressed PNG data is damaged or incomplete.')
  }
  if (count !== size) throw new Rejection('The PNG is missing image rows.')
  return output
}

function paeth(a: number, b: number, c: number) {
  const da = Math.abs(b - c),
    db = Math.abs(a - c),
    dc = Math.abs(a + b - 2 * c)
  return da <= db && da <= dc ? a : db <= dc ? b : c
}

// PNG pass origins and strides. Decode samples directly without color management,
// rescaling, HTML image elements or a canvas readback.
const adam7 = [
  [0, 0, 8, 8],
  [4, 0, 8, 8],
  [0, 4, 4, 8],
  [2, 0, 4, 4],
  [0, 2, 2, 4],
  [1, 0, 2, 2],
  [0, 1, 1, 2],
]

export async function readPNG(file: Blob) {
  if (file.size > MAX_BYTES) throw new Rejection('This file exceeds the 32 MiB limit.')
  checkHeader(new Uint8Array(await file.slice(0, 33).arrayBuffer()))
  const bytes = new Uint8Array(await file.arrayBuffer())
  const compressed = imageStream(bytes)
  const passes = bytes[28] === 1 ? adam7 : [[0, 0, 1, 1]]
  const filters = passes.reduce((n, [, , , dy]) => n + HEIGHT / dy, 0)
  const scan = await inflate(compressed, WIDTH * HEIGHT * 3 + filters)
  const rgba = new Uint8ClampedArray(WIDTH * HEIGHT * 4)
  let p = 0
  for (const [x0, y0, dx, dy] of passes) {
    for (let y = y0; y < HEIGHT; y += dy) {
      const filter = scan[p++]
      if (filter > 4) throw new Rejection('The PNG uses an unknown scanline filter.')
      for (let x = x0; x < WIDTH; x += dx) {
        const start = (y * WIDTH + x) * 4
        for (let i = start; i < start + 3; i++) {
          const left = x === x0 ? 0 : rgba[i - dx * 4]
          const up = y === y0 ? 0 : rgba[i - dy * WIDTH * 4]
          const corner = x === x0 || y === y0 ? 0 : rgba[i - (dy * WIDTH + dx) * 4]
          const prediction =
            filter === 0
              ? 0
              : filter === 1
                ? left
                : filter === 2
                  ? up
                  : filter === 3
                    ? (left + up) >> 1
                    : paeth(left, up, corner)
          rgba[i] = (scan[p++] + prediction) & 255
        }
        rgba[start + 3] = 255
      }
    }
  }
  return rgba
}

// Re-encode only RGB samples. No canvas conversion, metadata or previous IDATs.
function chunk(type: string, bytes: Uint8Array) {
  const out = new Uint8Array(bytes.length + 12)
  const view = new DataView(out.buffer)
  view.setUint32(0, bytes.length)
  out.set(new TextEncoder().encode(type), 4)
  out.set(bytes, 8)
  let crc = -1
  for (const byte of out.subarray(4, -4)) crc = (crc >>> 8) ^ crcTable[(crc ^ byte) & 255]
  view.setUint32(out.length - 4, ~crc)
  return out
}

export async function writePNG(pixels: Uint8ClampedArray) {
  const header = new Uint8Array(13)
  const view = new DataView(header.buffer)
  view.setUint32(0, WIDTH)
  view.setUint32(4, HEIGHT)
  header.set([8, 2], 8)
  const scan = new Uint8Array((WIDTH * 3 + 1) * HEIGHT)
  let index = 0
  for (let i = 0; i < pixels.length; i += 4) {
    if (i % (WIDTH * 4) === 0) index++ // filter 0
    for (let j = 0; j < 3; j++) scan[index++] = pixels[i + j]
  }
  const compressed = new Blob([scan]).stream().pipeThrough(new CompressionStream('deflate'))
  const data = new Uint8Array(await new Response(compressed).arrayBuffer())
  return new Blob(
    [
      new Uint8Array(signature),
      chunk('IHDR', header),
      chunk('IDAT', data),
      chunk('IEND', new Uint8Array()),
    ],
    { type: 'image/png' },
  )
}
