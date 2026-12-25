import { useEffect, useRef, useState } from 'react'
import { call, useGet } from '../api'
import { about, count, date, dayNumber, decimal, longDate, number, shortDate, title } from '../format'
import { Bar, Chart, degrees, Facts, isLow, mm, Notes, Page, percent, Problem, share, Table, Wait } from '../parts'

export const Count = ({ order: o }) => <><p className="big">{o.last ? <>{about(o.last) && 'Environ '}{number(o.last.plants ?? 0)} plants comptés</> : 'Pas encore de comptage'} sur {number(o.quantity)} commandés</p><Bar order={o} /></>

export function Verdict({ order: o }) {
  const d = o.last
  if (o.state === 'delivered') return <div className="alert ok"><b>Livrée le {date(o.delivered_on)}{o.delivered_quantity != null && `, ${count(o.delivered_quantity, 'plant')}`}.</b> {o.score && `Note : ${o.score} sur 5.`} {o.closing_note}</div>
  if (!d) return <div className="alert ok"><b>Cette commande n’a pas encore été photographiée.</b> Son <a href={`#/code/${o.id}`}>code QR</a> doit être devant ses plateaux.</div>
  const gap = o.others_temperature == null || d.air_temperature == null ? 0 : d.air_temperature - o.others_temperature
  const weather = Math.abs(gap) >= 3 && ` Il fait ${decimal(d.air_temperature)} °C près de ces plateaux, contre ${decimal(o.others_temperature)} °C près des autres.`
  if (!o.due) return <div className="alert ok"><b>Trop tôt pour juger.</b> {o.expected_days ? `Cette espèce lève en ${o.expected_days} jours environ, on en est au jour ${d.age_days}.` : `On en est au jour ${d.age_days}.`}{weather}</div>
  if (d.plants_missing) return <div className="alert"><b>Il manque {about(d)}{count(d.plants_missing, 'plant')} pour le client.</b>{o.due_on && ` Livraison le ${date(o.due_on)}.`}{weather}</div>
  return <div className="alert ok"><b>La quantité commandée est atteinte.</b> {count(d.plants - o.quantity, 'plant')} de réserve.{o.state === 'late' && ' La levée est plus faible que prévu pour cette espèce.'}{weather}</div>
}

// What the supervisor planted, against what the program saw.
export const Cells = ({ line: l, more = [] }) => <>
  <Facts items={[['list', l.seeds_planted && number(l.seeds_planted), 'graines semées'], ['tray', l.cells && number(l.cells), 'alvéoles vues'],
    ['plant', l.plants == null ? null : number(l.plants), 'levées'], ['tray', l.empty == null ? null : number(l.empty), 'vides'], l.unsure > 0 && ['warning', number(l.unsure), 'douteuses'], ...more]} />
  {l.mismatch && <p className="warn" style={{ marginTop: 12 }}>{number(l.cells)} alvéoles vues pour {number(l.seeds_planted)} semées : vérifiez le nombre de graines ou les plateaux photographiés.</p>}
</>

export const Estimate = ({ last: d }) => d && d.trays_counted < d.trays_seen ? <p className="soft" style={{ marginTop: 12 }}>{d.trays_counted} plateaux comptés sur {d.trays_seen}. Le reste est estimé.</p> : null

export function Curves({ days }) {
  const of = key => days.map(d => ({ x: dayNumber(d.day), name: shortDate(d.day), v: d[key] })), has = key => days.some(d => d[key] != null)
  return <>
    <div className="charts">
      <Chart wide height={250} title="Plants levés" icon="plant" unit="plants" points={of('plants')} goal={days.at(-1)?.quantity} />
      <Chart bars title="Nouveaux plants par tournée" icon="plant" unit="plants" points={of('new_plants').map(p => ({ ...p, v: p.v == null ? null : Math.max(0, p.v) }))} />
      {has('plant_height') && <Chart title="Hauteur moyenne des plants" icon="height" unit="mm" points={of('plant_height')} />}
      {has('air_temperature') && <Chart one title="Température près des plateaux" icon="temperature" unit="°C" fromZero={false} points={of('air_temperature')} />}
      {has('air_humidity') && <Chart title="Humidité près des plateaux" icon="humidity" unit="%" fromZero={false} points={of('air_humidity')} />}
    </div>
    {!has('air_temperature') && !has('air_humidity') && <p className="soft" style={{ marginTop: 12 }}>Température et humidité : pas de données.</p>}
  </>
}

export const Client = ({ order: o }) => (
  <dl className="info">
    <dt>Client</dt><dd>{[o.customer_name, o.customer_phone, o.customer_address].filter(Boolean).join(', ')}</dd>
    <dt>Ce qu’il veut</dt><dd>{count(o.quantity, 'plant')}. {o.wanted}</dd>
    {o.variety && <><dt>Variété</dt><dd>{o.variety}</dd></>}
    <dt>Graines</dt><dd>{o.seed_source === 'customer' ? 'apportées par le client' : 'fournies par la pépinière'}</dd>
    <dt>Semée le</dt><dd>{date(o.sown_on)}, {count(o.expected_trays, 'plateau', 'plateaux')}</dd>
    {o.due_on && <><dt>À livrer le</dt><dd>{date(o.due_on)}</dd></>}
  </dl>
)

const Picture = ({ tray: t, width }) => <img src={`/scans/${t.scan_id}/picture?width=${width}`} alt={`Plateau ${t.position}${t.counted ? ` : ${t.sprouted} plants levés sur ${t.visible} alvéoles` : ', non compté'}`} />

export function Photos({ trays, all }) {
  const [big, setBig] = useState(null), box = useRef()
  useEffect(() => { if (big) box.current.showModal() }, [big])
  return <>
    <div className="photos">{(all ? trays : trays.slice(0, 4)).map(t => <button key={t.scan_id} onClick={() => setBig(t)} aria-label={`Agrandir le plateau ${t.position}`}><Picture tray={t} width={600} /></button>)}</div>
    <dialog ref={box} onClose={() => setBig(null)}>{big && <Picture tray={big} width={1600} />}<form method="dialog"><button className="btn">Fermer</button></form></dialog>
  </>
}

function Unsure({ id, changed }) {
  const get = useGet(`/orders/${id}/unsure`), [chosen, setChosen] = useState({}), [error, setError] = useState()
  if (!get.data?.total) return null
  const { cells, total } = get.data, name = c => `${c.scan_id}/${c.row}/${c.col}`
  const done = Object.values(chosen).filter(Boolean).length, left = total - done
  const decide = async (c, state) => {
    const next = chosen[name(c)] === state ? null : state
    try {
      await call(`/scans/${c.scan_id}/cells`, { method: 'POST', body: { row: c.row, col: c.col, state: next || 'unsure' } })
      setChosen(x => ({ ...x, [name(c)]: next }))
      setError(null)
      changed()
    } catch (e) { setError(e) }
  }
  return (
    <section className="panel gap">
      <h2>{left ? `${count(left, 'alvéole')} à décider` : 'Toutes les alvéoles sont décidées'}</h2>
      <p className="soft">Le programme hésite sur ces photos. Votre choix corrige le nombre de plants.</p>
      {error && <Problem error={error} />}
      <div className="cells">{cells.map(c => (
        <div className="cell" key={name(c)}>
          <img src={`/scans/${c.scan_id}/cells/${c.row}/${c.col}`} alt={`Alvéole douteuse, plateau ${c.position}, rang ${c.row}, colonne ${c.col}`} />
          <div><span className="soft">Plateau {c.position}, rang {c.row}, colonne {c.col}</span>
            <div className="btns">{[['sprouted', 'Levée'], ['empty', 'Vide']].map(([s, t]) => <button key={s} className="btn" aria-pressed={chosen[name(c)] === s} onClick={() => decide(c, s)}>{t}</button>)}</div>
          </div>
        </div>
      ))}</div>
      {total > cells.length && <p style={{ marginTop: 18 }}><button className="btn" disabled={done < cells.length} onClick={async () => { await get.reload(); setChosen({}) }}>Voir les suivantes</button></p>}
    </section>
  )
}

// A round with a wrong number of trays: usually a QR code that was not read.
function Check({ order: o, pass: p, changed }) {
  const orders = useGet('/orders'), [error, setError] = useState(), more = p.trays > o.expected_trays
  const run = (path, body) => async () => { try { await call(path, { method: 'POST', body }); changed() } catch (e) { setError(e) } }
  const [after, setAfter] = useState(o.expected_trays), [other, setOther] = useState('')
  return (
    <div className="alert">
      <b>Tournée du {date(p.day)} à vérifier : {count(p.trays, 'plateau vu', 'plateaux vus')}, {o.expected_trays} attendus.</b>
      <p>{more ? 'Un code QR n’a sans doute pas été lu. Ces chiffres ne sont pas utilisés tant que vous n’avez pas choisi.' : 'Des plateaux n’ont sans doute pas été photographiés. Ces chiffres ne sont pas utilisés tant que vous n’avez pas choisi.'}</p>
      {more && orders.data && <form className="btns" style={{ alignItems: 'center', margin: '10px 0' }} onSubmit={e => { e.preventDefault(); run(`/passes/${p.id}/split`, { after: +after, qr_code: other })() }}>
        <label style={{ margin: 0 }}>Les plateaux après le n° <input type="number" min="1" max={p.trays - 1} required value={after} onChange={e => setAfter(e.target.value)} style={{ width: 80, display: 'inline-block' }} /></label>
        <label style={{ margin: 0 }}>sont à <select required value={other} onChange={e => setOther(e.target.value)} style={{ width: 'auto', display: 'inline-block' }}>
          <option value="">choisir</option>{orders.data.filter(x => x.id !== o.id).map(x => <option key={x.id} value={x.qr_code}>{title(x)}</option>)}</select></label>
        <button className="btn main">Séparer</button>
      </form>}
      {error && <p className="err">{error.message}</p>}
      <div className="btns" style={{ marginTop: 10 }}>
        <button className="btn" onClick={run(`/passes/${p.id}/decide?good=true`)}>Garder ces chiffres</button>
        <button className="btn" onClick={run(`/passes/${p.id}/decide?good=false`)}>Ignorer cette tournée</button>
      </div>
    </div>
  )
}

export default function Order({ args: [id] }) {
  const get = useGet(`/orders/${id}`, 60), [all, setAll] = useState(false)
  return <Wait get={get}>{o => {
    const d = o.last, open = !o.delivered_on, waiting = o.passes.reduce((n, p) => n + (p.waiting || 0), 0)
    return (
      <Page title={title(o)} back={['#/commandes', 'Commandes']}>
        <section className="panel">
          <div className="sum">
            <div><Count order={o} /></div>
            <div className="btns">
              {open && <a className="btn" href={`#/code/${id}`}>Code QR</a>}
              {d && <a className="btn" href={`#/rapport/${id}`}>Rapport</a>}
              {open && <a className="btn" href={`#/corriger/${id}`}>Corriger</a>}
              {open && <a className={`btn ${['normal', 'late'].includes(o.state) && !isLow(o) ? 'main' : ''}`} href={`#/terminer/${id}`}>Terminer la commande</a>}
            </div>
          </div>
          {open && o.passes.filter(p => p.status === 'to_check').map(p => <Check key={p.id} order={o} pass={p} changed={get.reload} />)}
          <Verdict order={o} />
          <Estimate last={d} />
          {waiting > 0 && <p className="soft" style={{ marginTop: 12 }}>{count(waiting, 'photo')} en attente de comptage.</p>}
          {d && <><p style={{ marginTop: 20 }}><b>Dernier passage :</b> {longDate(d.day)}</p><Facts items={[
            ['rate', share(d.rate), 'taux de levée'], ['plant', d.new_plants == null ? null : number(Math.max(0, d.new_plants)), 'nouveaux plants levés'],
            ['height', mm(d.plant_height), 'hauteur moyenne'], ['temperature', degrees(d.air_temperature), 'température'], ['humidity', percent(d.air_humidity), 'humidité']]} /></>}
        </section>
        {d && <section className="panel gap"><h2>Semé et levé</h2><Cells line={o.now} /></section>}
        {d && open && <Unsure key={d.pass_id} id={id} changed={get.reload} />}
        {d && <section className="panel gap"><h2>Évolution</h2><Curves days={o.days} />
          <details style={{ marginTop: 16 }}><summary>Voir tous les chiffres</summary>
            <Table heads={[['Jour'], ['Plants levés', 1], ['Nouveaux', 1], ['Hauteur', 1], ['Température', 1], ['Humidité', 1]]}
              rows={o.days.map(x => [date(x.day), number(x.plants ?? 0), x.new_plants == null ? '' : number(Math.max(0, x.new_plants)), mm(x.plant_height), degrees(x.air_temperature), percent(x.air_humidity)]).reverse()} />
          </details></section>}
        {o.trays.length > 0 && <section className="panel gap"><h2>Photos du {date(d.day)}</h2><Photos trays={o.trays} all={all} />
          {o.trays.length > 4 && <p style={{ marginTop: 14 }}><button className="btn" onClick={() => setAll(!all)}>{all ? 'Montrer moins' : `Voir les ${o.trays.length} plateaux`}</button></p>}</section>}
        <section className="panel gap"><h2>Client et commande</h2><Client order={o} /></section>
        <section className="panel gap"><h2>Notes</h2><Notes notes={o.notes} path={`/orders/${id}/notes`} changed={get.reload} /></section>
      </Page>
    )
  }}</Wait>
}
