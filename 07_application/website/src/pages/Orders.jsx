import { useState } from 'react'
import { useGet } from '../api'
import { OrderRows, Page, Seg, Wait } from '../parts'

const plain = s => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()

export default function Orders() {
  const get = useGet('/orders?delivered=true', 60), [show, setShow] = useState('now'), [text, setText] = useState('')
  const pick = k => e => { e.preventDefault(); setShow(k) }
  return (
    <Page title="Commandes">
      <div className="tools">
        <Seg value={show} items={[['now', 'En cours'], ['done', 'Livrées'], ['all', 'Toutes']].map(([k, t]) => [k, t, '#/commandes', pick(k)])} />
        <input type="search" placeholder="Chercher un client ou une espèce" aria-label="Chercher un client ou une espèce" value={text} onChange={e => setText(e.target.value)} />
        <a className="btn main" href="#/nouvelle">Nouvelle commande</a>
      </div>
      <Wait get={get}>{orders => {
        const list = orders.filter(o => show === 'all' || (show === 'done') === !!o.delivered_on).filter(o => plain(`${o.species} ${o.customer_name} ${o.id}`).includes(plain(text.trim())))
        return <section className="panel flush">{list.length ? <OrderRows orders={list} /> : <p style={{ padding: 22 }}>{text ? 'Aucune commande ne correspond. Essayez un autre nom ou « Toutes ».' : 'Aucune commande ici.'}</p>}</section>
      }}</Wait>
    </Page>
  )
}
