import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './style.css'
import { Page } from './parts'
import Today from './pages/Today'
import Live from './pages/Live'
import Day from './pages/Day'
import Orders from './pages/Orders'
import NewOrder from './pages/NewOrder'
import Order from './pages/Order'
import Finish from './pages/Finish'
import Report from './pages/Report'
import Code from './pages/Code'
import Summary from './pages/Summary'
import Round from './pages/Round'

// address after the # -> [page, menu it belongs to]
const PAGES = {
  '': [Today, 0], direct: [Live, 0], jour: [Day, 0],
  commandes: [Orders, 1], nouvelle: [NewOrder, 1], commande: [Order, 1], terminer: [Finish, 1], rapport: [Report, 1], code: [Code, 1],
  bilan: [Summary, 2],
}
const MENU = [['#/', 'Aujourd’hui'], ['#/commandes', 'Commandes'], ['#/bilan/mois', 'Bilan']]
const read = () => location.hash.replace(/^#\/?/, '').split('/').map(decodeURIComponent)

const Lost = () => <Page title="Cette page n’existe pas"><a className="btn" href="#/">Revenir à aujourd’hui</a></Page>

function App() {
  const [[name, ...rest], go] = useState(read)
  useEffect(() => {
    const change = () => { go(read()); scrollTo(0, 0) }
    addEventListener('hashchange', change)
    return () => removeEventListener('hashchange', change)
  }, [])
  if (name === 'tournee') return <main><Round /></main> // the person who does the round has no menu
  const [Content, menu] = PAGES[name] || [Lost]
  return <>
    <nav aria-label="Menu"><div>{MENU.map(([href, text], i) => <a key={href} href={href} aria-current={i === menu ? 'page' : undefined}>{text}</a>)}</div></nav>
    <main><Content key={[name, ...rest].join('/')} args={rest} /></main>
  </>
}

createRoot(document.getElementById('root')).render(<App />)
