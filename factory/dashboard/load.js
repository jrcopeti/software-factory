export async function fetchText(url) {
  const res = await fetch(url, { cache: 'no-store' })
  if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`)
  return res.text()
}

// The PR tour page per job, when its file exists for the job's PR.
export const tours = new Map()

export async function findTour(job) {
  if (!job.pr) return tours.delete(job.id)
  const url = `jobs/${job.id}/pr-tour/tour-${job.pr}.html`
  const ok = await fetch(url, { method: 'HEAD', cache: 'no-store' }).then((res) => res.ok, () => false)
  tours.set(job.id, ok ? url : null)
}
