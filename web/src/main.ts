import { workspace } from './sql/workspace.ts'
import { lab, type History } from './lab.ts'
import './style.css'
import type { Tile } from './table.ts'
import Decoder from './worker.ts?worker&inline'
import surat from '../../artwork/phase02/surat-2025.png?url'
import plant from '../../artwork/phase02/plant-a-2025.png?url'
import { MAX_BYTES } from './png.ts'
import { show, $ } from './view.ts'

const file = $<HTMLInputElement>('#file')
const landing = $('#landing'),
  result = $('#result'),
  busy = $('#busy')
const error = $('#error'),
  live = $('#live'),
  drop = $('#drop')
let current: AbortController | undefined

function clear() {
  current?.abort()
  current = undefined
  result.replaceChildren()
  result.hidden = busy.hidden = error.hidden = true
  landing.hidden = false
  error.textContent = live.textContent = file.value = ''
  drop.classList.remove('over')
}

function reset() {
  clear()
  live.textContent = 'Panel cleared.'
  $('#pick').focus()
}

async function openPanel(input: Blob | string, history?: History) {
  clear()
  const session = new AbortController()
  current = session
  const { signal } = session
  const fail = (message: string) => {
    if (signal.aborted) return
    clear()
    error.hidden = false
    error.textContent = message
    $('#pick').focus()
  }
  landing.hidden = true
  busy.hidden = false
  live.textContent = 'Reading the panel.'
  $('#cancel').focus()
  try {
    let blob: Blob
    if (typeof input === 'string') {
      // Only these same-origin, build-time sample paths can reach fetch.
      const response = await fetch(input, { signal, redirect: 'error', credentials: 'omit' })
      if (!response.ok || Number(response.headers.get('content-length')) > MAX_BYTES)
        return fail('Sample unavailable. Choose a local original instead.')
      blob = await response.blob()
    } else blob = input
    if (signal.aborted) return
    if (blob.size > MAX_BYTES) return fail('This file exceeds the 32 MiB limit.')
    const worker = new Decoder()
    const stop = () => {
      worker.onmessage = worker.onerror = null
      worker.terminate()
      signal.removeEventListener('abort', stop)
    }
    signal.addEventListener('abort', stop)
    worker.onerror = () => fail('The local reader stopped. Try a current browser with workers enabled.')
    worker.onmessage = ({ data }) => {
      stop()
      if (signal.aborted) return
      if (data.error) return fail(data.error)
      result.hidden = false
      busy.hidden = true
      result.replaceChildren($<HTMLTemplateElement>('#report').content.cloneNode(true))
      $('#replace').onclick = () => file.click()
      $('#clear').onclick = reset
      let update: ((tile: Tile) => void) | undefined
      const select = show(data.table, data.pixels, signal, (tile) => update?.(tile))
      update = lab(
        data.table,
        blob,
        data.pixels,
        data.findings,
        signal,
        history ?? { original: blob, steps: [], applied: false, sample: typeof input === 'string' },
        openPanel,
        select,
      )
      workspace(data.table, data.findings, data.pixels, select, signal)
      $(history ? '#outcome' : '#result h1').focus()
      live.textContent = $('#checks').textContent
    }
    // Drop the filename and type. Only bytes enter the reader.
    worker.postMessage(blob.slice())
  } catch {
    fail(
      typeof input === 'string'
        ? 'Sample unavailable. Choose a local original instead.'
        : 'Unable to start the local reader. Try a current browser.',
    )
  }
}

$('#guide').onclick = () => $<HTMLDialogElement>('dialog').showModal()
$('#pick').onclick = () => file.click()
$('#surat').onclick = () => openPanel(surat)
$('#factory').onclick = () => openPanel(plant)
for (const mode of ['basic', 'reinforced'])
  $('#' + mode).onclick = () => openPanel(import.meta.env.BASE_URL + 'lab/' + mode + '.png')
$('#cancel').onclick = reset
file.onchange = () => {
  const next = file.files?.[0]
  if (next) openPanel(next)
}
document.addEventListener('dragover', (event) => {
  event.preventDefault()
  drop.classList.add('over')
})
document.addEventListener('dragleave', (event) => {
  if (!event.relatedTarget) drop.classList.remove('over')
})
document.addEventListener('drop', (event) => {
  event.preventDefault()
  const files = event.dataTransfer?.files
  if (files?.length === 1) openPanel(files[0])
  else {
    clear()
    error.hidden = false
    error.textContent = 'Drop one local PNG at a time.'
  }
})
