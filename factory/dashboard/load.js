const roundCache = new Map() // "<job>/<n>" -> verdicts of a finished round

export async function fetchText(url) {
  const res = await fetch(url, { cache: 'no-store' })
  if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`)
  return res.text()
}

export async function fetchFirst(url) {
  try { return (await fetchText(url)).split('\n')[0].trim() } catch { return null }
}

function verdictOf(line) {
  if (line === null) return 'pending'
  const m = line.match(/^(?:VERDICT|GATE):\s*(PASS|CHANGES|FAIL)$/)
  return m ? m[1] : 'invalid'
}

// The stages where job.reviews holds the current round's pick.
const PICKED = ['review', 'approve', 'approved', 'needs-human', 'merged']

// A round's verdicts come from its files: the gate first, then each reviewer the round drew.
// The current round draws its picked reviewers once picked, an earlier round those with a review file.
export async function roundVerdicts(job, n) {
  const key = `${job.id}/${n}`
  if (roundCache.has(key)) return roundCache.get(key)
  const dir = `jobs/${job.id}/round-${n}/`
  const v = { gate: verdictOf(await fetchFirst(dir + 'checks.md')), reviews: {} }
  if (v.gate === 'PASS') {
    const current = n === job.round
    const routed = Object.keys(job.agents?.reviewers || {})
    const picked = routed.filter((r) => r in (job.reviews || {}))
    const drawn = current && PICKED.includes(job.stage) && picked.length ? picked : routed
    const got = await Promise.all(drawn.map(async (r) => [r, verdictOf(await fetchFirst(`${dir}review-${r}.md`))]))
    for (const [r, x] of got) if (current || x !== 'pending') v.reviews[r] = x
  }
  const settled = v.gate === 'FAIL' || (v.gate === 'PASS' && Object.values(v.reviews).every((x) => x === 'PASS' || x === 'CHANGES'))
  if (settled && n < job.round) roundCache.set(key, v)
  return v
}

// The PR's live state from the dashboard server, or null when it can't be had.
// One request per PR at a time, and none for a PR answered in the last PR_STATE_MIN_MS.
const PR_STATE_MIN_MS = 15000
const pending = new Map()
const answered = new Map()
export function prState(n) {
  const last = answered.get(n)
  if (last && Date.now() - last.at < PR_STATE_MIN_MS) return Promise.resolve(last.state)
  if (!pending.has(n)) {
    pending.set(n, fetch(`pr-state/${n}`, { cache: 'no-store' })
      .then((res) => res.ok ? res.json() : null)
      .catch(() => null)
      .then((state) => { answered.set(n, { at: Date.now(), state }); return state })
      .finally(() => pending.delete(n)))
  }
  return pending.get(n)
}

export async function resolverLines(job) {
  const k = (job.resolver_bases || []).length
  const lines = []
  for (let n = 1; n <= k; n++) lines.push(await fetchFirst(`jobs/${job.id}/resolver-${n}.md`))
  return lines
}

// factory/bin/job writes each jobs/<id>/job.json.
export async function loadJobs() {
  let listing
  try { listing = await fetchText('jobs/') } catch { return [] }
  const doc = new DOMParser().parseFromString(listing, 'text/html')
  const ids = [...doc.querySelectorAll('a')]
    .map((a) => decodeURIComponent(a.getAttribute('href')))
    .filter((h) => h.endsWith('/'))
    .map((h) => h.slice(0, -1))
    .sort()
  return Promise.all(ids.map(async (id) => JSON.parse(await fetchText(`jobs/${id}/job.json`))))
}

// python -m http.server serves an HTML index for directories; read its links.
export async function listFiles(dir) {
  const doc = new DOMParser().parseFromString(await fetchText(dir), 'text/html')
  const hrefs = [...doc.querySelectorAll('a')].map((a) => decodeURIComponent(a.getAttribute('href')))
  const out = []
  for (const h of hrefs) {
    if (h.endsWith('/')) out.push(...(await listFiles(dir + h)).map((f) => h + f))
    else if (h.endsWith('.md')) out.push(h)
  }
  return out
}

// The PR tour page per job, when its file exists for the job's PR.
export const tours = new Map()

export async function findTour(job) {
  if (!job.pr) return tours.delete(job.id)
  const url = `jobs/${job.id}/pr-tour/tour-${job.pr}.html`
  const ok = await fetch(url, { method: 'HEAD', cache: 'no-store' }).then((res) => res.ok, () => false)
  tours.set(job.id, ok ? url : null)
}
