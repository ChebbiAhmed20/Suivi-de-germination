import { useCallback, useEffect, useRef, useState } from 'react'
import { report, sendWaiting, show } from './journal'

export async function call(path, { method = 'GET', body } = {}) {
  let answer
  try {
    answer = await fetch(path, {
      method,
      headers: body && !(body instanceof FormData) ? { 'Content-Type': 'application/json' } : undefined,
      body: body instanceof FormData ? body : body && JSON.stringify(body),
    })
  } catch (e) {
    console.error(`[Page du site] Le serveur ne répond pas : ${method} ${path}`, e)
    report(`no answer from the server: ${method} ${path.split('?')[0]} (${e.message})`) // kept, and sent when the server is back
    throw Object.assign(new Error('Le serveur ne répond pas.'), { status: 0, advice: 'Vérifiez qu’il est allumé et que vous êtes sur le bon Wi-Fi.' })
  }
  sendWaiting()
  const data = answer.status === 204 ? null : await answer.json().catch(() => null)
  if (!answer.ok) {
    if (data?.number) show({ id: data.number, at: new Date().toLocaleString('sv-SE'), level: answer.status < 500 ? 'warning' : 'error', where: 'server', ...data, method, path, status: answer.status })
    const detail = typeof data?.detail === 'string' ? data.detail : ''
    throw Object.assign(new Error(data?.message || (answer.status === 404 ? 'Introuvable.' : 'Le serveur a refusé cette demande.')),
      { status: answer.status, detail, advice: data?.advice, fields: data?.fields })
  }
  return data
}

// Reads an address of the server, and again every `every` seconds while the page is visible.
export function useGet(path, every) {
  const [state, setState] = useState({})
  const current = useRef(path)
  current.current = path
  const reload = useCallback(async () => {
    try {
      const data = await call(path)
      if (current.current === path) setState({ path, data })
    } catch (error) {
      if (current.current === path) setState(s => ({ path, data: s.path === path && error.status === 0 ? s.data : undefined, error }))
    }
  }, [path])
  useEffect(() => {
    reload()
    if (!every) return
    const timer = setInterval(() => document.hidden || reload(), every * 1000)
    return () => clearInterval(timer)
  }, [reload, every])
  return state.path === path ? { ...state, reload } : { reload }
}
