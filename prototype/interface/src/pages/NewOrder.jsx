import { useState } from 'react'
import { call, useGet } from '../api'
import { title, today } from '../format'
import { Page, Problem, Wait } from '../parts'

const Field = ({ label, help, ...p }) => <div className="f"><label>{label}<input {...p} /></label>{help && <p className="soft">{help}</p>}</div>

function Form({ order: o }) {
  const species = useGet('/species'), [error, setError] = useState(), [busy, setBusy] = useState(false)
  const [name, setName] = useState(o?.species ?? ''), [days, setDays] = useState(o?.expected_days ?? ''), [rate, setRate] = useState(o?.expected_rate ? Math.round(100 * o.expected_rate) : '')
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
      const saved = await call(o ? `/orders/${o.id}` : '/orders', { method: o ? 'PUT' : 'POST', body: {
        customer: { name: f.customer, phone: f.phone, address: f.address || null }, species: name, variety: f.variety || null, seed_source: f.seed_source,
        quantity: +f.quantity, wanted: f.wanted || null, sown_on: f.sown_on, due_on: f.due_on || null, expected_trays: +f.trays, seeds_planted: +f.seeds,
      } })
      location.hash = o ? `#/commande/${o.id}` : `#/code/${saved.id}`
    } catch (err) { setError(err); setBusy(false) }
  }
  return (
      <form className="panel" onSubmit={send}>
        <h2>Client</h2>
        <div className="formgrid">
          <Field label="Nom" name="customer" defaultValue={o?.customer_name} required pattern=".*\S.*" autoComplete="off" />
          <Field label="Téléphone" name="phone" type="tel" defaultValue={o?.customer_phone} required minLength={3} autoComplete="off" />
          <Field label="Adresse" name="address" defaultValue={o?.customer_address} autoComplete="off" />
        </div>
        <h2>Plants</h2>
        <div className="formgrid">
          <Field label="Espèce" value={name} onChange={pick} list="species" required pattern=".*\S.*" autoComplete="off" />
          <datalist id="species">{species.data?.map(s => <option key={s.name} value={s.name} />)}</datalist>
          <Field label="Variété" name="variety" defaultValue={o?.variety} autoComplete="off" />
          <Field label="Nombre de plants commandés" name="quantity" type="number" min="1" defaultValue={o?.quantity} required />
          <Field label="Nombre de graines semées" name="seeds" type="number" min="1" defaultValue={o?.seeds_planted} required help="Pour tous les plateaux, une graine par alvéole." />
          <Field label="Ce que le client veut recevoir" name="wanted" defaultValue={o?.wanted} placeholder="Plants de 2 à 4 feuilles" autoComplete="off" />
          <fieldset className="f"><legend>Qui apporte les graines ?</legend><div className="score">
            <label><input type="radio" name="seed_source" value="customer" defaultChecked={o?.seed_source === 'customer'} required />Le client</label>
            <label><input type="radio" name="seed_source" value="nursery" defaultChecked={o?.seed_source === 'nursery'} />La pépinière</label>
          </div></fieldset>
          <Field label="Nombre de plateaux" name="trays" type="number" min="1" defaultValue={o?.expected_trays} required help="Il sert à voir si un code QR a été oublié pendant la tournée." />
          <Field label="Semée le" name="sown_on" type="date" defaultValue={o?.sown_on ?? today()} required />
          <Field label="À livrer le" name="due_on" type="date" defaultValue={o?.due_on} />
        </div>
        <h2>Ce qu’on attend de cette espèce</h2>
        <div className="formgrid">
          <Field label="Jours pour lever" type="number" min="1" value={days} onChange={e => setDays(e.target.value)} required={!!rate} help="Avant ce délai, aucune alerte." />
          <Field label="Graines qui lèvent, en %" type="number" min="1" max="100" value={rate} onChange={e => setRate(e.target.value)} required={!!days} />
        </div>
        {error && <Problem error={error} />}
        <button className="btn main" disabled={busy}>{o ? 'Enregistrer' : 'Créer la commande'}</button>
      </form>
  )
}

export default function NewOrder({ args: [id] }) {
  return id ? <Edit id={id} /> : <Page title="Nouvelle commande" back={['#/commandes', 'Commandes']}><Form /></Page>
}
function Edit({ id }) {
  const get = useGet(`/orders/${id}`)
  return <Wait get={get}>{o => <Page title="Corriger la commande" back={[`#/commande/${id}`, title(o)]}>{o.delivered_on ? <p>Cette commande est déjà livrée : elle ne change plus.</p> : <Form order={o} />}</Page>}</Wait>
}
