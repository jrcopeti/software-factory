import { fetchText, tours, findTour } from './load.js'
import { $, esc, elapsed, link, links } from './board.js'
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
// The card states whose gradient the drawer's top line repeats.
const STATES = ['live', 'approved', 'needs-human', 'needs-info']

function drawerLinks(job) {
  const tour = tours.get(job.id)
  return links(job) + (tour ? link(tour, 'PR tour') : '')
}

function drawHeader(card) {
  $('d-num').textContent = `${card.id} · ${card.stage}${card.rounds.length ? ` · round ${card.rounds.length}` : ''} · $${Number(card.cost).toFixed(2)} · ${elapsed(card)}`
  $('d-times').textContent = `Started ${new Date(card.started).toLocaleString()}${card.ended ? ` · Ended ${new Date(card.ended).toLocaleString()}` : ''}`
  $('d-title').textContent = card.title
  $('d-links').innerHTML = drawerLinks(card)
}

// Marks the drawer's card open and gives the drawer that card's state. The board redraws its cards, so each refresh
// marks it again; a card that left the board leaves the drawer's state as it was.
function markOpen() {
  const cardEl = [...document.querySelectorAll('[data-job]')].find((c) => c.dataset.job === openJobId)
  document.querySelectorAll('.card.open').forEach((c) => c !== cardEl && c.classList.remove('open'))
  if (!cardEl) return
  cardEl.classList.add('open')
  const state = STATES.find((s) => cardEl.classList.contains(s))
  if (state) document.querySelector('.drawer').dataset.state = state
  else delete document.querySelector('.drawer').dataset.state
}

export async function refreshDrawer() {
  markOpen()
  const gen = ++generation
  // False once a newer refresh started or the drawer closed: this one then draws and reports nothing.
  const current = () => gen === generation
  const id = openJobId
  const asked = openPath
  // The board's entry names the PR, so its tour is looked for before the file list is awaited.
  const job = jobs.find((j) => j.id === id) || {}
  if (job.id) findTour(job).then(() => {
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
    // The note sits under the file that failed, which a file click has already made openPath.
    $('d-files').querySelectorAll('.file').forEach((b) => b.classList.toggle('on', b.dataset.file === openPath))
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
  markOpen()
  document.body.classList.remove('open')
}

// A link, or a button inside a card, opens no drawer.
document.addEventListener('click', (e) => {
  if (e.target.closest('a, [data-job] button')) return
  const cardEl = e.target.closest('[data-job]')
  if (cardEl) return openDrawer(cardEl.dataset.job)
  const fileEl = e.target.closest('[data-file]')
  if (fileEl) {
    openPath = fileEl.dataset.file
    openText = undefined
    $('d-doc').parentElement.scrollTop = 0
    return refreshDrawer()
  }
  if (e.target.closest('[data-close]')) closeDrawer()
})
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') return closeDrawer()
  const cardEl = e.target.closest?.('[data-job]')
  if (cardEl && !e.target.closest('[data-job] button') && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); openDrawer(cardEl.dataset.job) }
})
