import { useState } from 'react'
import { useGet } from '../api'
import { capital, decimal, number } from '../format'
import { Page, Wait } from '../parts'

const Name = ({ o }) => <>{capital(o.species)}, {o.customer_name}</>

function View({ r }) {
  const [broken, setBroken] = useState(false), video = r.video && !broken
  const s = r.sensors
  return (
    <div className="live">
      <div>
        {video ? <img src={`/live/${encodeURIComponent(r.device)}`} alt="Vidéo du chariot" onError={() => setBroken(true)} />
          : r.last_photo ? <img src={`/scans/${r.last_photo}/photo`} alt="Dernier plateau photographié" />
            : <p>Pas encore d’image pour cette commande.</p>}
        <p className="soft" style={{ marginTop: 8 }}>{video ? 'Vidéo du chariot' : r.last_photo ? 'Dernière photo reçue. Cet appareil n’envoie pas de vidéo.' : ''}</p>
      </div>
      <section className="panel">
        <h2>Maintenant</h2>
        <p><b><Name o={r.order} /></b></p>
        <p>{r.tray ? `Plateau ${r.tray} sur ${r.trays}` : `${r.trays} plateaux à photographier`}</p>
        <p className="soft">{[s.air_temperature != null && `${decimal(s.air_temperature)} °C`, s.air_humidity != null && `${number(s.air_humidity)} % d’humidité`].filter(Boolean).join(', ')}</p>
        {r.done.length > 0 && <><h2 className="gap">Déjà vues</h2>{r.done.map(o => <p key={o.id} style={{ padding: '4px 0' }}><a href={`#/commande/${o.id}`}><Name o={o} /></a></p>)}</>}
        {r.next.length > 0 && <><h2 className="gap">À venir</h2>{r.next.map(o => <p key={o.id}><Name o={o} /></p>)}</>}
      </section>
    </div>
  )
}

export default function Live() {
  const round = useGet('/round', 2)
  return (
    <Page title="Tournée en direct" back={['#/', 'Aujourd’hui']}>
      <Wait get={round}>{({ running }) => running ? <View key={String(running.video)} r={running} />
        : <p>Pas de tournée en ce moment. L’image est disponible seulement quand le chariot est en tournée.</p>}</Wait>
    </Page>
  )
}
