import { useState } from 'react'
import { call, useGet } from '../api'
import { today } from '../format'
import { Page, Problem } from '../parts'

const Field = ({ label, help, ...p }) => <div className="f"><label>{label}<input {...p} /></label>{help && <p className="soft">{help}</p>}</div>

export default function NewOrder() {
  const species = useGet('/species'), [error, setError] = useState(), [busy, setBusy] = useState(false)
  const [name, setName] = useState(''), [days, setDays] = useState(''), [rate, setRate] = useState('')
  const known = s => species.data?.find(x => x.name === s.trim().toLowerCase())
  const pick = e => {
    setName(e.target.value)
    const k = known(e.target.value)
    if (k?.expected_days) { setDays(k.expected_days); setRate(Math.round(100 * k.expected_rate)) }
  }
  const send = async e => {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.target)), k = known(name)
    setBusy(true)
    try {
      if (days && rate && !(k?.expected_days === +days && Math.round(100 * k.expected_rate) === +rate))
        await call(`/species/${encodeURIComponent(name.trim())}`, { method: 'PUT', body: { expected_days: +days, expected_rate: rate / 100 } })
      const o = await call('/orders', { method: 'POST', body: {
        customer: { name: f.customer, phone: f.phone, address: f.address || null }, species: name, variety: f.variety || null, seed_source: f.seed_source,
        quantity: +f.quantity, wanted: f.wanted || null, sown_on: f.sown_on, due_on: f.due_on || null, expected_trays: +f.trays,
      } })
      location.hash = `#/code/${o.id}`
    } catch (err) { setError(err); setBusy(false) }
  }
  return (
    <Page title="Nouvelle commande" back={['#/commandes', 'Commandes']}>
      <form className="panel" onSubmit={send}>
        <h2>Client</h2>
        <div className="formgrid">
          <Field label="Nom" name="customer" required pattern=".*\S.*" autoComplete="off" />
          <Field label="Téléphone" name="phone" type="tel" required minLength={3} autoComplete="off" />
          <Field label="Adresse" name="address" autoComplete="off" />
        </div>
        <h2>Plants</h2>
        <div className="formgrid">
          <Field label="Espèce" value={name} onChange={pick} list="species" required pattern=".*\S.*" autoComplete="off" />
          <datalist id="species">{species.data?.map(s => <option key={s.name} value={s.name} />)}</datalist>
          <Field label="Variété" name="variety" autoComplete="off" />
          <Field label="Nombre de plants commandés" name="quantity" type="number" min="1" required />
          <Field label="Ce que le client veut recevoir" name="wanted" placeholder="Plants de 2 à 4 feuilles" autoComplete="off" />
          <fieldset className="f"><legend>Qui apporte les graines ?</legend><div className="score">
            <label><input type="radio" name="seed_source" value="customer" required />Le client</label>
            <label><input type="radio" name="seed_source" value="nursery" />La pépinière</label>
          </div></fieldset>
          <Field label="Nombre de plateaux" name="trays" type="number" min="1" required help="Il sert à voir si un code QR a été oublié pendant la tournée." />
          <Field label="Semée le" name="sown_on" type="date" defaultValue={today()} required />
          <Field label="À livrer le" name="due_on" type="date" />
        </div>
        <h2>Ce qu’on attend de cette espèce</h2>
        <div className="formgrid">
          <Field label="Jours pour lever" type="number" min="1" value={days} onChange={e => setDays(e.target.value)} required={!!rate} help="Avant ce délai, aucune alerte." />
          <Field label="Graines qui lèvent, en %" type="number" min="1" max="100" value={rate} onChange={e => setRate(e.target.value)} required={!!days} />
        </div>
        {error && <Problem error={error} />}
        <button className="btn main" disabled={busy}>Créer la commande</button>
      </form>
    </Page>
  )
}
