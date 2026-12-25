import { useGet } from '../api'
import { capital, count, date, longDate, month, number, today } from '../format'
import { Facts, NoData, NoteList, Page, share, Table, Wait } from '../parts'
import { save } from './Report'

const long = d => date(d, { day: 'numeric', month: 'long', year: 'numeric' })
const name = r => r.kind === 'day' ? longDate(r.start) : r.kind === 'month' ? month(r.start.slice(0, 7)).toLowerCase() : `semaine du ${date(r.start)} au ${long(r.end)}`
const WORDS = { no_data: 'pas de données', growing: 'trop tôt pour juger', reached: 'quantité atteinte' }
const Order = ({ l }) => <a href={`#/commande/${l.order_id}`}>{capital(l.species)}, {l.customer_name}</a>
const missing = l => l.judged && l.missing ? <span className={l.level === 'near' ? undefined : 'warn'}>il manque {l.estimated && 'environ '}{number(l.missing)}</span> : WORDS[l.level]

function Body({ r }) {
  const t = r.totals
  if (!t.orders) return <p className="big">Je n’ai aucune donnée pour cette période.</p>
  return <>
    <p className="big">{t.judged ? `${number(t.reached)} ${t.reached > 1 ? 'commandes ont' : 'commande a'} atteint la quantité, sur ${number(t.judged)} ${t.judged > 1 ? 'jugées' : 'jugée'}` : 'Trop tôt pour juger ces commandes'}</p>
    <Facts items={[['list', number(t.orders), t.orders > 1 ? 'commandes en tout' : 'commande en tout'], ['rate', share(t.rate), 'taux de levée'],
      t.delivered > 0 && ['truck', number(t.delivered), t.delivered > 1 ? 'livrées' : 'livrée'], ['cart', number(r.rounds), r.rounds > 1 ? 'jours de tournée' : 'jour de tournée']]} />
    <h2>À surveiller</h2>
    {r.act.length ? r.act.map(l => <div className="alert" key={l.order_id} style={{ margin: '0 0 10px' }}>
      <b><Order l={l} /> : il manque {l.estimated && 'environ '}{count(l.missing, 'plant')} sur {number(l.quantity)}.</b> {l.reason} {!l.delivered_on && l.due_on && `Livraison le ${date(l.due_on)}.`}</div>)
      : <p>Aucune commande loin de sa quantité.</p>}
    {r.to_check.length > 0 && <p className="warn">{count(r.to_check.length, 'tournée')} à vérifier : {r.to_check.map(p => `${p.order_id} le ${date(p.day)}`).join(', ')}. Ces chiffres ne sont pas comptés.</p>}
    {r.conclusions.length > 0 && <div className="block"><h2>À retenir</h2><ul className="says">{r.conclusions.map(c => <li key={c}>{c}</li>)}</ul></div>}
    <h2>Commandes</h2>
    <Table heads={[['Commande'], ['Demandés', 1], ['Semées', 1], ['Levées', 1], ['Vides', 1], ['Douteuses', 1], ['Résultat', 1]]} rows={r.orders.map(l => [
      <><Order l={l} /><br /><span className="soft">{l.order_id}</span></>, number(l.quantity), l.seeds_planted && number(l.seeds_planted), l.plants != null && number(l.plants), l.empty != null && number(l.empty), l.unsure != null && number(l.unsure), missing(l)].map(v => v === false ? null : v))} />
    <div className="block"><h2>Par espèce</h2>
      <Table heads={[['Espèce'], ['Commandes', 1], ['Levée', 1], ['Levée attendue', 1]]} rows={r.species.map(s => [capital(s.name), number(s.orders), s.rate == null ? 'trop tôt' : share(s.rate), share(s.expected_rate)])} /></div>
    {r.notes.length > 0 && <div className="block"><h2>Notes</h2><NoteList notes={r.notes.map(n => ({ ...n, showOrder: true }))} /></div>}
    {r.no_data_days.length > 0 && <div className="block"><h2>Jours sans données</h2><NoData days={r.no_data_days} what="donnée" /></div>}
  </>
}

export default function Period({ args: [period] }) {
  const get = useGet(`/reports/${encodeURIComponent(period)}`)
  return <div className="report"><Wait get={get}>{r => <>
    <div className="btns noprint" style={{ marginBottom: 18 }}><a className="btn" href="#/rapports">‹ Autre rapport</a>{r.totals.orders > 0 && <button className="btn main" onClick={save}>Enregistrer en PDF</button>}</div>
    <article className="panel"><Page title={`Rapport : ${name(r)}`}><p className="soft">Fait le {long(today())}</p><Body r={r} /></Page></article>
  </>}</Wait></div>
}
