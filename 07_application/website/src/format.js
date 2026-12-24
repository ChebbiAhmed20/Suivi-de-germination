// The font has no narrow space (U+202F): the normal fixed one keeps 1 628 readable.
export const plain = v => v.toLocaleString('fr-FR').replaceAll('\u202f', '\u00a0')
export const number = v => plain(Math.round(v))
export const decimal = v => v.toLocaleString('fr-FR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })
export const count = (v, one, many = one + 's') => `${number(v)} ${Math.abs(Math.round(v)) < 2 ? one : many}`
export const capital = s => s.charAt(0).toUpperCase() + s.slice(1)

const noon = day => new Date(day + 'T12:00')
export const today = () => new Date().toLocaleDateString('sv-SE') // 2026-12-24, local time
export const dayNumber = day => Math.round(Date.parse(day + 'T12:00Z') / 864e5)
export const date = (day, options = { day: 'numeric', month: 'long' }) => noon(day).toLocaleDateString('fr-FR', options).replace(/(^|\s)1 /, '$11er ')
export const shortDate = day => date(day, { day: 'numeric', month: 'short' })
export const longDate = day => date(day, { weekday: 'long', day: 'numeric', month: 'long' })
export const month = m => capital(noon(m + '-01').toLocaleDateString('fr-FR', { month: 'long', year: 'numeric' }))
export const time = utc => new Date(utc).toLocaleTimeString('fr-FR', { hour: 'numeric', minute: '2-digit' }).replace(':', ' h ')

export const title = o => `${capital(o.species)} pour ${o.customer_name}`
export const about = d => (d.trays_counted < d.trays_seen ? 'environ ' : '') // some trays were estimated
