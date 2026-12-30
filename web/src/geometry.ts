import { Rejection, WIDTH } from './png.ts'
import type { Point } from './table.ts'

function quarters(offsets: Point[]) {
  const points: Point[] = []
  for (let i = 0; i < 4; i++) {
    points.push(...offsets)
    offsets = offsets.map(([x, y]) => [-y, x])
  }
  return points
}

export const flower = [
  ...quarters([
    [0, -49],
    [-4, -42],
    [4, -42],
    [-8, -35],
    [0, -35],
    [8, -35],
    [-8, -28],
    [0, -28],
    [8, -28],
    [-4, -21],
    [4, -21],
    [0, -14],
  ]),
  ...quarters([
    [23, -31],
    [31, -31],
    [23, -23],
    [31, -23],
  ]),
]
export const medallion: Point[] = [6, 8, 10, 12, 14, 16, 18, 18, 16, 14, 12, 10, 8, 6].flatMap((n, r) =>
  Array.from({ length: n }, (_, j): Point => [7 * (j - n / 2) + 3, 7 * r - 46]),
)
export const compass: Point[] = [
  [64, 88],
  [92, 100],
  [104, 128],
  [92, 156],
  [64, 168],
  [36, 156],
  [24, 128],
  [36, 100],
]

// A native 32-bit pixel view makes exact equality cheap, regardless of byte order.
const littleEndian = new Uint8Array(Uint32Array.of(1).buffer)[0] === 1
function tone(c: number) {
  return littleEndian
    ? 77 * (c & 255) + 150 * ((c >>> 8) & 255) + 29 * ((c >>> 16) & 255)
    : 77 * (c >>> 24) + 150 * ((c >>> 16) & 255) + 29 * ((c >>> 8) & 255)
}

export function stitch(rgb: Uint32Array, x: number, y: number) {
  const p = y * WIDTH + x
  const bg = rgb[p - 3 * WIDTH - 3],
    fg = rgb[p]
  const slope = rgb[p - 2 * WIDTH + 2] === fg ? 1 : 0
  const fail = () => {
    throw new Rejection(`broken stitch at (${x}, ${y})`)
  }
  if (Math.abs(tone(bg) - tone(fg)) < 96 * 256) fail()
  for (let v = -3; v <= 3; v++) {
    for (let u = -3; u <= 3; u++) {
      const thread = Math.max(Math.abs(u), Math.abs(v)) <= 2 && Math.abs(slope ? u + v : u - v) <= 1
      if (rgb[p + v * WIDTH + u] !== (thread ? fg : bg)) fail()
    }
  }
  return slope
}

export function uniform(rgb: Uint32Array, [x, y]: Point) {
  const first = rgb[y * WIDTH + x]
  for (let row = y - 64; row < y + 64; row++) {
    const start = row * WIDTH + x - 64
    for (let pos = start; pos < start + 128; pos++) if (rgb[pos] !== first) return false
  }
  return true
}

export function sample(rgb: Uint32Array, [x, y]: Point, anchors: Point[]) {
  const bytes = new Uint8Array(anchors.length / 8)
  anchors.forEach(([dx, dy], i) => {
    bytes[i >> 3] |= stitch(rgb, x + dx, y + dy) << (7 - (i % 8))
  })
  return bytes
}

export function crc16(data: Uint8Array) {
  let crc = 65535
  for (const b of data) {
    crc ^= b << 8
    for (let i = 0; i < 8; i++) crc = ((crc << 1) ^ (crc & 32768 ? 0x1021 : 0)) & 65535
  }
  return crc
}

export function passes(packet: Uint8Array, context: number[] = []) {
  const checksum = (packet[packet.length - 2] << 8) | packet[packet.length - 1]
  return crc16(new Uint8Array([...context, ...packet.subarray(0, -2)])) === checksum
}
