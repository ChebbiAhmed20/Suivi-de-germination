import { useState } from 'react'
import { useGet } from '../api'
import { capital, longDate, month, time, today } from '../format'
import { DayFacts, isLow, OrderRows, Page, Wait } from '../parts'

export const hours = rounds => rounds.map(r => r.ended_at ? `de ${time(r.started_at)} à ${time(r.ended_at)}` : `depuis ${time(r.started_at)}`).join(', puis ')

function Cart({ data: { running: r, unfinished, last } }) {
  return (
    <section className="panel" aria-label="Chariot">
      <div className="cart">
        <i className={`dot ${r ? 'on' : ''}`} />
        <div>
          <b>{r ? 'Le chariot est en tournée' : 'Pas de tournée en ce moment'}</b>
          <p className="soft">{r ? `Depuis ${time(r.started_at)}. Commande ${r.done.length + 1} sur ${r.done.length + 1 + r.next.length}.`
            : unfinished ? `La tournée de ${time(unfinished.started_at)} n’a pas été terminée sur l’appareil.` : 'La prochaine apparaîtra ici dès que le chariot démarre.'}</p>
        </div>
        {r && <a className="btn main" href="#/direct">Voir en direct</a>}
      </div>
      {last && <div className="last">
        <p><b>Dernière tournée terminée :</b> {longDate(last.day)}, {hours(last.rounds.filter(x => x.ended_at))}. <a href={`#/jour/${last.day}`}>Voir cette journée</a></p>
        <DayFacts totals={last.totals} />
      </div>}
    </section>
  )
}

function Calendar({ days }) {
  const now = today(), found = new Map(days.map(d => [d.day, d.problem]))
  const [shown, show] = useState(now.slice(0, 7)), [y, m] = shown.split('-').map(Number)
  const move = by => { const d = new Date(y, m - 1 + by, 1, 12); show(d.toLocaleDateString('sv-SE').slice(0, 7)) }
  const first = days[0]?.day.slice(0, 7) ?? shown
  return (
    <section className="panel" aria-label="Calendrier">
      <div className="turn">
        <button className="sq" aria-label="Mois précédent" disabled={shown <= first} onClick={() => move(-1)}>‹</button>
        <h2>{month(shown)}</h2>
        <button className="sq" aria-label="Mois suivant" disabled={shown >= now.slice(0, 7)} onClick={() => move(1)}>›</button>
      </div>
      <div className="cal">
        {['lun', 'mar', 'mer', 'jeu', 'ven', 'sam', 'dim'].map(d => <span key={d}>{d}</span>)}
        {Array.from({ length: (new Date(y, m - 1, 1).getDay() + 6) % 7 }, (_, i) => <i key={i} />)}
        {Array.from({ length: new Date(y, m, 0).getDate() }, (_, i) => {
          const day = `${shown}-${String(i + 1).padStart(2, '0')}`, is = day === now ? 'now ' : ''
          return found.has(day)
            ? <a key={day} className={is + (found.get(day) ? 'bad' : '')} href={`#/jour/${day}`} aria-label={longDate(day) + (found.get(day) ? ', un problème à voir' : '')}>{i + 1}</a>
            : <em key={day} className={is}>{i + 1}</em>
        })}
      </div>
      <div className="key"><span><i />Tournée faite</span><span><i className="bad" />Problème à voir</span></div>
    </section>
  )
}

const rank = o => isLow(o) || o.state === 'to_check' ? 0 : 1

export default function Today() {
  const round = useGet('/round', 5), orders = useGet('/orders', 60), days = useGet('/days', 60)
  return (
    <Page title={capital(longDate(today()))}>
      <Wait get={round}>{data => <Cart data={data} />}</Wait>
      <div className="two">
        <section className="panel flush">
          <div className="head"><h2>Commandes en cours</h2></div>
          <Wait get={orders}>{list => list.length ? <OrderRows orders={[...list].sort((a, b) => rank(a) - rank(b))} />
            : <p style={{ padding: '10px 22px 22px' }}>Aucune commande en cours. <a href="#/nouvelle">Créer une commande</a></p>}</Wait>
        </section>
        <Wait get={days}>{list => <Calendar days={list} />}</Wait>
      </div>
    </Page>
  )
}
