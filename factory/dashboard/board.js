import { fetchFirst, roundVerdicts, prState, resolverLines } from './load.js'
import { jobs } from './main.js'

const COLUMNS = [
  { label: 'Intake', who: 'intake', stages: ['intake', 'needs-info'] },
  { label: 'Spec', who: 'spec-writer', stages: ['spec'] },
  { label: 'Build', who: 'builder · prose-writer · gate', stages: ['build', 'prose', 'gate'] },
  { label: 'Review', who: 'routed reviewers', stages: ['review'] },
  { label: 'Approve', who: 'approver', stages: ['approve'] },
  { label: 'Owner', who: 'you merge or give feedback', stages: ['approved', 'needs-human'], cls: 'human' },
  { label: 'Done', who: 'merged · rejected', stages: ['merged', 'rejected'], cls: 'merged-col' },
]
const STAGES = new Set(COLUMNS.flatMap((c) => c.stages))
const LIVE = new Set(['intake', 'spec', 'build', 'prose', 'gate', 'review', 'approve'])
const SHORT = { code: 'code', spec: 'spec', adversarial: 'adv', ux: 'ux', ui: 'ui', security: 'sec', mutant: 'mut' }

export const $ = (id) => document.getElementById(id)
export const esc = (s) => String(s).replace(/[&<>"']/g, (c) =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c])

let lastRender = ''

function chip(label, v, waiting, title, extra = '') {
  const cls = ['PASS', 'CHANGES', 'FAIL'].includes(v) ? v : v === 'pending' ? (waiting ? 'wait' : '') : 'bad'
  return `<span class="chip ${extra} ${cls}" title="${esc(title)}: ${esc(v)}">${esc(label)}</span>`
}

function roundRow(job, n, v) {
  const current = n === job.round
  const cells = [chip('gate', v.gate, current && job.stage === 'gate', 'gate', 'gate')]
  if (v.gate === 'PASS') {
    for (const [r, x] of Object.entries(v.reviews)) {
      cells.push(chip(SHORT[r] || r, x, current && job.stage === 'review', r))
    }
  }
  return `<div class="round"><span class="r">R${n}</span>${cells.join('')}</div>`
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
  const out = [link(job.issue_url, `issue #${job.issue}`)]
  if (job.pr) out.push(link(job.pr_url, `PR #${job.pr}`))
  return out.join('')
}

// 'good' for an open PR that merges cleanly, 'bad' for an open one with a conflict, else ''.
export function mergeTone(pr) {
  if (pr?.state !== 'OPEN') return ''
  return pr.mergeable === 'MERGEABLE' ? 'good' : pr.mergeable === 'CONFLICTING' ? 'bad' : ''
}

function brainLine(brain) {
  const paths = [...(brain.files || []), ...(brain.added || [])]
  const n = paths.length
  return `<div class="meta" title="${esc(paths.join('\n'))}"><span>brain @ ${esc(brain.commit.slice(0, 7))}, ${n === 1 ? '1 file used' : `${n} files used`}</span></div>`
}

// The builder and prose badges: pulsing on their own stage, else the file's first line.
function stageBadge(job, stage, label, line) {
  if (job.stage === stage) return `<span class="chip stage-run" title="${label} working">${label}</span>`
  if (line === null) return ''
  const text = line.trim() || `${stage}.md empty`
  return `<span class="chip ${text === 'STATUS: READY' ? 'PASS' : 'bad'}" title="${esc(text)}">${label}</span>`
}

// One row per resolver attempt: flashing while it works, else the report's first line.
function resolverBadge(job, lines) {
  const rows = []
  ;(job.resolver_bases || []).forEach((_, i) => {
    let chip
    if (job.small_conflict && i === lines.length - 1 && lines[i] === null) {
      chip = '<span class="chip resolver-run" title="resolver working">resolver</span>'
    } else if (lines[i] !== null) {
      const line = lines[i].trim() || 'resolver report empty'
      const label = line.startsWith('BLOCKED') ? 'RESOLVE: BLOCKED' : line
      chip = `<span class="chip ${line.startsWith('RESOLVED ') ? 'PASS' : 'bad'}" title="${esc(line)}">${esc(label)}</span>`
    } else return
    rows.push(`<div class="round res"><span class="r">Res ${i + 1}</span>${chip}</div>`)
  })
  return rows.join('')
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

function card(job, rounds, builder, prose, resolver, pr) {
  const tone = mergeTone(pr)
  const live = LIVE.has(job.stage)
  const human = job.stage === 'needs-human' || job.stage === 'approved'
  const done = job.stage === 'merged' || job.stage === 'rejected'
  const [num, ...slug] = job.id.split('-')
  const flag = job.stage === 'approved'
      ? approvedFlag(tone)
    : human ? '<span class="flag">your call</span>'
    : job.stage === 'needs-info' ? '<span class="flag info">asked author</span>'
    : job.stage === 'rejected' ? '<span class="flag wait">rejected</span>' : ''
  const risk = job.intake?.risk
  const meta = [
    risk ? `<span class="risk-${esc(risk)}">${esc(risk)}</span>` : '',
    `<span>$${Number(job.cost_usd).toFixed(2)}</span>`,
    `<span>${elapsed(job)}</span>`,
  ].join('')
  const stages = builder + prose
  const brain = job.brain?.commit ? brainLine(job.brain) : ''
  return `
    <article class="card ${live ? 'live' : ''} ${human ? 'human' : ''} ${done ? 'done' : ''} ${job.stage}"
             data-job="${esc(job.id)}" tabindex="0">
      <div class="card-top">
        ${live ? '<span class="pulse" aria-label="running"></span>' : ''}
        <span class="num">${esc(num)} · ${esc(slug.join('-'))}</span>
        ${flag}
      </div>
      <p class="feature">${esc(job.title)}</p>
      <div class="links">${links(job)}</div>
      ${stages || rounds.length || resolver ? `<div class="rounds">${stages ? `<div class="round"><span class="r">B</span>${stages}</div>` : ''}${rounds.join('')}${resolver}</div>` : ''}
      <div class="meta">${meta}</div>
      ${brain}
      ${human ? `<div class="hint">${job.pr ? `${mergeWord(tone)} PR #${job.pr} on GitHub<br>` : ''}or give feedback: /factory &lt;anything&gt;</div>` : ''}
    </article>`
}

// The last PR state seen per job, so a redrawn card keeps its hint until the new answer comes.
const cardStates = new Map()

// Fill each Owner card's merge hint from its own fetch. The board never waits on gh, and
// an answer for a card that was redrawn or removed meanwhile is dropped.
function fillMergeStates() {
  for (const job of jobs) {
    if (!job.pr || (job.stage !== 'approved' && job.stage !== 'needs-human')) continue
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

export async function render() {
  const problems = []
  const cards = new Map(COLUMNS.map((c) => [c, []]))
  for (const job of jobs) {
    if (!STAGES.has(job.stage)) { problems.push(`Job ${job.id} has unknown stage "${job.stage}"`); continue }
    const rounds = []
    for (let n = 1; n <= job.round; n++) rounds.push(roundRow(job, n, await roundVerdicts(job, n)))
    const builder = stageBadge(job, 'build', 'builder', await fetchFirst(`jobs/${job.id}/build.md`))
    const prose = stageBadge(job, 'prose', 'prose', await fetchFirst(`jobs/${job.id}/prose.md`))
    cards.get(COLUMNS.find((c) => c.stages.includes(job.stage))).push(card(job, rounds, builder, prose, resolverBadge(job, await resolverLines(job)), cardStates.get(job.id)))
  }
  // Newest first within a column.
  const html = COLUMNS.map((c) => `
    <section class="col ${c.cls || ''}">
      <div class="col-head">
        <h2>${c.label}</h2><span class="who">${c.who}</span>
        <span class="count">${cards.get(c).length || ''}</span>
      </div>
      ${cards.get(c).reverse().join('') || '<div class="empty">—</div>'}
    </section>`).join('')
  const banner = problems.map((p) => `<div class="banner">${esc(p)}</div>`).join('')
  if (html + banner !== lastRender) {
    lastRender = html + banner
    $('board').innerHTML = html
    $('banner').innerHTML = banner
  }
  fillMergeStates()
  const running = jobs.filter((j) => LIVE.has(j.stage)).length
  const cost = jobs.reduce((sum, j) => sum + Number(j.cost_usd), 0)
  $('totals').textContent = `${running} running · $${cost.toFixed(2)} API-equivalent`
}
