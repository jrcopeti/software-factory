import { fetchText, prState, tours, findTour } from './load.js'
import { $, esc, elapsed, link, links, mergeTone } from './board.js'
import { markdown } from './markdown.js'
import { jobs } from './main.js'

export let openJobId = null
let openPath = null
let openText = null
let openTone = null
// The job whose files the drawer shows, so a 404 can tell a job that went away from one never drawn.
let drawnJobId = null
// Bumped by each refresh and by closing the drawer, so only the latest refresh may draw.
let generation = 0

// The last merge chip per job, so a poll tick redraws it instead of blinking it away.
const drawerChips = new Map()

function drawerLinks(job) {
  const tour = tours.get(job.id)
  return links(job) + (tour ? link(tour, 'PR tour') : '') + (drawerChips.get(job.id) || '')
}

function drawHeader(card) {
  $('d-num').textContent = `${card.id} · ${card.stage}${card.rounds.length ? ` · round ${card.rounds.length}` : ''} · $${Number(card.cost).toFixed(2)} · ${elapsed(card)}`
  $('d-times').textContent = `Started ${new Date(card.started).toLocaleString()}${card.ended ? ` · Ended ${new Date(card.ended).toLocaleString()}` : ''}`
  $('d-title').textContent = card.title
  $('d-links').innerHTML = drawerLinks(card)
}

export async function refreshDrawer() {
  const gen = ++generation
  // False once a newer refresh started or the drawer closed: this one then draws and reports nothing.
  const current = () => gen === generation
  const id = openJobId
  const asked = openPath
  // The board's entry names the PR, so its state is asked for before the file list is awaited.
  const job = jobs.find((j) => j.id === id) || {}
  if (job.id) findTour(job).then(() => {
    if (openJobId === job.id) $('d-links').innerHTML = drawerLinks(job)
  })
  if (job.pr) prState(job.pr).then((state) => {
    const merge = mergeTone(state)
    const chip = merge === 'good' ? '<span class="chip PASS">Merge</span>' : merge === 'bad' ? '<span class="chip bad">Conflict</span>' : ''
    drawerChips.set(job.id, chip)
    if (openJobId === job.id) $('d-links').innerHTML = drawerLinks(job)
  })

  try {
    const res = await fetch(`job/${encodeURIComponent(id)}.json`, { cache: 'no-store' })
    if (!current()) return
    // A drawn job whose folder is gone stays as it was, as when a job leaves the board.
    if (res.status === 404 && drawnJobId === id) return
    if (!res.ok) throw new Error(`job/${id}.json: HTTP ${res.status}`)
    const { card, files } = await res.json()
    if (!current()) return
    const base = `jobs/${id}/`
    const open = files.find((f) => f.path === asked) || files[0] || null
    const text = open ? await fetchText(base + open.path) : null
    if (!current()) return
    openPath = open?.path ?? null

    if (card) drawHeader(card)

    drawnJobId = id
    let group = null
    $('d-files').innerHTML = files.map((f) => {
      const head = f.group !== group ? `<div class="group">${esc(f.group)}</div>` : ''
      group = f.group
      const round = f.path.match(/^round-(\d+)\//)
      const name = round
        ? `<span class="rn">R${round[1]} </span>${esc(f.path.split('/')[1].replace(/^review-|\.md$/g, ''))}`
        : esc(f.path)
      return `${head}<button class="file ${f === open ? 'on' : ''}" data-file="${esc(f.path)}">
        <span class="v ${f.tone || ''}"></span>${name}</button>`
    }).join('') || '<div class="empty">No files yet.</div>'

    // The tone comes from the endpoint's read, so a first line rewritten between the two fetches redraws on the next poll.
    if (text !== openText || open?.tone !== openTone) {
      openText = text
      openTone = open?.tone
      $('d-doc').innerHTML = text === null ? '<p class="note">Intake hasn’t written anything yet.</p>' : markdown(text, open.tone)
    }
  } catch (err) {
    // The current refresh's errors, from a card open, a file click or a poll, show in the document.
    if (!current()) return
    openText = undefined
    $('d-doc').innerHTML = `<p class="note">${esc(err.message)}</p>`
  }
}

async function openDrawer(id) {
  openJobId = id
  openPath = null
  openText = undefined
  // The board's card until the endpoint answers, so another job's files and text never show under this one.
  drawnJobId = null
  const job = jobs.find((j) => j.id === id)
  if (job) drawHeader(job)
  $('d-files').innerHTML = ''
  $('d-doc').innerHTML = ''
  document.body.classList.add('open')
  await refreshDrawer()
}

function closeDrawer() {
  openJobId = null
  generation++
  document.body.classList.remove('open')
}

document.addEventListener('click', (e) => {
  if (e.target.closest('a')) return
  const cardEl = e.target.closest('[data-job]')
  if (cardEl) return openDrawer(cardEl.dataset.job)
  const fileEl = e.target.closest('[data-file]')
  if (fileEl) {
    openPath = fileEl.dataset.file
    openText = undefined
    // The clicked file is marked at once, so a failed fetch's note sits under the file that failed.
    $('d-files').querySelectorAll('.file.on').forEach((b) => b.classList.remove('on'))
    fileEl.classList.add('on')
    $('d-doc').parentElement.scrollTop = 0
    return refreshDrawer()
  }
  if (e.target.closest('[data-close]')) closeDrawer()
})
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') return closeDrawer()
  const cardEl = e.target.closest?.('[data-job]')
  if (cardEl && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); openDrawer(cardEl.dataset.job) }
})
