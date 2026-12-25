import { useGet } from '../api'
import { capital, dayNumber, decimal, longDate, month, number, shortDate, today } from '../format'
import { Chart, DayFacts, degrees, DeliveredTable, Facts, Page, Seg, share, Table, Wait } from '../parts'

const Turn = ({ kind, title, before, after }) => (
  <div className="turn" style={{ justifyContent: 'start', gap: 6, margin: '18px 0 10px' }}>
    {before && <a className="btn" href={`#/bilan/${kind}/${before}`} aria-label="Précédent">‹</a>}
    <h2 style={{ margin: before ? '0 8px' : 0 }}>{title}</h2>
    {after && <a className="btn" href={`#/bilan/${kind}/${after}`} aria-label="Suivant">›</a>}
  </div>
)
const score = v => v == null ? null : decimal(v) + ' / 5'
const delivered = n => ['truck', number(n), n > 1 ? 'commandes livrées' : 'commande livrée']

const OneDay = ({ day }) => <Wait get={useGet(`/days/${day}`)}>{x => <>
  {x.orders.length ? <section className="panel"><DayFacts totals={x.totals} /><p style={{ marginTop: 14 }}><a href={`#/jour/${day}`}>Voir le détail par commande</a></p></section> : <p>Pas de tournée ce jour-là.</p>}
  <section className="panel gap"><h2>Livraisons du jour</h2><DeliveredTable orders={x.delivered} /></section>
</>}</Wait>

const OneMonth = ({ period }) => <Wait get={useGet(`/summary/${period}`)}>{s => {
  const of = key => s.days.map(d => ({ x: dayNumber(d.day), name: shortDate(d.day), v: d[key] })), all = s.days.map(d => d.air_temperature).filter(v => v != null)
  return <>
    <section className="panel">
      <Facts items={[['cart', number(s.rounds), s.rounds > 1 ? 'jours de tournée' : 'jour de tournée'], ['plant', number(Math.max(0, s.days.reduce((n, d) => n + d.new_plants, 0))), 'plants levés'],
        delivered(s.delivered.length), ['star', score(s.score), 'note moyenne'], ['temperature', all.length ? degrees(all.reduce((a, b) => a + b) / all.length) : null, 'température moyenne']]} />
      <div className="charts">
        <Chart wide bars height={220} title="Nouveaux plants levés par jour" icon="plant" unit="plants" points={of('new_plants').map(p => ({ ...p, v: Math.max(0, p.v) }))} />
        {all.length > 0 && <Chart one title="Température moyenne" icon="temperature" unit="°C" fromZero={false} points={of('air_temperature')} />}
        {s.days.some(d => d.air_humidity != null) && <Chart title="Humidité moyenne" icon="humidity" unit="%" fromZero={false} points={of('air_humidity')} />}
      </div>
    </section>
    <section className="panel gap"><h2>Commandes livrées</h2><DeliveredTable orders={s.delivered} /></section>
  </>
}}</Wait>

const MONTHS = ['jan.', 'fév.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.']

const OneYear = ({ period }) => <Wait get={useGet(`/summary/${period}`)}>{s => <>
  <section className="panel">
    <Facts items={[['plant', number(s.delivered.reduce((n, o) => n + (o.delivered_quantity || 0), 0)), 'plants livrés'], delivered(s.delivered.length), ['star', score(s.score), 'note moyenne']]} />
    <div className="charts"><Chart wide bars height={240} title="Plants livrés par mois" icon="truck" unit="plants" points={MONTHS.map((name, i) => ({ x: i, name, v: s.months[`${period}-${String(i + 1).padStart(2, '0')}`]?.plants || 0 }))} /></div>
  </section>
  <section className="panel gap"><h2>Par espèce, commandes livrées</h2>{s.species.length
    ? <Table heads={[['Espèce'], ['Commandes', 1], ['Levée moyenne', 1], ['Note moyenne', 1]]} rows={s.species.map(x => [capital(x.name), x.orders, share(x.rate), score(x.score)])} />
    : <p className="soft">Aucune commande livrée sur cette période.</p>}</section>
</>}</Wait>

export default function Summary({ args: [kind = 'mois', asked] }) {
  const get = useGet('/days'), now = today()
  const length = { jour: 10, mois: 7, annee: 4 }[kind] || 7, period = (asked || now).slice(0, length)
  const list = [...new Set([...(get.data || []).map(d => d.day), now].map(d => d.slice(0, length)))].sort()
  const near = { before: list.filter(x => x < period).at(-1), after: list.find(x => x > period) }
  const View = { jour: () => <OneDay day={period} />, annee: () => <OneYear period={period} /> }[kind] || (() => <OneMonth period={period} />)
  return (
    <Page title="Bilan">
      <Seg value={kind} items={[['jour', 'Jour', '#/bilan/jour'], ['mois', 'Mois', '#/bilan/mois'], ['annee', 'Année', '#/bilan/annee']]} />
      <Turn kind={kind} title={kind === 'jour' ? capital(longDate(period)) : kind === 'annee' ? period : month(period)} {...near} />
      {View()}
    </Page>
  )
}
