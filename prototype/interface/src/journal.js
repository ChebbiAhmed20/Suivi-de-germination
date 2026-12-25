// The log, for the person who repairs the program: only in the console of the browser (F12, Console), never on the page.
// Errors of a page also go to the server. Without network they wait in the browser, and leave later.
const KEY = 'errors-waiting'
const waiting = () => { try { return JSON.parse(localStorage.getItem(KEY)) || [] } catch { return [] } }
const keep = list => { try { localStorage.setItem(KEY, JSON.stringify(list.slice(-20))) } catch { /* private window: nothing can be kept */ } }
const device = () => { try { return localStorage.getItem('device') || undefined } catch { return undefined } }

const PLACES = { server: 'Serveur', vision: 'Comptage des photos', round: 'Tournée', page: 'Page du site', backup: 'Copie de sécurité', start: 'Démarrage' }
const SHOW = { error: 'error', warning: 'warn', info: 'info' }
const seen = new Set() // numbers already in the console

// One line of the log: a sentence, then the whole line to unfold.
export function show(line) {
  if (seen.has(line.id)) return
  seen.add(line.id)
  const text = [`[${PLACES[line.where] || line.where}] ${line.at.slice(11, 19)} ${line.message}`, line.order, line.advice, line.code && `(n° ${line.id}, ${line.code})`, line.detail && `\n${line.detail}`]
  console[SHOW[line.level] || 'error'](text.filter(Boolean).join(' '), line)
}

const last = {}
let sending = false, asking = false

export function report(text, trace) {
  if (Date.now() - (last[text] || 0) < 60000) return // the same error, again and again
  last[text] = Date.now()
  keep([...waiting(), { text: String(text).slice(0, 1000), trace: trace && String(trace).slice(0, 6000), page: location.hash.slice(0, 200) || '#/', device: device(), at: new Date().toISOString() }])
  sendWaiting()
}

export async function sendWaiting() {
  if (sending) return
  sending = true
  try {
    for (let list = waiting(); list.length; list = waiting()) {
      const answer = await fetch('/logs', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(list[0]) })
      if (answer.status === 429 || answer.status >= 500) break // later
      keep(waiting().slice(1))
    }
  } catch { /* still no network: later */ } finally { sending = false }
}

// What happens in the server alone (counting, backup, phones) is shown here too.
async function follow() {
  if (asking || document.hidden) return
  asking = true
  try {
    const answer = await fetch('/logs?limit=100')
    if (answer.ok) (await answer.json()).reverse().forEach(show)
  } catch { /* the server is off: the page already said so */ } finally { asking = false }
}

export function watch() {
  addEventListener('error', e => e.message && !e.message.startsWith('ResizeObserver') && report(e.message, e.error?.stack || `${e.filename}:${e.lineno}`))
  addEventListener('unhandledrejection', e => report(e.reason?.message || String(e.reason), e.reason?.stack))
  addEventListener('online', sendWaiting)
  setInterval(sendWaiting, 60000)
  sendWaiting()
  setInterval(follow, 5000)
  follow()
}
