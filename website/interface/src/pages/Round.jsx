import { useState } from 'react'
import { call } from '../api'
import { title } from '../format'
import { Page } from '../parts'

// Each phone has its own name, so that two people can do a round at the same time.
const device = () => {
  let name = localStorage.getItem('device')
  if (!name) localStorage.setItem('device', name = 'phone-' + Math.random().toString(36).slice(2, 8))
  return name
}
const explain = e => {
  if (e.detail?.startsWith('no order is open')) return 'Photographiez d’abord le code QR d’une commande.'
  if (e.detail?.startsWith('unknown QR')) return 'Ce code QR n’est pas celui d’une commande.'
  if (e.detail?.includes('was delivered')) return 'Cette commande est déjà livrée.'
  return { 413: 'Photo trop lourde.', 415: 'Cette photo n’est pas lisible. Reprenez-la.' }[e.status] || e.message
}

export default function Round() {
  const [log, setLog] = useState([]), [busy, setBusy] = useState(false), [failed, setFailed] = useState(null), [order, setOrder] = useState(null), [tray, setTray] = useState(0)
  const say = (text, bad) => setLog(l => [{ text, bad, key: Date.now() }, ...l].slice(0, 12))
  const send = async file => {
    if (!file) return
    setBusy(true); setFailed(null)
    const body = new FormData()
    body.append('file', file)
    try {
      const r = await call(`/photos?device=${device()}`, { method: 'POST', body })
      if (r.order_id !== order?.id) setOrder(await call(`/orders/${r.order_id}`).catch(() => null))
      if (r.kind === 'qr_code') { setTray(0); say('Code QR lu. Photographiez maintenant ses plateaux, un par photo.') }
      else { setTray(r.position); say(`Plateau ${r.position} sur ${r.expected} envoyé.`, r.position > r.expected) }
    } catch (e) {
      if (e.status === 0) setFailed(file) // no network: the photo is kept
      say(explain(e), true)
    }
    setBusy(false)
  }
  const end = async () => {
    try {
      const r = await call(`/round/end?device=${device()}`, { method: 'POST' })
      say(r.ok ? 'Tournée terminée. Merci.' : 'Tournée terminée, mais le nombre de plateaux n’est pas le bon. Le superviseur va vérifier.', !r.ok)
      setOrder(null)
    } catch (e) { say(e.status === 409 ? 'Aucune commande n’est ouverte.' : explain(e), true) }
  }
  return (
    <Page title="Tournée">
      <section className="panel">
        <p className="big">{order ? title(order) : 'Commencez par un code QR'}</p>
        <p className="soft" style={{ marginBottom: 18 }}>{order ? `${tray} plateau${tray > 1 ? 'x' : ''} sur ${order.expected_trays}` : 'Photographiez le code QR de la commande, puis chacun de ses plateaux.'}</p>
        {failed ? <button className="btn main" style={{ width: '100%', minHeight: 92, fontSize: 22 }} onClick={() => send(failed)}>Renvoyer la photo</button>
          : <label className={`shot ${busy ? 'busy' : ''}`}>{busy ? 'Envoi…' : 'Prendre une photo'}
            <input type="file" accept="image/*" capture="environment" disabled={busy} onChange={e => { send(e.target.files[0]); e.target.value = '' }} /></label>}
        <ul className="log" aria-live="polite">{log.map(l => <li key={l.key} className={l.bad ? 'warn' : ''}>{l.text}</li>)}</ul>
      </section>
      <p className="gap"><button className="btn" onClick={end} disabled={busy}>Terminer la tournée</button></p>
    </Page>
  )
}
