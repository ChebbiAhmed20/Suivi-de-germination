import { useGet } from '../api'
import { capital, date, number, title, today } from '../format'
import { degrees, NoData, NoteList, Page, percent, share, Table, Wait } from '../parts'
import { Cells, Client, Count, Curves, Estimate, Photos, Verdict } from './Order'

const mean = list => { const v = list.filter(x => x != null); return v.length ? v.reduce((a, b) => a + b) / v.length : null }
export const save = async () => { // a photo that is still loading would be missing in the PDF
  await Promise.allSettled([...document.images].map(i => i.decode()))
  print()
}

export default function Report({ args: [id] }) {
  const get = useGet(`/orders/${id}`), more = useGet(`/orders/${id}/report`)
  return <div className="report"><Wait get={get}>{o => <Wait get={more}>{r => <>
    <div className="btns noprint" style={{ marginBottom: 18 }}><a className="btn" href={`#/commande/${id}`}>‹ Revenir à la commande</a><button className="btn main" onClick={save}>Enregistrer en PDF</button></div>
    <article className="panel">
      <Page title={`Rapport : ${title(o)}`}>
        <p className="soft">Commande {o.id}, rapport du {date(today(), { day: 'numeric', month: 'long', year: 'numeric' })}</p>
        <h2>Résultat</h2>
        <Count order={o} /><Verdict order={o} /><Estimate last={o.last} />
        {o.last ? <Cells line={r.line} more={[['rate', share(o.last.rate), 'taux de levée'],
          ['temperature', degrees(mean(o.days.map(d => d.air_temperature))), 'température moyenne'], ['humidity', percent(mean(o.days.map(d => d.air_humidity))), 'humidité moyenne']]} />
          : <p>Je n’ai aucune donnée de comptage pour cette commande.</p>}
        {r.conclusions.length > 0 && <div className="block"><h2>À retenir</h2><ul className="says">{r.conclusions.map(c => <li key={c}>{c}</li>)}</ul></div>}
        <div className="block"><h2>Du semis à la livraison</h2>
          <Table heads={[['Étape'], ['Date', 1], ['Jour', 1]]} rows={r.steps.map(s => [s.name, capital(date(s.day)), number(s.age_days)])} /></div>
        <div className="block"><h2>Client et commande</h2><Client order={o} /></div>
        {o.last && <><h2>Évolution</h2><Curves days={o.days} /></>}
        {r.notes.length > 0 && <div className="block"><h2>Notes</h2><NoteList notes={r.notes} /></div>}
        {o.trays.length > 0 && <div className="block"><h2>Photos du {date(o.last.day)}</h2><Photos trays={o.trays} />{o.trays.length > 4 && <p className="soft">4 plateaux montrés sur {number(o.trays.length)}.</p>}</div>}
        {o.last && r.no_data_days.length > 0 && <div className="block"><h2>Jours sans données</h2><NoData days={r.no_data_days} what="donnée" /></div>}
      </Page>
    </article>
  </>}</Wait>}</Wait></div>
}
