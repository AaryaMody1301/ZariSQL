import test from 'node:test'
import assert from 'node:assert/strict'
import { enumerate, interval, ordered, contradiction } from '../src/sql/proof.ts'
import { solveFields } from '../src/solve.ts'
import { panel } from '../src/sql/model.ts'

test('a contradictory surviving W1 control links to its actual border even without a month sum', () => {
  const weighted = { 7: Array(4).fill([0, 1]) }
  const table = {
    header: { profile: 'surat_weather' },
    controls: { month: {}, day: {} },
    weighted,
    issues: [],
    tiles: [
      { month: 7, day: 1, date: '2025-07-01', state: 'direct' },
      { month: 7, day: 2, date: '2025-07-02', state: 'erased' },
    ],
  }
  const grid = {
    version: 'W1',
    domain: { name: 'temperature', scale: 1, minimum: -1000, maximum: 1000 },
    cells: [
      [7, 1, 300],
      [7, 2, 'erased'],
    ],
    controls: [],
  }
  const fields = solveFields(Array(4).fill(grid), false, weighted)
  const answer = contradiction(panel(table, fields), [])
  assert.equal(answer.status, 'INVALID')
  assert.deepEqual(answer.evidence.groups, ['weighted/7'])
})

function margins([a, b, c, d]) {
  return [a + b, c + d, a + c, b + d]
}
test('tight bounds for all four positions against an independent four-loop oracle', () => {
  const truth = new Map()
  for (let a = -2; a <= 2; a++)
    for (let b = -2; b <= 2; b++)
      for (let c = -2; c <= 2; c++)
        for (let d = -2; d <= 2; d++) {
          const values = [a, b, c, d],
            key = margins(values).join()
          if (!truth.has(key)) truth.set(key, [])
          truth.get(key).push(values)
        }
  for (const [key, solutions] of truth) {
    const { ranges, feasible, examples } = enumerate(key.split(',').map(Number), -2, 2, 1)
    assert.equal(feasible, solutions.length)
    for (let i = 0; i < 4; i++) {
      const values = solutions.map((v) => v[i])
      assert.deepEqual(ranges[i], [Math.min(...values), Math.max(...values)])
    }
    for (const hit of [true, false])
      assert.equal(
        examples.get(hit)?.count ?? 0,
        solutions.filter((v) => Math.max(...v) >= 1 === hit).length,
      )
  }
  assert.throws(() => interval([1, 1, 1, 0], 0, 1))
  assert.throws(() => interval([2, -2, 2, -2], -1, 1))
  const trial = enumerate([640, 640, 640, 640], -1000, 1000, 340)
  assert.deepEqual(trial.ranges, Array(4).fill([-360, 1000]))
  assert.equal(trial.feasible, 1361)
  assert.deepEqual([trial.examples.get(true).count, trial.examples.get(false).count], [1322, 39])
})
test('individually feasible margins can violate factory order', () => {
  const counts = [
    [4094, 8188, 4094, 8188],
    [4094, 8188, 4094, 8188],
    [4094, 0, 4094, 0],
  ]
  assert.throws(() => ordered(counts))
  const names = ['made', 'tested', 'failed', 'minutes']
  const days = [
    { month: 1, day: 1 },
    { month: 1, day: 2 },
    { month: 2, day: 1 },
    { month: 2, day: 2 },
  ]
  const fields = names.map(() => days.map(() => ({ state: 'unresolved' })))
  const groups = counts.flatMap((list, i) =>
    list.map((residual, j) => ({
      field: names[i],
      axis: j < 2 ? 'month' : 'day',
      idx: (j % 2) + 1,
      residual,
      numeric_left: 2,
      gaps: 2,
    })),
  )
  assert.equal(contradiction({ names, days, fields, weather: false }, groups).status, 'INVALID')
})
