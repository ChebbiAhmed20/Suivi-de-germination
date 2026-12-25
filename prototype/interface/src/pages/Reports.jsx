import { useState } from 'react'
import { useGet } from '../api'
import { title, today } from '../format'
import { Page, Problem } from '../parts'

// 2026-12-24 -> 2026-W52: a week belongs to the year of its Thursday
function week(day) {
  const d = new Date(day + 'T12:00Z')
  d.setUTCDate(d.getUTCDate() + 4 - (d.getUTCDay() || 7))
  return `${d.getUTCFullYear()}-W${String(Math.ceil(((d - Date.UTC(d.getUTCFullYear(), 0, 1)) / 864e5 + 1) / 7)).padStart(2, '0')}`
}
const KINDS = [['day', 'Un jour'], ['week', 'Une semaine'], ['month', 'Un mois'], ['order', 'Une commande']]

export default function Reports() {
  const orders = useGet('/orders?delivered=true'), [kind, setKind] = useState('week'), [day, setDay] = useState(today()), [order, setOrder] = useState('')
  const make = e => {
    e.preventDefault()
    location.hash = kind === 'order' ? `#/rapport/${order}` : `#/periode/${{ day, week: week(day), month: day.slice(0, 7) }[kind]}`
  }
  return (
    <Page title="Rapports">
      <form className="panel" onSubmit={make}>
        <fieldset className="f"><legend>Rapport sur</legend><div className="score">{KINDS.map(([k, t]) => <label key={k}><input type="radio" name="kind" checked={kind === k} onChange={() => setKind(k)} />{t}</label>)}</div></fieldset>
        {kind === 'order'
          ? <div className="f"><label>Commande<select required value={order} onChange={e => setOrder(e.target.value)} style={{ display: 'block', marginTop: 6 }}><option value="">choisir</option>
            {orders.data?.map(o => <option key={o.id} value={o.id}>{title(o)}, {o.id}</option>)}</select></label></div>
          : <div className="f"><label>{{ day: 'Jour', week: 'Un jour de la semaine', month: 'Un jour du mois' }[kind]}<input type="date" required max={today()} value={day} onChange={e => setDay(e.target.value)} /></label></div>}
        {orders.error && <Problem error={orders.error} retry={orders.reload} />}
        <button className="btn main">Faire le rapport</button>
        <p className="soft" style={{ marginTop: 14 }}>Le rapport est calculé maintenant et n’est pas gardé. Enregistrez-le en PDF si vous voulez une copie.</p>
      </form>
    </Page>
  )
}
