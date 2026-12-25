import { Component, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { call } from './api'
import { report } from './journal'
import { about, capital, count, date, decimal, number, plain, shortDate } from './format'

const ICONS = {
  list: <><rect x="5" y="4" width="14" height="17" rx="2" /><path d="M9 4V2.8h6V4M9 10h6M9 14h6" /></>,
  tray: <><rect x="3" y="5" width="18" height="14" rx="2" /><path d="M9 5v14M15 5v14M3 12h18" /></>,
  warning: <path d="M12 4 2.8 20h18.4zM12 10v4.5M12 17.2v.3" />,
  plant: <path d="M12 21v-9M12 13c0-4-3-6-7.500-6 0 4.500 3 6 7.500 6zM12 11c0-4 3-6.500 7.500-6.500 0 4.500-3 6.500-7.500 6.500z" />,
  temperature: <path d="M10 13.500V5a2 2 0 0 1 4 0v8.500a4 4 0 1 1-4 0zM12 9v8" />,
  humidity: <path d="M12 3c4 4.800 6 7.800 6 11a6 6 0 0 1-12 0c0-3.200 2-6.200 6-11z" />,
  height: <path d="M12 3v18M8.500 6.500 12 3l3.500 3.500M8.500 17.500 12 21l3.500-3.500M4 3h3M4 21h3" />,
  cart: <><path d="M3 5h3l2 10h10l2-7H7" /><circle cx="9.500" cy="19" r="1.500" /><circle cx="16.500" cy="19" r="1.500" /></>,
  truck: <><path d="M2.500 6h11v10h-11zM13.500 10h4l4 3.500V16h-8z" /><circle cx="7" cy="18" r="2" /><circle cx="17.500" cy="18" r="2" /></>,
  star: <path d="m12 3.500 2.600 5.400 5.900.8-4.300 4.100 1 5.900L12 16.900l-5.200 2.800 1-5.900L3.500 9.700l5.900-.8z" />,
  rate: <><circle cx="12" cy="12" r="8.500" /><path d="M12 12V3.500M12 12l7 4.800" /></>,
}
const TONES = { temperature: 'blue', humidity: 'blue', warning: 'or' }

export const Icon = ({ name }) => <svg className={`ico ${TONES[name] || ''}`} viewBox="0 0 24 24" aria-hidden="true">{ICONS[name]}</svg>

// [icon, value, label]; a line without a value is left out (a sensor that does not exist yet).
export const Facts = ({ items }) => (
  <dl className="facts">
    {items.filter(x => x && x[1] != null).map(([icon, value, label]) => <div key={label}><Icon name={icon} /><dt>{label}</dt><dd>{value}</dd></div>)}
  </dl>
)
export const degrees = v => v == null ? null : decimal(v) + ' °C'
export const percent = v => v == null ? null : number(v) + ' %'
export const mm = v => v == null ? null : number(v) + ' mm'
export const share = v => v == null ? null : number(100 * v) + ' %'

export function DayFacts({ totals: t }) {
  const lost = t.not_counted
  return <Facts items={[
    ['list', number(t.orders), t.orders > 1 ? 'commandes vues' : 'commande vue'],
    ['tray', number(t.trays), t.trays > 1 ? 'plateaux photographiés' : 'plateau photographié'],
    lost > 0 && ['warning', number(lost), lost > 1 ? 'plateaux non comptés' : 'plateau non compté'],
    t.to_check > 0 && ['warning', number(t.to_check), t.to_check > 1 ? 'commandes à vérifier' : 'commande à vérifier'],
    ['plant', number(Math.max(0, t.new_plants)), 'nouveaux plants levés'],
    ['temperature', degrees(t.air_temperature), 'température moyenne'],
    ['humidity', percent(t.air_humidity), 'humidité moyenne'],
  ]} />
}

export const isLow = o => ['late', 'short'].includes(o.state) && o.last.plants_missing > 0
const plants = o => o.last?.plants ?? 0

export const NoData = ({ days, what = 'données' }) => days.length > 0 && <p className="soft">Aucune {what} pour {days.length > 8 ? `${days.length} jours, dont ` : ''}{days.slice(0, 8).map(d => date(d)).join(', ')}.</p>

export const NoteList = ({ notes, remove }) => <ul className="notes">{notes.map(n => <li key={n.id}>
  <span>{n.text}<br /><span className="soft">{date(n.day)}{n.author && n.author !== 'local' && `, ${n.author}`}{n.order_id && n.showOrder && <>, <a href={`#/commande/${n.order_id}`}>{capital(n.species)}, {n.customer_name}</a></>}</span></span>
  {remove && <button className="btn noprint" aria-label={`Supprimer la note : ${n.text}`} onClick={() => remove(n)}>Supprimer</button>}</li>)}</ul>

// path: where a new note is sent
export function Notes({ notes, path, changed }) {
  const [text, setText] = useState(''), [error, setError] = useState(), [busy, setBusy] = useState(false)
  const run = (...a) => async () => { setBusy(true); try { await call(...a); setError(null); changed(); return true } catch (e) { setError(e) } finally { setBusy(false) } }
  return <>
    {notes.length > 0 && <NoteList notes={notes} remove={n => confirm('Supprimer cette note ?') && run(`/notes/${n.id}`, { method: 'DELETE' })()} />}
    <form className="note" onSubmit={async e => { e.preventDefault(); if (await run(path, { method: 'POST', body: { text } })()) setText('') }}>
      <label>Nouvelle note<textarea rows={2} maxLength={2000} required value={text} onChange={e => setText(e.target.value)} /></label>
      <button className="btn" disabled={busy || !text.trim()}>Ajouter la note</button>
    </form>
    {error && <Problem error={error} />}
  </>
}

export const Bar = ({ order: o }) => <div className={`bar ${isLow(o) ? 'low' : ''}`}><i style={{ width: Math.min(100, 100 * plants(o) / o.quantity) + '%' }} /></div>

function State({ order: o }) {
  if (o.state === 'delivered') return <span>{o.score ? `Livrée, note ${o.score} sur 5` : 'Livrée'}</span>
  if (o.state === 'to_check') return <span className="warn">Tournée à vérifier</span>
  if (o.state === 'never_scanned') return <span className="soft">Pas encore vue</span>
  if (o.state === 'growing') return <span className="soft">Levée en cours</span>
  if (isLow(o)) return <span className="warn">Il manque {about(o.last)}{count(o.last.plants_missing, 'plant')}</span>
  return <span>{o.state === 'late' ? 'Levée plus faible que prévu' : 'Quantité atteinte'}</span>
}

export const OrderRows = ({ orders }) => (
  <ul className="rows">
    {orders.map(o => (
      <li key={o.id}><a href={`#/commande/${o.id}`}>
        <span><strong>{capital(o.species)}</strong><span className="soft">{o.customer_name}</span></span>
        <span className="q"><Bar order={o} /><span className="ql"><span>{number(plants(o))} plants sur {number(o.quantity)}</span><State order={o} /></span></span>
        <span className="r soft">{o.delivered_on ? <>livrée<br />{shortDate(o.delivered_on)}</> : o.due_on && <>à livrer<br />{shortDate(o.due_on)}</>}</span>
      </a></li>
    ))}
  </ul>
)

// A table that becomes a list on the phone: every value keeps its name. A column without any value is left out.
export const Table = ({ heads: all, rows: full }) => {
  const kept = all.map((_, k) => k).filter(k => k === 0 || full.some(r => r[k] != null && r[k] !== '')), heads = kept.map(k => all[k]), rows = full.map(r => kept.map(k => r[k]))
  return (
  <div className="scroll"><table>
    <thead><tr>{heads.map(([name, right]) => <th key={name} className={right ? 'n' : undefined}>{name}</th>)}</tr></thead>
    <tbody>{rows.map((cells, i) => <tr key={i}>{cells.map((c, k) => <td key={k} data-l={heads[k][0]} className={heads[k][1] ? 'n' : undefined}>{c}</td>)}</tr>)}</tbody>
  </table></div>
  )
}

export function Page({ title, back, children }) {
  const h1 = useRef()
  useEffect(() => {
    document.title = `${title} - Suivi des commandes`
  }, [title])
  useEffect(() => {
    h1.current.focus({ preventScroll: true })
  }, [])
  return <>{back && <a className="back" href={back[0]}>‹ {back[1]}</a>}<h1 tabIndex={-1} ref={h1}>{title}</h1>{children}</>
}

const FIELDS = { 'customer.name': 'nom du client', 'customer.phone': 'téléphone', species: 'espèce', quantity: 'plants commandés', seeds_planted: 'graines semées', sown_on: 'date de semis',
  due_on: 'date de livraison', expected_trays: 'nombre de plateaux', delivered_quantity: 'plants livrés', score: 'note', text: 'texte', expected_rate: 'taux de levée attendu', expected_days: 'jours attendus' }
export const Problem = ({ error, retry }) => (
  <div className="alert" role="alert"><b>{error.message}</b> {error.fields && `Champ : ${error.fields.map(f => FIELDS[f] || f).join(', ')}.`} {error.advice} {retry && <button className="btn" onClick={retry}>Réessayer</button>}</div>
)
// A page that breaks says so, instead of leaving a white screen. The menu still works.
export class Guard extends Component {
  state = {}
  static getDerivedStateFromError = error => ({ error })
  componentDidCatch(error, info) { report(error.message, `${error.stack}\n${info.componentStack}`) }
  render() {
    if (!this.state.error) return this.props.children
    return <Page title="Cette page a eu une erreur"><Problem error={{ message: 'La page n’a pas pu s’afficher.', advice: 'Rechargez-la.' }} retry={() => location.reload()} /></Page>
  }
}

// Shows the data when it is there; before that, a word; after a failure, what to do.
export const Wait = ({ get, children }) => <>{get.error && <Problem error={get.error} retry={get.reload} />}{get.data ? children(get.data) : !get.error && <p className="soft">Chargement…</p>}</>

export const Seg = ({ items, value }) => (
  <div className="seg">{items.map(([key, name, href, onClick]) => <a key={key} href={href} onClick={onClick} aria-current={value === key ? 'true' : undefined}>{name}</a>)}</div>
)

function ticks(low, high) {
  const raw = (high - low) / 3 || 1, power = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].find(x => x * power >= raw) * power
  const out = []
  for (let v = Math.floor(low / step) * step; v < high + step * .999; v += step) out.push(+v.toFixed(4))
  return out
}

// One measure, one axis. The value of the day under the finger is written beside the title.
// points: [{x: place on the axis, name, v}]; a missing value (null) is left out.
export function Chart({ title, icon, unit, points, goal, bars, one, fromZero = true, height = 170, wide }) {
  const box = useRef(), [W, setW] = useState(600), [picked, pick] = useState(null)
  useLayoutEffect(() => {
    const measure = () => box.current.clientWidth && setW(Math.max(280, box.current.clientWidth))
    measure()
    const watch = new ResizeObserver(measure)
    watch.observe(box.current)
    return () => watch.disconnect()
  }, [])
  const p = points.filter(d => d.v != null), head = <header><h3><Icon name={icon} />{title}</h3></header>
  if (!p.length) return <div ref={box} className={`ch ${wide ? 'wide' : ''}`}>{head}<p className="soft">Pas encore de mesure.</p></div>

  const L = 48, R = 12, T = 14, B = 26, H = height, colour = TONES[icon] === 'blue' ? 'var(--blue)' : 'var(--green)'
  const v = p.map(d => d.v), marks = ticks(fromZero ? 0 : Math.min(...v), Math.max(...v, goal || 0) || 1), y0 = marks[0], y1 = marks.at(-1)
  const span = p.at(-1).x - p[0].x, step = (W - L - R) / (bars ? span + 1 : Math.max(1, span))
  const X = i => L + step * (p[i].x - p[0].x + (bars ? .5 : 0)), Y = z => T + (H - T - B) * (1 - (z - y0) / (y1 - y0))
  const say = z => (one ? decimal(z) : number(z)) + ' ' + unit
  const at = Math.min(picked ?? p.length - 1, p.length - 1), names = []
  for (let i = p.length - 1, left = Infinity; i >= 0; i--) if (left - X(i) >= (p.length > 12 || W < 568 ? 74 : 58)) names.push([i, left = X(i)])
  const point = e => {
    const r = e.currentTarget.getBoundingClientRect(), x = (e.clientX - r.left) * W / r.width
    pick(p.reduce((best, _, i) => Math.abs(X(i) - x) < Math.abs(X(best) - x) ? i : best, 0))
  }
  const key = e => {
    const move = { ArrowLeft: -1, ArrowRight: 1 }[e.key]
    if (move) { e.preventDefault(); pick(Math.max(0, Math.min(p.length - 1, at + move))) }
  }
  const w = Math.min(26, Math.max(3, step - 3))
  return (
    <div ref={box} className={`ch ${wide ? 'wide' : ''}`}>
      <header><h3><Icon name={icon} />{title}</h3><output>{p[at].name} : {say(p[at].v)}</output></header>
      <svg viewBox={`0 0 ${W} ${H}`} tabIndex={0} role="img" onPointerMove={point} onPointerDown={point} onPointerLeave={() => pick(null)} onBlur={() => pick(null)} onKeyDown={key}
        aria-label={`${title}. Dernière valeur : ${say(p.at(-1).v)}. Flèches gauche et droite pour lire chaque valeur.`}>
        {marks.map(z => <g key={z}><line x1={L} x2={W - R} y1={Y(z)} y2={Y(z)} stroke="var(--line)" /><text x={L - 8} y={Y(z) + 4.5} textAnchor="end">{plain(z)}</text></g>)}
        {names.map(([i, x]) => <text key={i} x={x} y={H - 6} textAnchor={x > W - 32 ? 'end' : x < L + 20 ? 'start' : 'middle'}>{p[i].name}</text>)}
        {bars
          ? p.map((d, i) => d.v > 0 && <path key={i} fill={colour} d={`M${X(i) - w / 2} ${Y(0)}V${Math.min(Y(0), Y(d.v) + 3)}q0-3 3-3h${Math.max(0, w - 6)}q3 0 3 3V${Y(0)}z`} />)
          : <polyline points={p.map((d, i) => X(i) + ',' + Y(d.v)).join(' ')} fill="none" stroke={colour} strokeWidth="2.5" strokeLinejoin="round" />}
        {goal && <><line x1={L} x2={W - R} y1={Y(goal)} y2={Y(goal)} stroke="var(--ink)" strokeWidth="1.5" strokeDasharray="5 4" /><text x={L + 8} y={Y(goal) - 7} style={{ fill: 'var(--ink)' }}>Commandés : {number(goal)}</text></>}
        {picked != null && <line x1={X(at)} x2={X(at)} y1={T} y2={H - B} stroke="var(--soft)" />}
        {(!bars || picked != null) && <circle cx={X(at)} cy={Y(Math.max(y0, p[at].v))} r="5" fill={colour} stroke="#fff" strokeWidth="2" />}
      </svg>
    </div>
  )
}

export const DeliveredTable = ({ orders }) => orders.length
  ? <Table heads={[['Commande livrée'], ['Date'], ['Plants livrés', 1], ['Note', 1]]} rows={orders.map(o => [
      <a href={`#/commande/${o.id}`}>{capital(o.species)}, {o.customer_name}</a>, date(o.delivered_on), `${number(o.delivered_quantity ?? 0)} / ${number(o.quantity)}`, o.score ? `${o.score} / 5` : 'aucune'])} />
  : <p className="soft">Aucune commande livrée sur cette période.</p>
