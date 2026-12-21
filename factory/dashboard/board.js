import { prState } from './load.js'
import { jobs } from './main.js'

const SHORT = { code: 'code', spec: 'spec', adversarial: 'adv', ux: 'ux', ui: 'ui', security: 'sec', mutant: 'mut' }

export const $ = (id) => document.getElementById(id)
export const esc = (s) => String(s).replace(/[&<>"']/g, (c) =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c])

let lastRender = ''

function chip(label, v, waiting, title, extra = '') {
  const cls = ['PASS', 'CHANGES', 'FAIL'].includes(v) ? v : v === 'pending' ? (waiting ? 'wait' : '') : 'bad'
  return `<span class="chip ${extra} ${cls}" title="${esc(title)}: ${esc(v)}">${esc(label)}</span>`
}

function roundRow(job, round) {
  const cells = [chip('gate', round.gate, round.current && job.stage === 'gate', 'gate', 'gate')]
  if (round.gate === 'PASS') {
    for (const [r, x] of Object.entries(round.reviews)) {
      cells.push(chip(SHORT[r] || r, x, round.current && job.stage === 'review', r))
    }
  }
  return `<div class="round"><span class="r">R${esc(round.n)}</span>${cells.join('')}</div>`
}

export function elapsed(job) {
  const end = job.ended ? new Date(job.ended) : new Date()
  const min = Math.max(0, Math.floor((end - new Date(job.started)) / 60000))
  return min >= 60 ? `${Math.floor(min / 60)}h${String(min % 60).padStart(2, '0')}m` : `${min}m`
}

// The example jobs keep their issue and PR numbers but have no URLs.
export const link = (url, text) =>
  url ? `<a href="${esc(url)}" target="_blank" rel="noopener">${text}</a>` : `<span>${text}</span>`

export function links(job) {
  const out = [link(job.issue_url, `issue #${esc(job.issue)}`)]
  if (job.pr) out.push(link(job.pr_url, `PR #${esc(job.pr)}`))
  return out.join('')
}

// 'good' for an open PR that merges cleanly, 'bad' for an open one with a conflict, else ''.
export function mergeTone(pr) {
  if (pr?.state !== 'OPEN') return ''
  return pr.mergeable === 'MERGEABLE' ? 'good' : pr.mergeable === 'CONFLICTING' ? 'bad' : ''
}

function brainLine(brain) {
  return `<div class="meta" title="${esc(brain.paths.join('\n'))}"><span>${esc(brain.line)}</span></div>`
}

// The builder or prose badge: pulsing while its stage runs, else green or red.
function stageBadge(badge) {
  if (!badge) return ''
  const cls = badge.state === 'run' ? 'stage-run' : badge.state === 'PASS' ? 'PASS' : 'bad'
  return `<span class="chip ${cls}" title="${esc(badge.title)}">${esc(badge.label)}</span>`
}

// One row per resolver attempt: flashing while it works, else green or red.
function resolverRow(res) {
  const cls = res.state === 'run' ? 'resolver-run' : res.state === 'PASS' ? 'PASS' : 'bad'
  return `<div class="round res"><span class="r">Res ${esc(res.n)}</span><span class="chip ${cls}" title="${esc(res.title)}">${esc(res.label)}</span></div>`
}

// The approved card's flag: green MERGE IT, red CONFLICT, or neutral while the state is unknown.
function approvedFlag(tone) {
  return tone === 'good' ? '<span class="flag approved">MERGE IT</span>'
    : tone === 'bad' ? '<span class="flag">CONFLICT</span>'
    : '<span class="flag neutral">MERGE IT</span>'
}

function mergeWord(tone) {
  return `<span class="${tone ? `merge-${tone}` : ''}">${tone === 'bad' ? 'Conflict' : 'Merge'}</span>`
}

const FLAG_TONE = { 'needs-info': 'info', rejected: 'wait' }

function card(job, pr) {
  const tone = mergeTone(pr)
  const done = job.column === 'Done'
  const [num, ...slug] = job.id.split('-')
  const flag = !job.flag ? ''
    : job.stage === 'approved' ? approvedFlag(tone)
    : `<span class="flag${FLAG_TONE[job.stage] ? ` ${FLAG_TONE[job.stage]}` : ''}">${esc(job.flag)}</span>`
  const meta = [
    job.risk ? `<span class="risk-${esc(job.risk)}">${esc(job.risk)}</span>` : '',
    `<span>$${Number(job.cost).toFixed(2)}</span>`,
    `<span>${elapsed(job)}</span>`,
  ].join('')
  const stages = stageBadge(job.builder) + stageBadge(job.prose)
  const rounds = job.rounds.map((r) => roundRow(job, r)).join('')
  const resolver = job.resolvers.map(resolverRow).join('')
  const brain = job.brain ? brainLine(job.brain) : ''
  return `
    <article class="card ${job.live ? 'live' : ''} ${job.owner ? 'human' : ''} ${done ? 'done' : ''} ${esc(job.stage)}"
             data-job="${esc(job.id)}" tabindex="0">
      <div class="card-top">
        ${job.live ? '<span class="pulse" aria-label="running"></span>' : ''}
        <span class="num">${esc(num)} · ${esc(slug.join('-'))}</span>
        ${flag}
      </div>
      <p class="feature">${esc(job.title)}</p>
      <div class="links">${links(job)}</div>
      ${stages || rounds || resolver ? `<div class="rounds">${stages ? `<div class="round"><span class="r">B</span>${stages}</div>` : ''}${rounds}${resolver}</div>` : ''}
      <div class="meta">${meta}</div>
      ${brain}
      ${job.owner ? `<div class="hint">${job.pr ? `${mergeWord(tone)} PR #${esc(job.pr)} on GitHub<br>` : ''}or give feedback: /factory &lt;anything&gt;</div>` : ''}
    </article>`
}

// The last PR state seen per job, so a redrawn card keeps its hint until the new answer comes.
const cardStates = new Map()

// Fill each Owner card's merge hint from its own fetch. The board never waits on gh, and
// an answer for a card that was redrawn or removed meanwhile is dropped.
function fillMergeStates() {
  for (const job of jobs) {
    if (!job.pr || !job.owner) continue
    const el = $('board').querySelector(`[data-job="${CSS.escape(job.id)}"]`)
    if (!el) continue
    prState(job.pr).then((state) => {
      cardStates.set(job.id, state)
      if (!el.isConnected) return
      const tone = mergeTone(state)
      const flag = el.querySelector('.card-top .flag')
      if (job.stage === 'approved' && flag) flag.outerHTML = approvedFlag(tone)
      const word = el.querySelector('.hint > span')
      if (word) word.outerHTML = mergeWord(tone)
    })
  }
}

// Draws the board's columns, cards, banner and totals; each column's ids come newest first.
export function render(board) {
  const byId = new Map(board.jobs.map((j) => [j.id, j]))
  const cards = (c) => c.jobs.map((id) => byId.get(id)).map((job) => card(job, cardStates.get(job.id)))
  const html = board.columns.map((c) => `
    <section class="col ${esc(c.cls)}">
      <div class="col-head">
        <h2>${esc(c.label)}</h2><span class="who">${esc(c.who)}</span>
        <span class="count">${c.jobs.length || ''}</span>
      </div>
      ${cards(c).join('') || '<div class="empty">—</div>'}
    </section>`).join('')
  const banner = board.problems.map((p) => `<div class="banner">${esc(p)}</div>`).join('')
  if (html + banner !== lastRender) {
    lastRender = html + banner
    $('board').innerHTML = html
    $('banner').innerHTML = banner
  }
  fillMergeStates()
  const running = board.jobs.filter((j) => j.live).length
  const cost = board.jobs.reduce((sum, j) => sum + Number(j.cost), 0)
  $('totals').textContent = `${running} running · $${cost.toFixed(2)} API-equivalent`
}
