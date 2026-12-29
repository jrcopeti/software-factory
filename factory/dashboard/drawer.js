import { fetchText } from './load.js'
import { $, esc, elapsed, links, money } from './board.js'
import { markdown } from './markdown.js'
import { jobs } from './main.js'

export let openJobId = null
let openPath = null
// The drawn file's text: null for a job with no files, undefined from a change of card or file until its draw.
let openText = null
let openTone = null
// The job whose files the drawer shows, so a 404 can tell a job that went away from one never drawn.
let drawnJobId = null
// Bumped by each refresh and by closing the drawer, so only the latest refresh may draw.
let generation = 0
// The card states whose gradient the drawer's top line repeats.
const STATES = ['live', 'approved', 'needs-human', 'needs-info']

// A time as DD/MM/YYYY HH:MM:SS on a 24-hour clock in local time, whatever the browser's language.
function stamp(iso) {
  const d = new Date(iso)
  const p = (n) => String(n).padStart(2, '0')
  return `${p(d.getDate())}/${p(d.getMonth() + 1)}/${d.getFullYear()} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`
}

function drawHeader(card) {
  $('d-num').textContent = `${card.id} · ${card.stage}${card.rounds.length ? ` · round ${card.rounds.length}` : ''} · ${money(card.cost)} · ${elapsed(card)}`
  $('d-times').textContent = `Started ${stamp(card.started)}${card.ended ? ` · Ended ${stamp(card.ended)}` : ''}`
  $('d-title').textContent = card.title
  $('d-links').innerHTML = links(card)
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
    const path = open?.path ?? null
    // The text on screen is another file's: a failure from here on must not keep it.
    if (path !== openPath) openText = undefined
    openPath = path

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

    $('d-doc').querySelector('.refresh-error')?.remove()
    // The tone comes from the endpoint's read, so a first line rewritten between the two fetches redraws on the next poll.
    if (text !== openText || open?.tone !== openTone) {
      $('d-doc').innerHTML = text === null ? '<p class="note">Intake hasn’t written anything yet.</p>' : markdown(text, open.tone)
      openText = text
      openTone = open?.tone
    }
  } catch (err) {
    // The current refresh's errors, from a card open, a file click or a poll, show in the document.
    if (!current()) return
    // The note sits under the file that failed, which a file click has already made openPath.
    $('d-files').querySelectorAll('.file').forEach((b) => b.classList.toggle('on', b.dataset.file === openPath))
    const note = `<p class="note refresh-error">${esc(err.message)}</p>`
    if (typeof openText === 'string') {
      // The open file's text is on screen: it stays, under one note.
      $('d-doc').querySelector('.refresh-error')?.remove()
      $('d-doc').insertAdjacentHTML('afterbegin', note)
    } else {
      openText = undefined
      $('d-doc').innerHTML = note
    }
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
