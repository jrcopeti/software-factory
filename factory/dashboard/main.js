import { fetchText } from './load.js'
import { $, esc, render } from './board.js'
import { openJobId, refreshDrawer } from './drawer.js'

const POLL_MS = 2000
// The server serves this same page at /archived-jobs, the archive view.
const ARCHIVE = location.pathname === '/archived-jobs'

export let jobs = []
// The last failed archive or unarchive request's message, kept on the status line until the next request starts.
let actError = null

function showError(text) {
  const status = $('status')
  status.className = 'status error'
  status.innerHTML = `<span class="dot"></span>${esc(text)}`
}

// The view switch: the archived count on the Archive link, and the view on screen marked current.
function viewSwitch(board) {
  $('view-archive').querySelector('.count').textContent = board.archived
  $(ARCHIVE ? 'view-archive' : 'view-board').setAttribute('aria-current', 'page')
}

// One board.json per poll; the next poll starts POLL_MS after this one ends, so two never overlap.
async function poll() {
  const status = $('status')
  try {
    const board = JSON.parse(await fetchText(ARCHIVE ? 'board.json?view=archive' : 'board.json'))
    jobs = board.jobs
    $('repo').textContent = board.repo
    viewSwitch(board)
    render(board, ARCHIVE)
    if (openJobId) await refreshDrawer()
    if (actError !== null) {
      showError(actError)
    } else if (board.problems.length) {
      showError(board.problems.join(' · '))
    } else {
      status.className = 'status'
      status.innerHTML = `<span class="dot"></span>jobs/ · ${new Date().toLocaleTimeString()}`
    }
  } catch (err) {
    showError(err.message)
  } finally {
    setTimeout(poll, POLL_MS)
  }
}

// POSTs archive/<id> or unarchive/<id>. A 2xx answer waits for the next poll to redraw; any other shows its error.
// The status line drops an earlier request's error as soon as this one starts.
async function act(kind, id) {
  actError = null
  const status = $('status')
  status.className = 'status'
  status.innerHTML = `<span class="dot"></span>${esc(kind)} ${esc(id)}…`
  try {
    const res = await fetch(`${kind}/${encodeURIComponent(id)}`, { method: 'POST' })
    if (res.ok) return
    const body = await res.json().catch(() => null)
    actError = typeof body?.error === 'string' && body.error ? body.error : `HTTP ${res.status}`
  } catch (err) {
    actError = err.message
  }
  showError(actError)
}

// A button fires click on Enter and Space too, so this one listener serves the mouse and the keyboard.
document.addEventListener('click', (e) => {
  const button = e.target.closest('[data-job] button[data-act]')
  if (button) act(button.dataset.act, button.closest('[data-job]').dataset.job)
})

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
