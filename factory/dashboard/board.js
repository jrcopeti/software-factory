const SHORT = { code: 'code', spec: 'spec', adversarial: 'adv', ux: 'ux', ui: 'ui', security: 'sec', mutant: 'mut' }

export const $ = (id) => document.getElementById(id)
export const esc = (s) => String(s).replace(/[&<>"']/g, (c) =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c])

let lastRender = ''
// The euros per dollar from the latest board.json, or null when it has none.
let rate = null
// The currency the owner chose, 'eur' or 'usd'. main.js sets it from storage and the toggle.
export let currency = 'eur'
export const setCurrency = (c) => { currency = c }
export const hasRate = () => rate !== null

// A dollar amount in the currency on screen: euro when there is a rate and it is chosen, else dollars.
export function money(usd) {
  return rate !== null && currency === 'eur' ? `€${(Number(usd) * rate).toFixed(2)}` : `$${Number(usd).toFixed(2)}`
}

function chip(label, v, working, title, extra = '') {
  const cls = ['PASS', 'CHANGES', 'FAIL'].includes(v) ? v : v === 'pending' ? (working ? 'stage-run' : '') : 'bad'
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
  const out = [link(job.issue_url, `Issue #${esc(job.issue)}`)]
  if (job.pr) out.push(link(job.pr_url, `PR #${esc(job.pr)}`))
  if (job.tour) out.push(link(job.tour, 'PR Tour'))
  out.push(prStatusChip(job))
  return out.join('')
}

const PR_STATUS_TONE = { Mergeable: 'PASS', Conflict: 'bad', Merged: 'merged' }

// The PR status chip from the board's pr_status, or '' when the board has none.
export function prStatusChip(job) {
  if (!job.pr_status) return ''
  const tone = PR_STATUS_TONE[job.pr_status]
  return `<span class="chip pr-status${tone ? ` ${tone}` : ''}">${esc(job.pr_status)}</span>`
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

const FLAG_TONE = { approved: 'approved', 'needs-info': 'info', rejected: 'wait' }

// A token count as one short figure: 870, 12.3k, 1.2M.
function tok(n) {
  if (n < 1000) return `${n}`
  if (n < 999950) return `${(n / 1000).toFixed(1)}k`
  return `${(n / 1e6).toFixed(1)}M`
}

// The card's token figure, with the four counts in its tooltip, or '' for a job with no tokens.
function tokenSpan(t) {
  if (!t) return ''
  const n = (x) => esc(x.toLocaleString('en-US'))
  const title = `input ${n(t.input)} · output ${n(t.output)} · `
    + `cache write ${n(t.cache_write)} · cache read ${n(t.cache_read)}`
  return `<span title="${title}">${esc(tok(t.input + t.output + t.cache_write + t.cache_read))}</span>`
}

// An archive box icon, drawn by .icon-btn svg, with an arrow out of it when up.
const ICON = (up) => `<svg viewBox="0 0 16 16" aria-hidden="true"><rect x="1.5" y="2.5" width="13" height="3.5" rx=".8"/>
  <path d="M2.5 6v6.2c0 .7.6 1.3 1.3 1.3h8.4c.7 0 1.3-.6 1.3-1.3V6${up ? 'M8 12V8.2M6.3 9.8 8 8.1l1.7 1.7' : 'M6.3 9h3.4'}"/></svg>`

// The card's archive button on the board's Done column, its unarchive button in the archive, else ''.
function actButton(job, done, archive) {
  if (!archive && !done) return ''
  const verb = archive ? 'Unarchive' : 'Archive'
  const name = `${verb} ${job.id}`
  return `<button type="button" class="card-act icon-btn" data-act="${verb.toLowerCase()}" aria-label="${esc(name)}" title="${esc(name)}">${ICON(archive)}</button>`
}

function card(job, archive) {
  const done = job.column === 'Done'
  const [num, ...slug] = job.id.split('-')
  const flag = !job.flag ? ''
    : `<span class="flag${FLAG_TONE[job.stage] ? ` ${FLAG_TONE[job.stage]}` : ''}">${esc(job.flag)}</span>`
  const meta = [
    job.risk ? `<span class="risk-${esc(job.risk)}">${esc(job.risk)}</span>` : '',
    `<span>${money(job.cost)}</span>`,
    tokenSpan(job.tokens),
    `<span>${elapsed(job)}</span>`,
    archive && job.ended ? `<span class="ended">ended ${esc(new Date(job.ended).toLocaleDateString())}</span>` : '',
  ].join('')
  const stages = stageBadge(job.builder) + stageBadge(job.prose)
  const rounds = job.rounds.map((r) => roundRow(job, r)).join('')
  const resolver = job.resolvers.map(resolverRow).join('')
  const brain = job.brain ? brainLine(job.brain) : ''
  return `
    <article class="card ${job.live ? 'live' : ''} ${job.owner ? 'human' : ''} ${done ? 'done' : ''} ${esc(job.stage)}"
             data-job="${esc(job.id)}" tabindex="0">
      <div class="card-top">
        ${job.live ? '<span class="pulse" role="img" aria-label="running"></span>' : ''}
        <span class="num">${esc(num)} · ${esc(slug.join('-'))}</span>
        ${flag}
        ${actButton(job, done, archive)}
      </div>
      <p class="feature">${esc(job.title)}</p>
      <div class="links">${links(job)}</div>
      ${stages || rounds || resolver ? `<div class="rounds">${stages ? `<div class="round"><span class="r">B</span>${stages}</div>` : ''}${rounds}${resolver}</div>` : ''}
      <div class="meta">${meta}</div>
      ${brain}
      ${job.owner ? `<div class="hint">${job.pr ? `Review PR #${esc(job.pr)} on GitHub<br>` : ''}or give feedback: /factory &lt;anything&gt;</div>` : ''}
    </article>`
}

// Draws the board's columns, or in the archive one Archived section, with cards, banner and totals;
// each column's ids come newest first.
export function render(board, archive) {
  rate = typeof board.eur_per_usd === 'number' ? board.eur_per_usd : null
  const byId = new Map(board.jobs.map((j) => [j.id, j]))
  const cards = (c) => c.jobs.map((id) => byId.get(id)).map((j) => card(j))
  const html = archive ? `
    <section class="col archived">
      <div class="col-head">
        <h2>Archived</h2>
        <span class="count">${board.jobs.length || ''}</span>
      </div>
      ${board.jobs.length ? `<div class="archive-grid">${board.jobs.map((j) => card(j, true)).join('')}</div>` : '<div class="empty">—</div>'}
    </section>` : board.columns.map((c) => `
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
    $('board').className = archive ? 'board archive' : 'board'
    $('board').innerHTML = html
    $('banner').innerHTML = banner
  }
  const cost = board.jobs.reduce((sum, j) => sum + Number(j.cost), 0)
  const count = archive ? `${board.jobs.length} archived` : `${board.jobs.filter((j) => j.live).length} running`
  $('totals').textContent = `${count} · ${money(cost)} API-equivalent · ${tok(board.tokens)} tokens`
}
