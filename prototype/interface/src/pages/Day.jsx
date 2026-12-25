import { useGet } from '../api'
import { capital, date, longDate, number } from '../format'
import { DayFacts, degrees, mm, Notes, Page, percent, Table, Wait } from '../parts'
import { hours } from './Today'

const HEADS = [['Commande'], ['Plants levés', 1], ['Nouveaux', 1], ['Hauteur', 1], ['Température', 1], ['Humidité', 1]]

function line({ day: d, ...o }) {
  const lost = d ? d.trays_seen - d.trays_counted : 0
  const note = o.status === 'to_check' ? `À vérifier : ${o.trays} plateaux vus, ${o.expected_trays} attendus`
    : o.status === 'open' ? 'En cours de photographie' : !d ? 'Comptage en cours' : lost ? `${lost} plateau${lost > 1 ? 'x' : ''} non compté${lost > 1 ? 's' : ''}` : ''
  return [
    <><a href={`#/commande/${o.order_id}`}>{capital(o.species)}, {o.customer_name}</a>{note && <><br /><span className={o.status === 'to_check' || lost ? 'warn' : 'soft'}>{note}</span></>}</>,
    d ? `${number(d.plants ?? 0)} / ${number(o.quantity)}` : '', d?.new_plants > 0 ? '+' + number(d.new_plants) : d ? '0' : '', mm(d?.plant_height), degrees(d?.air_temperature), percent(d?.air_humidity),
  ]
}

export default function Day({ args: [day] }) {
  const get = useGet(`/days/${day}`, 30), days = useGet('/days')
  const list = (days.data || []).map(d => d.day), before = list.filter(d => d < day).at(-1), after = list.find(d => d > day)
  return (
    <Page title={/^\d{4}-\d\d-\d\d$/.test(day) ? capital(longDate(day)) : 'Jour inconnu'} back={['#/', 'Aujourd’hui']}>
      <div className="btns" style={{ marginBottom: 18 }}>
        {before && <a className="btn" href={`#/jour/${before}`}>‹ {date(before)}</a>}
        {after && <a className="btn" href={`#/jour/${after}`}>{date(after)} ›</a>}
      </div>
      <Wait get={get}>{x => <>{x.orders.length === 0 ? <p>Pas de données : aucune tournée ce jour-là.</p> : <>
        <section className="panel"><p><b>Tournée {hours(x.rounds)}</b></p><DayFacts totals={x.totals} /></section>
        <section className="panel gap"><h2>Commandes vues</h2><Table heads={HEADS} rows={x.orders.map(line)} /></section>
      </>}
        <section className="panel gap"><h2>Notes du jour</h2><Notes notes={x.notes.map(n => ({ ...n, showOrder: true }))} path={`/days/${day}/notes`} changed={get.reload} /></section>
      </>}</Wait>
    </Page>
  )
}
