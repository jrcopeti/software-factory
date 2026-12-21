import { fetchText, prState, listFiles, tours, findTour } from './load.js'
import { $, esc, elapsed, link, links, mergeTone } from './board.js'
import { markdown, tone } from './markdown.js'
import { jobs } from './main.js'

export let openJobId = null
let openPath = null
let openText = null

const ORDER = ['issue.md', 'intake.md', 'spec.md', 'build.md', 'prose.md', 'decision.md', 'rejection.md']
const ROUND_ORDER = ['checks', 'review-code', 'review-spec', 'review-adversarial', 'review-mutant', 'review-security', 'review-ux', 'review-ui']

function fileRank(path) {
  if (ORDER.includes(path)) return [0, ORDER.indexOf(path), path]
  const decision = path.match(/^decision-(\d+)\.md$/)
  // decision-<r>.md: in decision.md's slot, lowest round first, and before an older job's decision.md
  if (decision) return [0, ORDER.indexOf('decision.md') - 1 / (Number(decision[1]) + 1), path]
  const round = path.match(/^round-(\d+)\/(.+)\.md$/)
  if (round) return [2, Number(round[1]) * 10 + ROUND_ORDER.indexOf(round[2]), path]
  return [1, 0, path] // intake-<k>.md, feedback-<k>.md, resolver-<k>.md
}

function sortFiles(files) {
  return files.sort((a, b) => {
    const [x, y] = [fileRank(a), fileRank(b)]
    return x[0] - y[0] || x[1] - y[1] || x[2].localeCompare(y[2])
  })
}

const firstLines = new Map()

// The last merge chip per job, so a poll tick redraws it instead of blinking it away.
const drawerChips = new Map()

function drawerLinks(job) {
  const tour = tours.get(job.id)
  return links(job) + (tour ? link(tour, 'PR tour') : '') + (drawerChips.get(job.id) || '')
}

export async function refreshDrawer() {
  const job = jobs.find((j) => j.id === openJobId)
  if (!job) return
  $('d-num').textContent = `${job.id} · ${job.stage}${job.rounds.length ? ` · round ${job.rounds.length}` : ''} · $${Number(job.cost).toFixed(2)} · ${elapsed(job)}`
  $('d-title').textContent = job.title
  $('d-links').innerHTML = drawerLinks(job)
  findTour(job).then(() => {
    if (openJobId === job.id) $('d-links').innerHTML = drawerLinks(job)
  })
  if (job.pr) prState(job.pr).then((state) => {
    const merge = mergeTone(state)
    const chip = merge === 'good' ? '<span class="chip PASS">Merge</span>' : merge === 'bad' ? '<span class="chip bad">Conflict</span>' : ''
    drawerChips.set(job.id, chip)
    if (openJobId === job.id) $('d-links').innerHTML = drawerLinks(job)
  })

  const base = `jobs/${job.id}/`
  const files = sortFiles(await listFiles(base))
  if (!openPath || !files.includes(openPath)) openPath = files[0] || null

  let text = null
  if (openPath) {
    text = await fetchText(base + openPath)
    firstLines.set(base + openPath, text.split('\n')[0].trim())
  }
  await Promise.all(files.filter((f) => !firstLines.has(base + f)).map(async (f) => {
    firstLines.set(base + f, (await fetchText(base + f)).split('\n')[0].trim())
  }))

  let group = null
  $('d-files').innerHTML = files.map((f) => {
    const g = f.includes('/') ? f.split('/')[0].replace('round-', 'Round ') : 'Job'
    const head = g !== group ? `<div class="group">${esc(g)}</div>` : ''
    group = g
    const round = f.match(/^round-(\d+)\//)
    const name = round
      ? `<span class="rn">R${round[1]} </span>${esc(f.split('/')[1].replace(/^review-|\.md$/g, ''))}`
      : esc(f)
    const t = tone(firstLines.get(base + f) || '')
    return `${head}<button class="file ${f === openPath ? 'on' : ''}" data-file="${esc(f)}">
      <span class="v ${t || ''}"></span>${name}</button>`
  }).join('') || '<div class="empty">No files yet.</div>'

  if (text !== openText) {
    openText = text
    $('d-doc').innerHTML = text === null ? '<p class="note">Intake hasn’t written anything yet.</p>' : markdown(text)
  }
}

async function openDrawer(id) {
  openJobId = id
  openPath = null
  openText = undefined
  document.body.classList.add('open')
  try {
    await refreshDrawer()
  } catch (err) {
    $('d-doc').innerHTML = `<p class="note">${esc(err.message)}</p>`
  }
}

function closeDrawer() {
  openJobId = null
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
