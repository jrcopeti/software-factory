export async function fetchText(url) {
  const res = await fetch(url, { cache: 'no-store' })
  if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`)
  return res.text()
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
