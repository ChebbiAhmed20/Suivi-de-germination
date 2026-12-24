import { useState } from 'react'
import { call, useGet } from '../api'
import { about, count, title } from '../format'
import { Page, Problem, Wait } from '../parts'

const SCORES = ['très mauvaise', 'mauvaise', 'moyenne', 'bonne', 'excellente']

function Form({ order: o }) {
  const [error, setError] = useState(), [miss, setMiss] = useState(false), [busy, setBusy] = useState(false)
  const send = async e => {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.target))
    if (!f.score) { setMiss(true); e.target.querySelector('[name=score]').focus(); return }
    setBusy(true)
    try {
      await call(`/orders/${o.id}/deliver`, { method: 'POST', body: { delivered_quantity: +f.quantity, score: +f.score, note: f.note } })
      location.hash = `#/commande/${o.id}`
    } catch (err) { setError(err); setBusy(false) }
  }
  const missing = o.last?.plants_missing
  return (
    <form className="panel" onSubmit={send}>
      {missing > 0 && <div className="alert" style={{ margin: '0 0 24px' }}><b>Il manque encore {about(o.last)}{count(missing, 'plant')}.</b> Vous pouvez terminer quand même.</div>}
      <div className="f"><label htmlFor="quantity">Plants livrés au client</label><input id="quantity" name="quantity" type="number" min="0" required defaultValue={Math.min(o.quantity, o.last?.plants ?? 0)} /></div>
      <fieldset className="f"><legend>Votre note pour cette commande</legend>
        <div className="score">{SCORES.map((t, i) => <label key={t}><input type="radio" name="score" value={i + 1} onChange={() => setMiss(false)} />{i + 1}, {t}</label>)}</div>
        {miss && <p className="err" role="alert">Choisissez une note de 1 à 5.</p>}</fieldset>
      <div className="f"><label htmlFor="note">Remarques</label><textarea id="note" name="note" rows={4} maxLength={2000} placeholder="Qualité des graines, arrosage, retard, avis du client" />
        <p className="soft">La note et les remarques sont gardées. Elles serviront plus tard à donner des conseils.</p></div>
      <p className="soft" style={{ marginBottom: 12 }}>Le code QR ne marchera plus après.</p>
      {error && <Problem error={error} />}
      <button className="btn main" disabled={busy}>Terminer la commande</button>
    </form>
  )
}

export default function Finish({ args: [id] }) {
  const get = useGet(`/orders/${id}`)
  return <Wait get={get}>{o => <Page title="Terminer la commande" back={[`#/commande/${id}`, title(o)]}>{o.delivered_on ? <p>Cette commande est déjà terminée.</p> : <Form order={o} />}</Page>}</Wait>
}
