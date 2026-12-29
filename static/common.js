export const $ = (selector, el = document) => el.querySelector(selector)
export const $$ = (selector, el = document) => [...el.querySelectorAll(selector)]
export const escapeHTML = (value) =>
  String(value ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  )
export const icon = (name) =>
  `<svg class="icon" aria-hidden="true"><use href="/static/icons.svg#${escapeHTML(name)}"></use></svg>`
export async function request(path, { method, body, binary = false, signal } = {}) {
  const headers = { 'X-Local-App': $('meta[name=app]').content }
  const options = { method: method || (body ? 'POST' : 'GET'), headers, signal }
  if (body instanceof FormData) options.body = body
  else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    options.body = JSON.stringify(body)
  }
  let res
  try {
    res = await fetch(path, options)
  } catch (err) {
    if (err.name === 'AbortError') throw err
    throw new Error('Local server unavailable. Check that the app is still running.')
  }
  if (!res.ok) {
    const data = await res.json().catch(() => ({}))
    const error = new Error(data.error || 'This action failed. Check your input and try again.')
    error.status = res.status
    throw error
  }
  return binary ? res.blob() : res.json()
}
export async function download(path, filename, body) {
  const blob = await request(path, { body, binary: true })
  const url = URL.createObjectURL(blob)
  const link = Object.assign(document.createElement('a'), { download: filename, href: url })
  document.body.append(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 30000)
}
let toastTimer
export function toast(text, bad = false) {
  const el = $('#toast')
  clearTimeout(toastTimer)
  el.textContent = text
  el.classList.toggle('error', bad)
  el.hidden = false
  toastTimer = setTimeout(
    () => {
      el.hidden = true
    },
    bad ? 7900 : 3700,
  )
}
export function onDrop(target, callback) {
  for (const type of ['dragenter', 'dragover', 'dragleave', 'drop']) {
    target.addEventListener(type, (event) => {
      event.preventDefault()
      if (type === 'dragleave' && target.contains(event.relatedTarget)) return
      target.classList.toggle('dragging', ['dragenter', 'dragover'].includes(type))
      if (type === 'drop') callback([...event.dataTransfer.files])
    })
  }
}
