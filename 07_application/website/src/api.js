import { useCallback, useEffect, useRef, useState } from 'react'

export async function call(path, { method = 'GET', body } = {}) {
  let answer
  try {
    answer = await fetch(path, {
      method,
      headers: body && !(body instanceof FormData) ? { 'Content-Type': 'application/json' } : undefined,
      body: body instanceof FormData ? body : body && JSON.stringify(body),
    })
  } catch {
    throw Object.assign(new Error('Le serveur ne répond pas. Vérifiez qu’il est allumé et que vous êtes sur le bon Wi-Fi.'), { status: 0 })
  }
  const data = answer.status === 204 ? null : await answer.json().catch(() => null)
  if (!answer.ok) {
    const detail = typeof data?.detail === 'string' ? data.detail : ''
    throw Object.assign(new Error(answer.status === 404 ? 'Introuvable.' : 'Le serveur a refusé cette demande.'), { status: answer.status, detail })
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
