import { useGet } from '../api'
import { date, number, title, today } from '../format'
import { degrees, Facts, mm, Page, percent, share, Wait } from '../parts'
import { Client, Count, Curves, Estimate, Photos, Verdict } from './Order'

const mean = list => { const v = list.filter(x => x != null); return v.length ? v.reduce((a, b) => a + b) / v.length : null }
const save = async () => { // a photo that is still loading would be missing in the PDF
  await Promise.allSettled([...document.images].map(i => i.decode()))
  print()
}

export default function Report({ args: [id] }) {
  const get = useGet(`/orders/${id}`), unsure = useGet(`/orders/${id}/unsure`)
  return <div className="report"><Wait get={get}>{o => <>
    <div className="btns noprint" style={{ marginBottom: 18 }}><a className="btn" href={`#/commande/${id}`}>‹ Revenir à la commande</a><button className="btn main" onClick={save}>Enregistrer en PDF</button></div>
    <article className="panel">
      <Page title={`Rapport : ${title(o)}`}>
        <p className="soft">Commande {o.id}, rapport du {date(today(), { day: 'numeric', month: 'long', year: 'numeric' })}</p>
        <h2>Résultat</h2>
        <Count order={o} /><Verdict order={o} /><Estimate last={o.last} />
        {o.last && <Facts items={[['rate', share(o.last.rate), 'taux de levée'], ['height', mm(o.last.plant_height), 'hauteur moyenne'],
          ['temperature', degrees(mean(o.days.map(d => d.air_temperature))), 'température moyenne'], ['humidity', percent(mean(o.days.map(d => d.air_humidity))), 'humidité moyenne']]} />}
        <h2>Client et commande</h2><Client order={o} />
        {o.last && <><h2>Évolution</h2><Curves days={o.days} /></>}
        {o.trays.length > 0 && <div className="block"><h2>Photos du {date(o.last.day)}</h2><Photos trays={o.trays} /></div>}
        {!o.delivered_on && unsure.data?.total > 0 && <div className="block"><h2>Alvéoles douteuses : {number(unsure.data.total)}</h2>
          <div className="cells">{unsure.data.cells.map(c => <div className="cell" key={`${c.scan_id}/${c.row}/${c.col}`}><img src={`/scans/${c.scan_id}/cells/${c.row}/${c.col}`} alt="" />
            <span className="soft">Plateau {c.position}, rang {c.row}, colonne {c.col}</span></div>)}</div></div>}
      </Page>
    </article>
  </>}</Wait></div>
}
