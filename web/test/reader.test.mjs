import assert from 'node:assert/strict'
import test from 'node:test'
import { readFileSync } from 'node:fs'
import { crc32, deflateSync, inflateSync } from 'node:zlib'
import { readPNG, MAX_BYTES, WIDTH, HEIGHT } from '../src/png.ts'
import { decode, monthLength, unpackPairs } from '../src/reader.ts'
import { crc16, stitch, flower } from '../src/geometry.ts'
import { csv, toGrids } from '../src/table.ts'

const panel = readFileSync('../artwork/phase02/surat-2025.png')
const read = (...parts) => readPNG(new Blob(parts))
const prefix = panel.subarray(0, 33),
  end = panel.subarray(-12)
function chunk(type, data) {
  const out = Buffer.alloc(12 + data.length)
  out.writeUInt32BE(data.length)
  out.write(type, 4)
  out.set(data, 8)
  out.writeUInt32BE(crc32(out.subarray(4, -4)), out.length - 4)
  return out
}
function payload() {
  const blocks = []
  for (let p = 33; p < panel.length - 12; ) {
    const n = panel.readUInt32BE(p)
    blocks.push(panel.subarray(p + 8, p + 8 + n))
    p += 12 + n
  }
  return Buffer.concat(blocks)
}

test('Gregorian years include century exceptions and year 1', () => {
  for (const [y, n] of [
    [1, 365],
    [2000, 366],
    [2072, 366],
    [2100, 365],
    [9999, 365],
  ]) {
    assert.equal(
      Array.from({ length: 12 }, (_, i) => monthLength(y, i + 1)).reduce((a, b) => a + b),
      n,
    )
  }
})
test('published CRC, signed and maximum control packets', () => {
  assert.equal(crc16(Buffer.from('123456789')), 0x29b1)
  const v = JSON.parse(readFileSync('../tests/vectors/visible/reader.json'))
  assert.deepEqual(
    unpackPairs(Buffer.from('ffff86e8ffffffff0fc00000003e0000f231f0', 'hex')),
    v.signed.january,
  )
  assert.deepEqual(
    unpackPairs(Buffer.from('0001efc2f8000f7e17c0007bf0be00015cc1f0', 'hex')),
    v.limits.january,
  )
})
test('all 49 stitch samples matter and contrast threshold is inclusive', () => {
  for (const slope of [0, 1]) {
    const raster = new Uint32Array(WIDTH * 7)
    for (const contrast of [96, 95]) {
      for (let x = -2; x <= 2; x++)
        for (let y = -2; y <= 2; y++) {
          if (Math.abs(x + (slope ? y : -y)) <= 1) raster[(y + 3) * WIDTH + 3 + x] = contrast * 0x010101
        }
      if (contrast === 96) assert.equal(stitch(raster, 3, 3), slope)
      else assert.throws(() => stitch(raster, 3, 3), /broken/)
    }
    for (let i = 0; i < raster.length; i++) if (raster[i]) raster[i] = 0xffffff
    raster[0] = 1
    assert.throws(() => stitch(raster, 3, 3), /broken/)
  }
})
test('oversize, geometry and PNG type rejected before a full-file read', async () => {
  const noRead = () => assert.fail('unexpected allocation')
  await assert.rejects(readPNG({ size: MAX_BYTES + 1, slice: noRead }), /32 MiB/)
  for (const [offset, value] of [
    [16, 255],
    [23, 1],
    [24, 16],
    [25, 6],
    [26, 1],
    [27, 1],
    [28, 2],
  ]) {
    const bytes = Buffer.from(prefix)
    bytes[offset] = value
    await assert.rejects(
      readPNG({ size: MAX_BYTES, slice: () => new Blob([bytes]), arrayBuffer: noRead }),
      /5120|opaque/,
    )
  }
  assert.throws(() => decode(new Uint8ClampedArray(20)), /capacity/)
})
test('chunk checks reject metadata, broken CRC, appended and truncated data', async () => {
  await assert.rejects(read('<script>bad()</script>'), /signature/)
  await assert.rejects(
    read(prefix, chunk('tEXt', Buffer.from('city\0secret')), panel.subarray(33)),
    /metadata/,
  )
  await assert.rejects(read(panel, 'hidden'), /trailing/)
  await assert.rejects(read(panel.subarray(0, -5)), /truncated/)
  const bad = Buffer.from(panel)
  bad[90] ^= 1
  await assert.rejects(read(bad), /checksum/)
})
test('reject incomplete, excess or malformed image data even with good chunk CRCs', async () => {
  const data = payload()
  for (const bad of [
    data.subarray(0, -3),
    Buffer.concat([data, deflateSync(Buffer.from('extra'))]),
    deflateSync(Buffer.alloc(1)),
  ])
    await assert.rejects(read(prefix, chunk('IDAT', bad), end), /compressed|missing/)
  const scan = inflateSync(data)
  await assert.rejects(
    read(prefix, chunk('IDAT', deflateSync(Buffer.concat([scan, Buffer.alloc(1)]))), end),
    /budget/,
  )
  scan[0] = 5
  await assert.rejects(read(prefix, chunk('IDAT', deflateSync(scan)), end), /filter/)
})
test('Adam7 with seven distinct passes preserves channel positions', async () => {
  const h = Buffer.from(prefix.subarray(16, 29))
  h[12] = 1
  const scan = Buffer.alloc(WIDTH * HEIGHT * 3 + (HEIGHT * 15) / 8)
  let p = 0
  for (const [startX, startY, dx, dy] of [
    [0, 0, 8, 8],
    [4, 0, 8, 8],
    [0, 4, 4, 8],
    [2, 0, 4, 4],
    [0, 2, 2, 4],
    [1, 0, 2, 2],
    [0, 1, 1, 2],
  ]) {
    for (let y = startY; y < HEIGHT; y += dy) {
      p++
      for (let x = startX; x < WIDTH; x += dx) {
        scan[p++] = x % 256
        scan[p++] = y % 256
        scan[p++] = (x + y) % 256
      }
    }
  }
  const pixels = await read(prefix.subarray(0, 8), chunk('IHDR', h), chunk('IDAT', deflateSync(scan)), end)
  for (let y = 0; y < HEIGHT; y += 63)
    for (let x = 0; x < WIDTH; x += 79) {
      const i = 4 * (y * WIDTH + x)
      assert.deepEqual([...pixels.slice(i, i + 4)], [x % 256, y % 256, (x + y) % 256, 255])
    }
})
for (const [name, source] of [
  ['surat', 'surat_gfs_era5'],
  ['plant-a', 'synthetic_factory_a'],
  ['plant-b', 'synthetic_factory_b'],
]) {
  test(`${name} reproduces every canonical Phase 01 CSV byte`, async () => {
    const table = decode(await read(readFileSync(`../artwork/phase02/${name}-2025.png`)))
    assert.equal(table.status, 'ok')
    assert.equal(csv(table), readFileSync(`../data/phase01/tables/${source}_2025.csv`, 'utf8'))
    const grids = toGrids(table)
    assert.equal(grids.length, 4)
    assert.ok(grids.every((g) => g.cells.length === 372 && g.controls.length === 43))
  })
}
test('legacy manufacturing and both four-hole witnesses stay readable without guesses', async () => {
  const load = async (name) => decode(await read(readFileSync(`../artwork/${name}.png`)))
  const factory = await load('factory-2025')
  assert.equal(factory.header.version, 1)
  assert.deepEqual(factory.rows['2025-01-09'], [null, 1783, 15, 68])
  const first = await load('day04/four-a')
  assert.deepEqual(first, await load('day04/four-b'))
  assert.equal(first.status, 'damaged')
  assert.equal(Object.keys(first.rows).length, 361)
  assert.ok(toGrids(first).every((g) => g.cells.filter((c) => c[2] === 'erased').length === 4))
})

test('valid checks do not legalize unused weather codes or impossible production counts', async () => {
  // Fixed January 1 packet vectors, including CRCs bound to the published headers.
  for (const [name, hex] of [
    ['surat', '7d13e83e83e8011e'],
    ['plant-a', '001fff0020001259'],
  ]) {
    const pixels = await read(readFileSync('../artwork/phase02/' + name + '-2025.png'))
    const words = new Uint32Array(pixels.buffer)
    const data = Buffer.from(hex, 'hex')
    // Copy stitch windows from real-date and padding markers.
    flower.forEach(([dx, dy], i) => {
      const source = data[i >> 3] & (128 >> i % 8) ? 384 * WIDTH + 3904 : 256 * WIDTH + 192
      const target = (256 + dy) * WIDTH + 192 + dx
      for (let v = -3; v <= 3; v++)
        for (let u = -3; u <= 3; u++) {
          words[target + v * WIDTH + u] = words[source + v * WIDTH + u]
        }
    })
    const table = decode(pixels)
    assert.equal(table.issues.length, 1)
    assert.equal(table.issues[0].code, 'invalid_value')
    assert.deepEqual(table.evidence['2025-01-01'], Array(4).fill('invalid_value'))
    assert.equal('2025-01-01' in table.rows, false)
    assert.ok(toGrids(table).every((g) => g.cells[0][2] === 'damaged'))
  }
})
