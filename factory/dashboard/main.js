import { fetchText } from './load.js'
import { $, esc, render, currency, setCurrency, hasRate } from './board.js'
import { openJobId, refreshDrawer } from './drawer.js'

const POLL_MS = 2000
// The server serves this same page at /archived-jobs, the archive view.
const ARCHIVE = location.pathname === '/archived-jobs'
if (ARCHIVE) document.title = 'Archive · Software Factory'
const CURRENCY_KEY = 'factory-currency'

export let jobs = []
// The last failed archive or unarchive request's message, kept on the status line until the next request starts.
let actError = null
// The latest board.json, so the currency toggle redraws without waiting for the next poll.
let lastBoard = null

function showError(text) {
  const status = $('status')
  status.className = 'status error'
  status.innerHTML = `<span class="dot"></span>${esc(text)}`
  // Screen readers announce each write here, so an error that stays on screen is written once.
  if ($('announce').textContent !== text) $('announce').textContent = text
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
    lastBoard = board
    $('repo').textContent = board.repo
    viewSwitch(board)
    render(board, ARCHIVE)
    currencyButton()
    if (openJobId) await refreshDrawer()
    if (actError !== null) {
      showError(actError)
    } else if (board.problems.length) {
      showError(board.problems.join(' · '))
    } else {
      status.className = 'status'
      status.innerHTML = `<span class="dot"></span>jobs/ · ${new Date().toLocaleTimeString()}`
      $('announce').textContent = ''
    }
  } catch (err) {
    showError(err.message)
  } finally {
    setTimeout(poll, POLL_MS)
  }
}

// The stored currency, or null when there is none or storage is blocked.
function storedCurrency() {
  try {
    const value = localStorage.getItem(CURRENCY_KEY)
    return value === 'eur' || value === 'usd' ? value : null
  } catch {
    return null
  }
}

// The toggle shows the currency on screen and is named for the one it switches to. Hidden with no rate.
function currencyButton() {
  const button = $('currency-toggle')
  const eur = currency === 'eur'
  const text = eur ? 'Switch to dollars' : 'Switch to euro'
  button.hidden = !hasRate()
  button.textContent = eur ? '€' : '$'
  button.setAttribute('aria-label', text)
  button.title = text
}

setCurrency(storedCurrency() || 'eur')
$('currency-toggle').addEventListener('click', () => {
  setCurrency(currency === 'eur' ? 'usd' : 'eur')
  try {
    localStorage.setItem(CURRENCY_KEY, currency)
  } catch {
    // Blocked storage: the choice lasts until the page reloads.
  }
  currencyButton()
  if (lastBoard) render(lastBoard, ARCHIVE)
  if (openJobId) refreshDrawer()
})

// POSTs archive/<id> or unarchive/<id>. A 2xx answer waits for the next poll to redraw; any other shows its error.
// The status line drops an earlier request's error as soon as this one starts.
async function act(kind, id) {
  actError = null
  const status = $('status')
  status.className = 'status'
  status.innerHTML = `<span class="dot"></span>${esc(kind)} ${esc(id)}…`
  $('announce').textContent = ''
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
