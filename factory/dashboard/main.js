import { fetchText, loadJobs } from './load.js'
import { $, esc, render } from './board.js'
import { openJobId, refreshDrawer } from './drawer.js'

const POLL_MS = 2000

export let jobs = []

async function poll() {
  const status = $('status')
  try {
    jobs = await loadJobs()
    await showRepo()
    await render()
    if (openJobId) await refreshDrawer()
    status.className = 'status'
    status.innerHTML = `<span class="dot"></span>jobs/ · ${new Date().toLocaleTimeString()}`
  } catch (err) {
    status.className = 'status error'
    status.innerHTML = `<span class="dot"></span>${esc(err.message)}`
  }
}

// config.json `name` wins; else the owner/name in a job's issue_url (the examples have none).
async function showRepo() {
  let name = ''
  try { name = String(JSON.parse(await fetchText('config.json')).name || '').trim() } catch {}
  const m = jobs.map((j) => /^https:\/\/[^/]+\/([^/]+\/[^/]+)\/issues\//.exec(j.issue_url || ''))
    .find(Boolean)
  $('repo').textContent = name || (m ? m[1] : '')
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
setInterval(poll, POLL_MS)
