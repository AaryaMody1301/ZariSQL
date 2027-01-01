import { $, download } from '../view.ts'
import { WIDTH } from '../png.ts'
import type { Tile } from '../table.ts'
import { dates } from './templates.ts'
import { marginSQL } from './proof.ts'
import type { Answer, Panel, Row, Scalar } from './model.ts'

function element<K extends keyof HTMLElementTagNameMap>(tag: K, text: string) {
  const el = document.createElement(tag)
  el.textContent = text
  return el
}
const format = (v: Scalar) =>
  v === null ? 'NULL' : typeof v === 'number' ? String(Number(v.toFixed(6))) : String(v)

function grid(rows: Row[], choose?: (keys: string[]) => void) {
  const area = $('#results')
  if (!rows.length) {
    area.append(element('p', 'No matching rows.'))
    return
  }
  const names = Object.keys(rows[0]).filter((k) => !choose || k !== 'contributing')
  const box = element('div', '')
  box.className = 'grid'
  box.tabIndex = 0
  const table = element('table', '')
  const head = table.createTHead().insertRow()
  if (choose) head.append(element('th', 'Evidence'))
  for (const n of names) head.append(element('th', n))
  const body = table.createTBody()
  box.append(table)
  const bar = element('div', '')
  bar.className = 'actions'
  const prev = element('button', 'Previous rows'),
    next = element('button', 'Next rows'),
    page = element('span', '')
  bar.append(prev, page, next)
  area.append(box, bar)
  let start = 0
  function render() {
    body.replaceChildren()
    for (const row of rows.slice(start, start + 10)) {
      const tr = body.insertRow()
      if (choose) {
        const marks = dates(row)
        const b = element('button', marks.length === 1 ? 'Locate' : marks.length + ' dates')
        b.disabled = !marks.length
        b.onclick = () => {
          for (const t of body.rows) t.removeAttribute('aria-current')
          tr.setAttribute('aria-current', 'true')
          choose(marks)
        }
        tr.insertCell().append(b)
      }
      for (const name of names) tr.insertCell().textContent = format(row[name])
    }
    prev.disabled = start === 0
    next.disabled = start + 10 >= rows.length
    bar.hidden = rows.length <= 10
    page.textContent = `${start + 1}–${Math.min(start + 10, rows.length)} of ${rows.length}`
    box.scrollTop = 0
  }
  prev.onclick = () => {
    start -= 10
    render()
  }
  next.onclick = () => {
    start += 10
    render()
  }
  render()
}

function border(key: string) {
  const [axis, n] = key.split('/'),
    i = Number(n)
  return {
    key,
    x: axis === 'month' ? 4160 : axis === 'weighted' ? 5056 : 64 + 128 * i,
    y: axis === 'day' ? 1792 : 128 + 128 * i,
  }
}

function map(p: Panel, a: Answer, pixels: Uint8ClampedArray, select: (t: Tile) => void) {
  const groups = a.evidence.groups.map(border)
  const canvas = element('canvas', '')
  canvas.id = 'map'
  canvas.width = 1280
  canvas.height = 480
  canvas.setAttribute('aria-label', 'Current panel with evidence tiles and controls outlined.')
  $('#panelMap').replaceChildren(canvas)
  const ctx = canvas.getContext('2d')!
  const image = ctx.createImageData(1280, 480)
  const src = new Uint32Array(pixels.buffer, pixels.byteOffset, pixels.length / 4)
  const dst = new Uint32Array(image.data.buffer)
  for (let y = 0; y < 480; y++)
    for (let x = 0; x < 1280; x++) dst[y * 1280 + x] = src[(4 * y + 2) * WIDTH + 4 * x + 2]
  const picker = $<HTMLSelectElement>('#geoDay')
  const locate = $<HTMLButtonElement>('#locate')
  function mark(x: number, y: number, color: string) {
    ctx.strokeStyle = color
    ctx.lineWidth = 3
    ctx.strokeRect(x / 4 - 14, y / 4 - 14, 28, 28)
  }
  function choose(keys: string[]) {
    const days = p.days.filter((t) => keys.includes(t.date))
    picker.replaceChildren(...days.map((t) => new Option(t.date, t.date)))
    picker.disabled = locate.disabled = !days.length
    const current = () => days[picker.selectedIndex]
    function draw() {
      ctx.putImageData(image, 0, 0)
      ctx.fillStyle = 'rgba(5,9,40,.47)'
      ctx.fillRect(0, 0, 1280, 480)
      for (const t of days) mark(...t.center, '#81ffed')
      for (const b of groups) mark(b.x, b.y, '#ffce56')
      const t = current()
      $('#geometry').textContent =
        days.length +
        ' linked dates in mint · Selected day in white · ' +
        (groups.length
          ? 'Gold controls ' + groups.map((g) => g.key + ' (' + g.x + ', ' + g.y + ')').join(', ')
          : 'No supporting borders')
      $('#sourceProof').textContent = ''
      if (!t) return
      mark(...t.center, 'white')
      const info = a.evidence.fields.map((name) => {
        const i = p.names.indexOf(name),
          f = p.fields[i][p.days.indexOf(t)]
        const value = f.source_null
          ? 'source null'
          : typeof f.value === 'number' && f.state !== 'inconsistent'
            ? format(f.value / (p.weather ? 10 : 1)) + ' ' + p.table.header.fields[i].unit
            : t.state
        const proof = f.trace
          .map(([axis, n, ...res]) => axis + '/' + n + ' residual (' + res.join(', ') + ')')
          .join(' and ')
        return name + ' · ' + f.state + ' ' + value + (proof ? ' · ' + proof : '')
      })
      const [x, y] = t.center
      $('#sourceProof').textContent =
        `${t.date} · Centre (${x}, ${y}) · 128 × 128 pixels · ${info.join(' | ')}`
    }
    picker.onchange = draw
    locate.onclick = () => {
      select(current())
      $('#window').focus()
    }
    draw()
  }
  return choose
}

export function showResult(
  p: Panel,
  a: Answer,
  sql: string,
  engine: string,
  pixels: Uint8ClampedArray,
  select: (t: Tile) => void,
  signal: AbortSignal,
) {
  $('#sqlOutput').hidden = false
  $('#sqlStatus').textContent = a.status
  $('#sqlStatus').dataset.state = a.status
  const linked = a.status !== 'UNSUPPORTED' && (a.evidence.groups.length > 0 || a.evidence.dates.length > 0)
  $('#lineage').hidden = !linked
  const choose = linked ? map(p, a, pixels, select) : undefined
  const keys = a.evidence.contributing ?? a.evidence.dates
  choose?.(keys.length ? keys : a.evidence.dates)
  const result = a.result
  $('#results').replaceChildren()
  if (Array.isArray(result) && a.ranges) {
    $('#sqlValue').textContent = result.join(' to ') + ' ' + a.unit + ' · tight'
    grid(
      Object.entries(a.ranges).map(([date_key, [low, high]]) => ({ date_key, low, high })),
      choose,
    )
  } else if (Array.isArray(result)) {
    $('#sqlValue').textContent = result.length + ' rows' + (a.truncated ? ' · truncated at 400' : '')
    grid(result as Row[], choose)
  } else
    $('#sqlValue').textContent =
      result === null
        ? 'Withheld'
        : result === 'source_null'
          ? 'Source null'
          : format(result) + ' ' + a.unit
  $('#sqlReason').textContent = a.reason ?? ''
  $('#sqlScope').textContent = a.scope + ' · ' + a.unit
  $('#sqlMethod').textContent = a.method
  $('#sqlCounts').textContent = Object.entries(a.coverage)
    .map(([k, v]) => k.replaceAll('_', ' ') + ' ' + v)
    .join(' · ')
  if (a.denominator !== null) $('#sqlCounts').textContent += ' · denominator ' + a.denominator
  if (a.illustrations) {
    $('#results').append(
      element('strong', 'Illustrations only · °C in date order · ' + a.evidence.dates.join(', ')),
    )
    grid(a.illustrations)
  }
  $('#sqlProof').replaceChildren(...[...(a.arithmetic ?? []), ...a.assumptions].map((s) => element('p', s)))
  const save = $<HTMLButtonElement>('#saveSQL')
  save.disabled = false
  save.onclick = () => {
    const tiles = p.days.flatMap((t, j) =>
      a.evidence.dates.includes(t.date)
        ? [
            {
              date_key: t.date,
              center: t.center,
              readings: a.evidence.fields.map((field) => ({
                field,
                ...p.fields[p.names.indexOf(field)][j],
              })),
            },
          ]
        : [],
    )
    const groups = a.evidence.groups.map((key) => {
      const [axis, n] = key.split('/')
      const controls = axis === 'weighted' ? p.table.weighted : p.table.controls[axis as 'month' | 'day']
      const pairs = controls?.[Number(n)] ?? p.table.issues.find((issue) => issue.at === key)?.pairs
      return { ...border(key), pairs }
    })
    const data = JSON.stringify({
      engine,
      sql,
      marginSQL,
      header: p.table.header,
      answer: a,
      tiles,
      groups,
    })
    if (new Blob([data]).size > 1048576) {
      $('#queryState').textContent = 'Export exceeds 1 MiB. Narrow the result.'
      return
    }
    download(data, 'zarisql-query.json', 'application/json', signal)
  }
}
