import { WIDTH } from './png.ts'
import { csv, toGrids } from './table.ts'
import type { Table, Tile, Value } from './table.ts'

export function $<T extends HTMLElement = HTMLElement>(selector: string) {
  return document.querySelector<T>(selector)!
}

const directions = ['North', 'East', 'South', 'West']
const monthNames = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const dayLabel = (t: Tile) => `${monthNames[t.month - 1]} ${t.day}`
const format = (v: Value, weather: boolean) =>
  v === null ? 'Null' : weather ? (v / 10).toFixed(1) : String(v)

export function download(text: string | Blob, name: string, mime: string, signal: AbortSignal) {
  const link = document.createElement('a')
  const url = URL.createObjectURL(new Blob([text], { type: mime }))
  link.download = name
  link.href = url
  link.click()
  function revoke() {
    URL.revokeObjectURL(url)
    signal.removeEventListener('abort', revoke)
  }
  signal.addEventListener('abort', revoke, { once: true })
  setTimeout(revoke, 1000)
}

function inspector(
  table: Table,
  pixels: Uint8ClampedArray<ArrayBuffer>,
  days: Tile[],
  names: string[],
  select: (tile: Tile) => void,
) {
  const image = new ImageData(pixels, WIDTH)
  const context = $<HTMLCanvasElement>('#tile canvas').getContext('2d')!
  const frame = $('#window'),
    tile = $('#tile'),
    outline = $('#outline')
  const group = $('#petals'),
    reading = $('#reading')
  const zoomButtons = document.querySelectorAll<HTMLButtonElement>('[data-zoom]')
  let current = days[0],
    petal = 0,
    zoom = 2
  if (table.header.profile === 'manufacturing') group.classList.add('factory')
  const buttons = names.map((name, i) => {
    const button = document.createElement('button')
    button.textContent = name
    button.setAttribute('aria-label', `${directions[i]} petal, ${name}`)
    button.onclick = () => {
      petal = i
      update()
    }
    group.append(button)
    return button
  })
  function update() {
    const ok = current.state === 'direct'
    group.hidden = outline.hidden = !ok
    buttons.forEach((b, i) => b.setAttribute('aria-pressed', String(i === petal)))
    zoomButtons.forEach((b) => b.setAttribute('aria-pressed', String(Number(b.dataset.zoom) === zoom)))
    tile.style.width = tile.style.height = `${128 * zoom}px`
    const [x, y] = current.center
    const [tx, ty] = current.tips[petal]
    const cx = 64 + (ok ? Math.sign(tx - x) * 32 : 0),
      cy = 64 + (ok ? Math.sign(ty - y) * 32 : 0)
    outline.style.left = `${cx * zoom}px`
    outline.style.top = `${cy * zoom}px`
    outline.style.width = `${(petal % 2 ? 46 : 28) * zoom}px`
    outline.style.height = `${(petal % 2 ? 28 : 46) * zoom}px`
    frame.scrollTo(
      Math.max(0, cx * zoom - frame.clientWidth / 2),
      Math.max(0, cy * zoom - frame.clientHeight / 2),
    )
    const label = document.createElement('strong')
    const detail = document.createElement('span')
    if (ok) {
      const v = table.rows[current.date][petal],
        code = current.codes![petal]
      const field = table.header.fields[petal]
      const value = v === null ? 'Source null' : `${format(v, field.scale === 1)} ${field.unit}`
      label.textContent = `${directions[petal]} · ${names[petal]} · ${value}`
      detail.textContent = `${code.toString(2).padStart(12, '0')}  ·  Code ${code}  ·  (${tx}, ${ty})`
    } else {
      label.textContent = current.state === 'erased' ? 'Erased day' : 'Damaged flower'
      detail.textContent = table.issues.find((i) => i.at === current.date)!.detail
    }
    reading.replaceChildren(label, detail)
  }
  zoomButtons.forEach(
    (b) =>
      (b.onclick = () => {
        zoom = Number(b.dataset.zoom)
        update()
      }),
  )
  return (t: Tile) => {
    current = t
    const n = days.indexOf(t),
      [x, y] = t.center
    for (const dir of [-1, 1]) {
      const button = $<HTMLButtonElement>(dir < 0 ? '#prev' : '#nextDay')
      button.disabled = !days[n + dir]
      button.onclick = () => select(days[n + dir])
    }
    $('#date').textContent = `${dayLabel(t)}, ${table.header.year}`
    $('#center').textContent = `Centre (${x}, ${y})`
    context.putImageData(image, 64 - x, 64 - y, x - 64, y - 64, 128, 128)
    update()
  }
}

export function show(
  table: Table,
  pixels: Uint8ClampedArray<ArrayBuffer>,
  signal: AbortSignal,
  onSelect: (t: Tile) => void,
) {
  // Release the large inspector buffer even if a detached control retains its handler.
  signal.addEventListener('abort', () => structuredClone(null, { transfer: [pixels.buffer] }), {
    once: true,
  })
  const { header: h, rows, issues, borders } = table
  const weather = h.profile === 'surat_weather'
  const days = table.tiles.filter((t) => t.state !== 'padding')
  const verified = Object.keys(rows).length
  const checked = borders.filter((b) => b.state === 'checked').length
  const names = weather
    ? ['24 h', '72 h', '168 h', 'ERA5']
    : ['Produced', 'Inspected', 'Rejected', 'Downtime']
  const title = weather
    ? 'Surat weather'
    : h.location === 'PLANT_A'
      ? 'Plant A'
      : h.location === 'PLANT_B'
        ? 'Plant B'
        : 'Manufacturing'
  $('#result h1').textContent = `${title} · ${h.year}`
  const origin = h.origin[0].toUpperCase() + h.origin.slice(1)
  const target = weather ? '21.17° N, 72.83° E · 09:00 UTC' : 'Local date · Same-day inspections'
  $('#subtitle').textContent =
    `${origin} · ${target} · Layout ${h.version} · ${h.protection === 'basic' ? 'Basic' : 'Reinforced W1'}`
  $('#credit').textContent =
    h.sources?.[0] === 'OPEN_METEO'
      ? 'Weather data by Open-Meteo.com · NOAA NCEP GFS and Copernicus C3S / ECMWF ERA5 reanalysis · Selected UTC hour, rounded and woven · CC BY 4.0 · creativecommons.org/licenses/by/4.0/'
      : `${origin} ${weather ? 'weather' : 'manufacturing'} · ${title} · ${h.year}`
  $('#units').textContent =
    (weather
      ? 'Temperatures in °C. Exports use integer tenths of °C.'
      : 'Counts in units, downtime in minutes. Rejections are a subset of inspections.') +
    ' Null means a missing source measurement. CSV leaves it blank.'
  const complete = !issues.length
  $('#checks').classList.toggle('warning', !complete)
  $('#checks').textContent =
    `${complete ? 'Complete' : 'Incomplete'} · ${verified}/${days.length} days verified · ${checked}/43 borders verified` +
    (table.weighted
      ? ` · ${Object.keys(table.weighted).length - issues.filter((i) => i.code === 'weighted_mismatch').length}/12 W1 checks passed`
      : '') +
    (complete ? '' : ` · ${days.length - verified} rows withheld from raw exports.`)
  if (!complete) {
    $('#issues').hidden = false
    for (const issue of issues) {
      const li = document.createElement('li')
      li.textContent = `${issue.at} · ${issue.code.replaceAll('_', ' ')} · ${issue.detail}`
      $('#issues ul').append(li)
    }
  }

  const stem = `zarisql-${h.profile}-${h.year}${complete ? '' : '-incomplete'}`
  for (const ext of ['csv', 'json']) {
    const b = $<HTMLButtonElement>('#' + ext)
    b.disabled = !verified && ext === 'csv'
    b.onclick = () =>
      ext === 'csv'
        ? download(csv(table), stem + '.csv', 'text/csv', signal)
        : download(
            JSON.stringify({ ...table, grids: toGrids(table) }),
            stem + '.json',
            'application/json',
            signal,
          )
  }

  const body = $('tbody')
  const entries = new Map<Tile, HTMLTableRowElement>()
  let selected = days[0]
  const inspect = inspector(table, pixels, days, names, select)
  function select(t: Tile) {
    const old = entries.get(selected)!
    old.removeAttribute('aria-current')
    selected = t
    const row = entries.get(t)!
    row.setAttribute('aria-current', 'date')
    const pane = $('.scroll')
    const offset = row.getBoundingClientRect().top - pane.getBoundingClientRect().top
    if (offset < $('.data thead').offsetHeight || offset + row.offsetHeight > pane.clientHeight)
      pane.scrollTop += offset - pane.clientHeight / 2
    inspect(t)
    onSelect(t)
  }
  for (const day of days) {
    const tr = document.createElement('tr')
    const date = document.createElement('th'),
      button = document.createElement('button')
    date.scope = 'row'
    button.textContent = dayLabel(day)
    button.onclick = () => select(day)
    date.append(button)
    tr.append(date)
    const row = rows[day.date]
    if (!row) {
      const gap = tr.insertCell()
      gap.colSpan = 4
      gap.textContent = day.state === 'erased' ? 'Erased' : 'Damaged'
      gap.className = 'gap'
    } else for (const v of row) tr.insertCell().textContent = format(v, weather)
    entries.set(day, tr)
    body.append(tr)
  }
  let column = 0,
    direction = 1
  const headings = ['Date', ...names].map((name, i) => {
    const th = document.createElement('th'),
      button = document.createElement('button')
    th.scope = 'col'
    if (i === 0) th.setAttribute('aria-sort', 'ascending')
    button.textContent = name
    button.onclick = () => {
      direction = column === i ? -direction : 1
      column = i
      headings.forEach((h) => h.removeAttribute('aria-sort'))
      th.setAttribute('aria-sort', direction === 1 ? 'ascending' : 'descending')
      const ordered = [...days].sort((a, b) => {
        const byDate = a.date.localeCompare(b.date)
        if (!i) return byDate * direction
        const x = rows[a.date]?.[i - 1],
          y = rows[b.date]?.[i - 1]
        if (x == null || y == null) return Number(x == null) - Number(y == null) || byDate
        return (x - y) * direction || byDate
      })
      body.replaceChildren(...ordered.map((t) => entries.get(t)!))
      $('.scroll').scrollTop = 0
    }
    th.append(button)
    $('thead tr').append(th)
    return th
  })
  select(selected)
  return select
}
