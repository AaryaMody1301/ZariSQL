import { HEIGHT, WIDTH, Rejection } from './png.ts'
import { compass, flower, medallion, passes, sample, stitch, uniform } from './geometry.ts'
import { bounds } from './table.ts'
import type { Axis, Border, Fault, Header, Pair, Point, Table, Tile, Value } from './table.ts'

const weather = ['forecast_24h', 'forecast_72h', 'forecast_168h', 'reference']
const factory = ['units_produced', 'units_inspected', 'units_rejected', 'downtime_minutes']
const series: Record<string, string> = {
  '1211': 'surat',
  '2122': 'plant-a',
  '2132': 'plant-b',
  '1112': 'synthetic-weather',
  '2142': 'synthetic-factory',
  '1313': 'custom-weather',
  '2343': 'custom-factory',
}

function identify(rgb: Uint32Array) {
  const packet = sample(rgb, [4160, 1792], medallion)
  if (!passes(packet))
    throw new Rejection('The header checksum failed. Check the orientation and original file.')
  const body = Array.from(packet.subarray(0, 19))
  const [, , , , version, id, , , origin, protection, bits] = body
  const year = packet[6] * 256 + packet[7]
  const temperature = id === 1
  if (String.fromCharCode(...body.slice(0, 4)) !== 'ZARI' || (version !== 1 && version !== 2))
    throw new Rejection('Unknown signature or layout version. Use a layout 1 or 2 panel.')
  if (id !== 1 && id !== 2) throw new Rejection('Unknown domain profile.')
  if (year < 1 || year > 9999 || (protection !== 1 && !(version === 2 && protection === 2)) || bits !== 12)
    throw new Rejection('Unsupported year, protection mode or stitch width.')
  const names = temperature ? [...weather.slice(0, 3), 'era5'].map((n) => n + '_tenths_c') : factory
  const header: Header = {
    profile: temperature ? 'surat_weather' : 'manufacturing',
    version,
    year,
    fields: names.map((name, i) => ({
      name,
      unit: temperature ? '°C' : i === 3 ? 'minutes' : 'units',
      scale: temperature ? 1 : 0,
    })),
    origin: ['', 'synthetic', 'real', 'custom'][origin],
    protection: protection === 2 ? 'reinforced' : 'basic',
    bits: 12,
  }
  if (version === 1) {
    const schema = temperature ? [1, 17, 2, 17, 3, 17, 4, 17] : [5, 32, 6, 32, 7, 32, 8, 48]
    if (origin !== 1 || schema.some((v, i) => v !== body[11 + i]))
      throw new Rejection('Unsupported pilot fields or origin.')
  } else {
    if (sample(rgb, [0, 0], compass)[0] !== (protection === 2 ? 0xd3 : 0xd2))
      throw new Rejection('Invalid orientation mark.')
    const site = body[17],
      source = body[18]
    const key = [id, origin, site, source].join('')
    const target = temperature ? [8, 69, 28, 115, 2, 28] : [128, 0, 128, 0, 255, 255]
    if (!series[key] || target.some((v, i) => v !== body[11 + i]))
      throw new Rejection('Unknown origin, location, time or source.')
    header.series = series[key]
    header.location = ['', 'SURAT', 'PLANT_A', 'PLANT_B', 'FACTORY'][site]
    header.latitude_e2 = temperature ? 2117 : null
    header.longitude_e2 = temperature ? 7283 : null
    header.valid_minute_utc = temperature ? 540 : null
    header.sources =
      source === 1 ? ['OPEN_METEO', 'gfs_global', 'era5'] : [source === 2 ? 'SYNTHETIC' : 'CUSTOM']
    header.columns = ['date', ...(temperature ? weather : factory)]
  }
  return { header, body }
}

export function monthLength(year: number, month: number) {
  const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0)
  return [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1]
}

const pad = (n: number) => String(n).padStart(2, '0')

function readTile(table: Table, rgb: Uint32Array, body: number[], month: number, day: number) {
  const { year, profile, fields } = table.header
  const date = [String(year).padStart(4, '0'), pad(month), pad(day)].join('-')
  const x = 64 + 128 * day,
    y = 128 + 128 * month
  const tile: Tile = { date, month, day, center: [x, y], tips: [], state: 'padding' }
  table.tiles.push(tile)
  if (day > monthLength(year, month)) {
    if (stitch(rgb, x, y) !== 1)
      throw new Rejection(`Expected a padding diamond at month ${month}, day ${day}.`)
    return
  }
  tile.tips = [0, 12, 24, 36].map((i) => [x + flower[i][0], y + flower[i][1]])
  function reject(code: Fault, detail: string) {
    tile.state = code
    table.issues.push({ at: date, code, detail })
    table.evidence[date] = [code, code, code, code]
  }
  let marker, packet
  try {
    marker = stitch(rgb, x, y)
    if (marker === 0) packet = sample(rgb, tile.center, flower)
  } catch (error) {
    if (!(error instanceof Rejection)) throw error
    return uniform(rgb, tile.center)
      ? reject('erased', 'uniform tile, including its check')
      : reject('invalid_symbol', error.message)
  }
  if (!packet) throw new Rejection(`Expected a day flower at month ${month}, day ${day}.`)
  const codes = [0, 3].flatMap((i) => [
    packet[i] * 16 + (packet[i + 1] >> 4),
    (packet[i + 1] & 15) * 256 + packet[i + 2],
  ])
  tile.codes = codes
  if (!passes(packet, [...body, 68, month, day]))
    return reject('bad_check', `failed local check at (${x}, ${y})`)
  const values = codes.map((code) =>
    code === 4095 ? null : code - (profile === 'surat_weather' ? 1000 : 0),
  )
  let previous = Infinity
  for (const [i, value] of values.entries()) {
    if (value === null) continue
    const [min, max] = bounds(profile, i)
    if (value < min || value > max)
      return reject(
        'invalid_value',
        `${date}: ${fields[i].name} must be an integer in [${min}, ${max}] or null`,
      )
    if (profile === 'manufacturing' && i < 3) {
      if (value > previous)
        return reject('invalid_value', `${date}: expected produced >= inspected >= rejected`)
      previous = value
    }
  }
  tile.state = 'direct'
  table.rows[date] = values
  table.evidence[date] = values.map((v) => (v === null ? 'source_null' : 'value'))
}

export function unpackPairs(packet: Uint8Array, weighted = false): Pair[] {
  let pos = weighted ? 24 : 0
  function take(width: number) {
    let n = 0
    for (let i = 0; i < width; i++, pos++) n = n * 2 + ((packet[pos >> 3] >> (7 - (pos % 8))) & 1)
    return n
  }
  return Array.from({ length: 4 }, () =>
    weighted ? [(take(22) << 10) >> 10, take(9)] : [take(32) | 0, take(5)],
  )
}

function readBorder(table: Table, rgb: Uint32Array, body: number[], axis: Axis, index: number) {
  const month = axis === 'month'
  const center: Point = month ? [4160, 128 + 128 * index] : [64 + 128 * index, 1792]
  const border: Border = { axis, index, center, state: 'checked' }
  table.borders.push(border)
  const at = `${axis}/${index}`
  function reject(code: Exclude<Border['state'], 'checked'>, detail: string, pairs?: Pair[]) {
    border.state = code
    table.issues.push({ at, code, detail, ...(pairs && { pairs }) })
  }
  let packet
  try {
    packet = sample(rgb, center, medallion)
  } catch (error) {
    if (!(error instanceof Rejection)) throw error
    return reject('invalid_symbol', error.message)
  }
  if (!passes(packet, [...body, month ? 77 : 67, index]))
    return reject('bad_check', `failed local check at (${center.join(', ')})`)
  if (packet[18] & 15) return reject('invalid_control', 'nonzero alignment bits')
  const group = table.tiles.filter((t) => t.state !== 'padding' && t[axis] === index)
  const intact = group.every((t) => t.state === 'direct')
  const pairs = unpackPairs(packet)
  let mismatch = ''
  for (const [i, [sum, count]] of pairs.entries()) {
    const field = table.header.fields[i].name
    const [min, max] = bounds(table.header.profile, i)
    if (count > group.length || sum < min * count || sum > max * count)
      return reject('invalid_control', `${field} sum or count outside bounds`)
    if (intact) {
      const values = group.map((t) => table.rows[t.date][i]).filter((v: Value) => v !== null)
      if (values.length !== count || values.reduce((a, b) => a + b, 0) !== sum)
        mismatch ||= `${field} disagrees with intact cells`
    }
  }
  if (mismatch) return reject('control_mismatch', mismatch, pairs)
  table.controls[axis][index] = pairs
}

function readWeight(table: Table, rgb: Uint32Array, body: number[], month: number) {
  const at = 'weighted/' + month
  function reject(code: Exclude<Border['state'], 'checked'>, detail: string) {
    table.issues.push({ at, code, detail })
  }
  let packet
  try {
    packet = sample(rgb, [5056, 128 + 128 * month], medallion)
  } catch (e) {
    if (!(e instanceof Rejection)) throw e
    return reject('invalid_symbol', e.message)
  }
  if (!passes(packet, body)) return reject('bad_check', 'failed W1 check')
  if (packet[0] !== 87 || packet[1] !== 49 || packet[2] !== month || packet[18] & 15)
    return reject('invalid_control', 'invalid W1 tag, month or alignment')
  const pairs = unpackPairs(packet, true)
  const group = table.tiles.filter((t) => t.month === month && t.state !== 'padding')
  let mismatch = false
  for (const [i, [total, valid]] of pairs.entries()) {
    const [lo, hi] = bounds(table.header.profile, i)
    if (valid > (group.length * (group.length + 1)) / 2 || total < lo * valid || total > hi * valid)
      return reject('invalid_control', 'weighted pair outside bounds')
    if (group.every((t) => t.state === 'direct')) {
      let s = 0,
        c = 0
      for (const t of group) {
        const v = table.rows[t.date][i]
        if (v !== null) {
          s += v * t.day
          c += t.day
        }
      }
      if (s !== total || c !== valid) mismatch = true
    }
  }
  table.weighted![month] = pairs
  if (mismatch) reject('weighted_mismatch', 'weighted control disagrees with intact cells')
}

export function decode(pixels: Uint8ClampedArray): Table {
  if (pixels.length !== WIDTH * HEIGHT * 4) throw new Rejection('Incorrect pixel capacity.')
  const rgb = new Uint32Array(pixels.buffer, pixels.byteOffset, WIDTH * HEIGHT)
  const { header, body } = identify(rgb)
  const table: Table = {
    status: 'ok',
    header,
    rows: {},
    evidence: {},
    controls: { month: {}, day: {} },
    tiles: [],
    borders: [],
    issues: [],
  }
  for (let m = 1; m <= 12; m++) for (let d = 1; d <= 31; d++) readTile(table, rgb, body, m, d)
  for (let m = 1; m <= 12; m++) readBorder(table, rgb, body, 'month', m)
  for (let d = 1; d <= 31; d++) readBorder(table, rgb, body, 'day', d)
  if (header.protection === 'reinforced') {
    table.weighted = {}
    for (let m = 1; m <= 12; m++) readWeight(table, rgb, body, m)
  }
  if (table.issues.length) table.status = 'damaged'
  return table
}
