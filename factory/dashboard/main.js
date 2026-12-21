import { fetchText } from './load.js'
import { $, esc, render } from './board.js'
import { openJobId, refreshDrawer } from './drawer.js'

const POLL_MS = 2000

export let jobs = []

// One board.json per poll; the next poll starts POLL_MS after this one ends, so two never overlap.
async function poll() {
  const status = $('status')
  try {
    const board = JSON.parse(await fetchText('board.json'))
    jobs = board.jobs
    $('repo').textContent = board.repo
    render(board)
    if (openJobId) await refreshDrawer()
    if (board.problems.length) {
      status.className = 'status error'
      status.innerHTML = `<span class="dot"></span>${board.problems.map((p) => esc(p)).join(' · ')}`
    } else {
      status.className = 'status'
      status.innerHTML = `<span class="dot"></span>jobs/ · ${new Date().toLocaleTimeString()}`
    }
  } catch (err) {
    status.className = 'status error'
    status.innerHTML = `<span class="dot"></span>${esc(err.message)}`
  } finally {
    setTimeout(poll, POLL_MS)
  }
}

// installed.json `version` as recorded, or '' when the record is not a usable object with a string version.
function versionOf(text) {
  let rec
  try { rec = JSON.parse(text) } catch { return '' }
  if (typeof rec !== 'object' || rec === null || Array.isArray(rec)) return ''
  return typeof rec.version === 'string' && rec.version !== '' ? rec.version : ''
}

async function showVersion() {
  try { $('version').textContent = versionOf(await fetchText('installed.json')) } catch {}
}

poll()
showVersion().catch(() => {})
