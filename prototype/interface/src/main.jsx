import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './style.css'
import { Guard, Page } from './parts'
import { watch } from './journal'
import Today from './pages/Today'
import Live from './pages/Live'
import Day from './pages/Day'
import Orders from './pages/Orders'
import NewOrder from './pages/NewOrder'
import Order from './pages/Order'
import Finish from './pages/Finish'
import Report from './pages/Report'
import Reports from './pages/Reports'
import Period from './pages/Period'
import Code from './pages/Code'
import Summary from './pages/Summary'
import Round from './pages/Round'

// address after the # -> [page, menu it belongs to]
const PAGES = {
  '': [Today, 0], direct: [Live, 0], jour: [Day, 0],
  commandes: [Orders, 1], nouvelle: [NewOrder, 1], corriger: [NewOrder, 1], commande: [Order, 1], terminer: [Finish, 1], code: [Code, 1],
  bilan: [Summary, 2],
  rapports: [Reports, 3], periode: [Period, 3], rapport: [Report, 3],
}
const MENU = [['#/', 'Aujourd’hui'], ['#/commandes', 'Commandes'], ['#/bilan/mois', 'Bilan'], ['#/rapports', 'Rapports']]
const read = () => location.hash.replace(/^#\/?/, '').split('/').map(x => { try { return decodeURIComponent(x) } catch { return x } })

const Lost = () => <Page title="Cette page n’existe pas"><a className="btn" href="#/">Revenir à aujourd’hui</a></Page>

function App() {
  const [[name, ...rest], go] = useState(read)
  useEffect(() => {
    const change = () => { go(read()); scrollTo(0, 0) }
    addEventListener('hashchange', change)
    return () => removeEventListener('hashchange', change)
  }, [])
  if (name === 'tournee') return <main><Guard><Round /></Guard></main> // the person who does the round has no menu
  const [Content, menu] = PAGES[name] || [Lost]
  return <>
    <nav aria-label="Menu"><div>{MENU.map(([href, text], i) => <a key={href} href={href} aria-current={i === menu ? 'page' : undefined}>{text}</a>)}</div></nav>
    <main><Guard key={[name, ...rest].join('/')}><Content args={rest} /></Guard></main>
  </>
}

watch()
createRoot(document.getElementById('root')).render(<App />)
