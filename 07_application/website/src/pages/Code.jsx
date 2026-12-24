import { useGet } from '../api'
import { count, date, title } from '../format'
import { Page, Wait } from '../parts'

export default function Code({ args: [id] }) {
  const get = useGet(`/orders/${id}`)
  return <Wait get={get}>{o => (
    <div className="qr">
      <Page title={title(o)}>
        <section className="panel">
          <img src={`/orders/${id}/qr.png`} alt={`Code QR de la commande ${o.id}`} />
          <p><b>{o.id}</b></p>
          <p>{count(o.expected_trays, 'plateau', 'plateaux')}, semés le {date(o.sown_on)}</p>
        </section>
      </Page>
      <p className="noprint soft" style={{ margin: '16px 0' }}>À placer devant les plateaux de cette commande. Le code est valable jusqu’à la livraison.</p>
      <div className="btns noprint" style={{ justifyContent: 'center' }}><a className="btn" href={`#/commande/${id}`}>Voir la commande</a><button className="btn main" onClick={() => print()}>Imprimer le code QR</button></div>
    </div>
  )}</Wait>
}
