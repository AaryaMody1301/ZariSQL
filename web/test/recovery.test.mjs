import assert from 'node:assert/strict'
import test from 'node:test'
import { readFileSync } from 'node:fs'
import { solve, solveFields } from '../src/solve.ts'
import { bounds } from '../src/table.ts'
import { unpackPairs } from '../src/reader.ts'

const vectors = (name) => JSON.parse(readFileSync('../tests/vectors/' + name + '.json'))
const expected = vectors('expected')
test('normative Python findings, evidence and coordinate order', () => {
  for (const [key, grid] of Object.entries(vectors('inputs').cases)) {
    for (const order of [
      grid,
      { ...grid, cells: grid.cells.toReversed(), controls: grid.controls.toReversed() },
    ]) {
      assert.deepEqual(
        solve(order).map((f) => expected.columns.map((k) => f[k])),
        expected.cases[key],
      )
    }
  }
})

const domain = { name: 'x', minimum: -1, maximum: 1, scale: 0 }
const pair = (s, c, w, v) => ({
  domain,
  version: 'W1',
  cells: [
    [0, 1, 'erased'],
    [0, 3, 'erased'],
  ],
  controls: [['row', 0, s, c]],
  weighted: [['row', 0, w, v]],
})
test('independent enumeration of all small pair inputs including impossible counts and nonintegral splits', () => {
  const options = [null, -1, 0, 1],
    solutions = new Map()
  for (const a of options)
    for (const b of options) {
      const key = [
        Number(a) + Number(b),
        Number(a !== null) + Number(b !== null),
        Number(a) + 3 * Number(b),
        Number(a !== null) + 3 * Number(b !== null),
      ].join()
      assert.ok(!solutions.has(key))
      solutions.set(key, [a, b])
    }
  for (let s = -3; s <= 3; s++)
    for (let n = 0; n <= 3; n++)
      for (let w = -5; w <= 5; w++)
        for (let v = 0; v <= 5; v++) {
          const truth = solutions.get([s, n, w, v].join()),
            got = solve(pair(s, n, w, v))
          if (truth)
            assert.deepEqual(
              got.map((f) => [f.state, f.value, f.source_null]),
              truth.map((x) => ['recovered', x, x === null]),
            )
          else assert.ok(got.every((f) => f.state === 'inconsistent'))
        }
})
test('disconnected groups, sparse validity, safe widths and factory veto', () => {
  const single = (n) => ({
    domain: { ...domain, minimum: 0, maximum: 4094 },
    version: 'basic',
    cells: [[1, 1, 'erased']],
    controls: [['row', 1, n, 1]],
  })
  assert.deepEqual(
    solve({
      ...single(0),
      cells: [
        [1, 1, 'erased'],
        [2, 2, 'erased'],
      ],
    }).map((f) => f.state),
    ['recovered', 'unresolved'],
  )
  assert.throws(() =>
    solve({
      ...single(0),
      cells: [
        [1, 1, 0],
        [1, 1, 1],
      ],
    }),
  )
  assert.ok(
    solve({ ...pair(0, 2, 0, 5), cells: [1, 3, 5].map((n) => [0, n, 'erased']) }).every(
      (f) => f.state === 'inconsistent',
    ),
  )
  assert.ok(solveFields([1, 2, 0, 1].map(single), true).every((field) => field[0].state === 'inconsistent'))
  assert.equal(solveFields([single(0)], false, { 2: [[0, 0]] })[0][0].value, 0)
  const day = single(1)
  day.controls = [['column', 1, 1, 1]]
  assert.equal(solveFields([day], false, { 1: [[0, 1]] })[0][0].state, 'inconsistent')
  const maximum = {
    ...single(0),
    version: 'W1',
    cells: Array.from({ length: 31 }, (_, i) => [1, i + 1, i < 29 ? 4094 : 'erased']),
    controls: [['row', 1, 126914, 31]],
    weighted: [['row', 1, 2030624, 496]],
  }
  assert.deepEqual(
    solve(maximum)
      .slice(-2)
      .map((f) => f.value),
    [4094, 4094],
  )
  const packet = Buffer.alloc(19)
  packet.writeUInt32BE(2030624 * 1024 + 496 * 2, 3)
  assert.deepEqual(unpackPairs(packet, true)[0], [2030624, 496])
})

test('all 1462 individual dates and 48 months, including leap February and nulls', () => {
  let trials = 0
  for (const profile of ['surat_weather', 'manufacturing'])
    for (const year of [2024, 2025]) {
      const data = readFileSync(`../data/synthetic_${profile}_${year}.csv`, 'utf8')
        .trim()
        .split(/\r?\n/)
        .slice(1)
        .map((s) => s.split(','))
      const originals = Array.from({ length: 4 }, (_, i) => {
        const cells = data.map(([d, ...values]) => [
          ...d.split('-').slice(1).map(Number),
          values[i] === '' ? null : Number(values[i]),
        ])
        const controls = []
        for (const [axis, n] of [
          ['row', 12],
          ['column', 31],
        ])
          for (let j = 1; j <= n; j++) {
            const known = cells.filter((c) => c[axis === 'row' ? 0 : 1] === j && c[2] !== null)
            controls.push([axis, j, known.reduce((s, c) => s + c[2], 0), known.length])
          }
        const [minimum, maximum] = bounds(profile, i)
        return { domain: { ...domain, minimum, maximum }, version: 'basic', cells, controls }
      })
      for (let i = -12; i < data.length; i++) {
        const hidden = (m, j) => (i < 0 ? m === -i : j === i)
        const masked = originals.map((g) => ({
          ...g,
          cells: g.cells.map(([m, d, v], j) => [m, d, hidden(m, j) ? 'erased' : v]),
        }))
        const results = solveFields(masked, profile === 'manufacturing')
        for (const [k, field] of results.entries())
          for (const [j, f] of field.entries()) {
            assert.equal(f.state, hidden(f.row, j) ? 'recovered' : 'direct')
            assert.equal(f.value, originals[k].cells[j][2])
          }
        trials++
      }
    }
  assert.equal(trials, 1510)
})
