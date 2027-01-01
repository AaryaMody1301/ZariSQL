import { $ } from '../view.ts'
import type { Table, Tile } from '../table.ts'
import type { Finding } from '../solve.ts'
import { panel, type Selection } from './model.ts'
import { Database, timeoutMs } from './database.ts'
import { common, rectangle, factory, explore, statement, execute } from './templates.ts'
import { showResult } from './results.ts'
import { axes } from './proof.ts'

export function workspace(
  table: Table,
  fields: Finding[][],
  pixels: Uint8ClampedArray,
  select: (t: Tile) => void,
  signal: AbortSignal,
) {
  const p = panel(table, fields)
  const preset = $<HTMLSelectElement>('#preset'),
    axis = $<HTMLSelectElement>('#sqlAxis'),
    field = $<HTMLSelectElement>('#sqlField')
  const day = $<HTMLInputElement>('#sqlDate')
  const editor = $<HTMLTextAreaElement>('#statement')
  const run = $<HTMLButtonElement>('#runSQL'),
    cancel = $<HTMLButtonElement>('#stopSQL'),
    reset = $<HTMLButtonElement>('#resetSQL')
  const save = $<HTMLButtonElement>('#saveSQL')
  const message = $('#queryState')
  const available = explore(p.weather)
  function group(title: string, entries: Record<string, string>) {
    const opt = document.createElement('optgroup')
    opt.label = title
    for (const [key, name] of Object.entries(entries)) opt.append(new Option(name, key))
    preset.append(opt)
  }
  group('Checked questions', common)
  group(p.weather ? 'Rectangle proof' : 'Factory KPI', p.weather ? rectangle : factory)
  group('Available rows only', available)
  const complete = p.available === p.days.length && !p.conflict
  const custom = new Option('Custom SELECT · unlinked', 'custom')
  custom.disabled = !complete
  preset.append(custom)
  const banner = $('#sqlCoverage')
  banner.classList.toggle('limited', !complete)
  banner.textContent =
    `${p.available}/${p.days.length} dates available · ${p.direct} direct · ${p.available - p.direct} recovered · ${p.days.length - p.available} withheld. ` +
    (p.conflict
      ? 'Contradiction detected. Numeric answers are blocked.'
      : !complete
        ? 'Custom SQL disabled. Available-row queries exclude unresolved dates.'
        : 'Source nulls remain NULL. Custom projections have no certified lineage.')
  $('#sqlColumns').textContent =
    'date_key DATE · ' +
    p.names.join(', ') +
    ' · ' +
    (p.weather ? 'DECIMAL(5,1) °C' : 'INTEGER units and minutes')
  $('#storage').textContent =
    'Amounts and sums use ' +
    (p.weather ? 'integer tenths of °C' : 'integer units or minutes') +
    '. W1 weights include the day number. Coordinates are native pixels.'
  $('#horizonSchema').hidden = !p.weather
  field.replaceChildren(...p.names.map((name, i) => new Option(name, String(i))))
  day.min = p.days[0].date
  day.max = p.days.at(-1)!.date
  const holes = p.days.filter((t) => t.state === 'erased')
  const start =
    p.weather &&
    axes(holes).length &&
    holes.every((t) => fields[0][p.days.indexOf(t)].state === 'unresolved')
      ? 'mean'
      : p.weather
        ? 'reading'
        : 'rate'
  function target() {
    return p.days.find((t) => t.date === day.value)
  }
  function selection(): Selection {
    return {
      id: preset.value,
      index: field.selectedIndex,
      axis: axis.value === 'day' ? 'day' : 'month',
      day: target() ?? p.days[0],
    }
  }
  let database: Database | undefined,
    timer = 0
  function disabled(busy: boolean) {
    for (const input of [preset, day, field, axis, run, editor]) input.disabled = busy
    cancel.disabled = !busy
  }
  function clear() {
    $('#sqlOutput').hidden = true
    $('#results').replaceChildren()
    $('#panelMap').replaceChildren()
    save.disabled = true
    save.onclick = null
    message.textContent = 'Ready to run locally.'
  }
  function dispose() {
    clearTimeout(timer)
    database?.dispose()
    database = undefined
  }
  function stop(reason: string) {
    dispose()
    disabled(false)
    clear()
    message.textContent = reason
  }
  function configure() {
    clear()
    const s = selection(),
      id = s.id
    const editable = id === 'custom'
    const needsDay = id in common || id in factory || id === 'exceptions'
    day.parentElement!.hidden = !needsDay
    field.parentElement!.hidden = !(id in common || id in rectangle)
    axis.parentElement!.hidden = !(id in common && id !== 'reading')
    editor.readOnly = !editable
    editor.value = statement(p, s)
    $('#sqlHint').textContent = editable
      ? 'Exploratory only. One ASCII SELECT from one listed view, up to 4,096 characters. No joins, scripts or external access. Limit 400 rows, 24 columns and 256 KiB.'
      : id in available
        ? 'Available rows only. Unresolved dates are excluded. No claim about missing readings.'
        : id in rectangle
          ? 'The four erased tiles define the rectangle. The solver checks both margins after SQL reads the residuals.'
          : 'Checked template. Surviving controls and contradictions are checked before reporting a value.'
  }
  function defaults() {
    preset.value = start
    axis.value = 'month'
    field.selectedIndex = 0
    day.value = holes[0]?.date ?? (p.weather ? $<HTMLInputElement>('#target').value : p.days[0].date)
    configure()
  }
  signal.addEventListener('abort', dispose, { once: true })
  for (const input of [preset, field, day, axis]) input.onchange = configure
  editor.oninput = clear
  reset.onclick = () => {
    stop('Reset')
    defaults()
    message.textContent = 'SQL reset. Database discarded.'
  }
  cancel.onclick = () => stop('Query cancelled. Database discarded.')
  run.onclick = async () => {
    if (!day.parentElement!.hidden && (!day.reportValidity() || !target())) return
    const s = selection()
    const sql = s.id === 'custom' ? editor.value : statement(p, s)
    clear()
    disabled(true)
    const cold = !database
    const active = (database ??= new Database())
    const timeout = () => stop('Time limit reached. Database discarded.')
    try {
      if (cold) {
        message.textContent = 'Loading local DuckDB and this panel…'
        timer = window.setTimeout(timeout, 45000)
        await active.start(p)
        if (active !== database) return
        clearTimeout(timer)
      }
      message.textContent = 'Running in DuckDB ' + active.version + '…'
      timer = window.setTimeout(timeout, timeoutMs)
      const answer = await execute(active, p, s, sql)
      if (active !== database) return
      showResult(p, answer, sql, active.version, pixels, select, signal)
      message.textContent = 'DuckDB ' + active.version + ' · ' + answer.status + ' · Local memory only'
    } catch (e) {
      if (active !== database) return
      clear()
      message.textContent =
        'Query unavailable · ' + (e instanceof Error ? e.message.slice(0, 400) : 'Local database error')
      if (cold) dispose()
    } finally {
      if (active === database || (!database && !signal.aborted)) {
        clearTimeout(timer)
        disabled(false)
      }
    }
  }
  defaults()
  message.textContent = 'The database starts on the first run. Queries stay on this device.'
}
