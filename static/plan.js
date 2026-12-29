import { $, $$, escapeHTML as esc } from './common.js'

const sheet = $('#sheet'),
  svg = $('#plot'),
  scene = $('#scene'),
  hover = $('#hover')
const [low, high] = [0.3, 75]
const line = (points) =>
  points.length === 1
    ? `M${points[0][0]} ${-points[0][1]}l0.00001 0`
    : points.map((p, i) => `${i === 0 ? 'M' : 'L'}${p[0]} ${-p[1]}`).join('')
const activeId = (target) => target.closest('[data-feature]')?.dataset.feature
const compact = (n) => Number(n.toPrecision(4)).toLocaleString('en-US', { maximumFractionDigits: 6 })
export function viewport(select) {
  let model,
    data,
    groups,
    scale = 1,
    zoom = 1,
    x = 0,
    y = 0,
    width = 1,
    height = 1,
    center
  let drag = null,
    mode = 'pick',
    target = null,
    nodes = [],
    highlighted = null
  const point = (e) => {
    const box = sheet.getBoundingClientRect()
    return [e.clientX - box.left, e.clientY - box.top]
  }
  const world = ([a, b]) => [x + (a - width / 2) / scale, y - (b - height / 2) / scale]
  function draw() {
    if (!model || !width || !height) return
    const [l, b, r, t] = model.bounds
    const longest = Math.max(r - l, t - b) || 1
    const base =
      Math.min(width / Math.max(r - l, longest * 0.05), height / Math.max(t - b, longest * 0.05)) * 0.915
    scale = base * zoom
    svg.setAttribute(
      'viewBox',
      `${x - width / (2 * scale)} ${-y - height / (2 * scale)} ${width / scale} ${height / scale}`,
    )
    $('#fit').textContent = Math.round(zoom * 100) + '%'
    $('#plus').disabled = zoom >= high
    $('#minus').disabled = zoom <= low
    if (data) {
      const f = data.factor
      const goal = (92 * f) / scale,
        exp = 10 ** Math.floor(Math.log10(goal))
      const bar = ([5, 2, 1].find((n) => n * exp <= goal) || 1) * exp
      $('#scale i').style.width = (bar * scale) / f + 'px'
      $('#scale span').textContent = compact(bar) + (data.system === 'metric' ? ' m' : ' ft')
    }
    $('#scale').hidden = !data
    $('#coords').textContent = data ? '1 unit = 1 ' + data.unit : 'Choose units'
  }
  function resize() {
    width = sheet.clientWidth
    height = sheet.clientHeight
    draw()
  }
  new ResizeObserver(resize).observe(sheet)
  function fit() {
    if (!model) return
    zoom = 1
    ;[x, y] = center
    resize()
  }
  function change(mult, anchor = [width / 2, height / 2]) {
    if (!model) return
    const before = world(anchor)
    zoom = Math.max(low, Math.min(high, zoom * mult))
    draw()
    const after = world(anchor)
    x += before[0] - after[0]
    y += before[1] - after[1]
    draw()
  }
  function render(doc, report) {
    model = doc
    data = report
    groups = new Map(model.groups.map((g) => [g.id, g]))
    const [l, b, r, t] = model.bounds
    center = [(l + r) / 2, (b + t) / 2]
    const rank = (f) =>
      !f.group ? 2 : f.kind === 'area' || f.kind === 'hatch' ? 1 : f.kind === 'length' ? 3 : 4
    const objects = model.features.slice().sort((a, b) => rank(a) - rank(b))
    scene.innerHTML =
      objects
        .map((f) => {
          const d = f.paths.map(line).join('')
          if (!f.group) {
            const type = f.layer
              .toUpperCase()
              .replace('REF-', '')
              .replace(/[^A-Z]/g, '')
            return `<path d="${d}" class="reference ref-${type}"/>`
          }
          const color = groups.get(f.group).color
          const surface = f.kind === 'area' || f.kind === 'hatch'
          return `<g data-feature="${f.id}" data-group="${f.group}" class="geometry ${surface ? 'surface' : 'wire'} ${f.kind}" style="--layer:${color}">
        <path class="visible" d="${d}" fill-rule="evenodd"/>${surface ? '' : '<path class="hit" d="' + d + '"/>'}</g>`
        })
        .join('') +
      model.labels
        .map((l) => {
          const small = l.layer.toUpperCase() === 'REF-DIM' || (l.height < 160 && model.unit === 'mm')
          const fs = l.height * (small ? 1.35 : 1.49)
          return `<text class="annotation ${small ? 'dim' : ''}" text-anchor="middle" dominant-baseline="central" transform="translate(${l.x} ${-l.y}) rotate(${-l.angle})" font-size="${fs}">${esc(l.text)}</text>`
        })
        .join('')
    nodes = $$('[data-feature]', scene)
    target = highlighted = null
    update(report, null)
    fit()
  }
  function update(report, selection) {
    data = report
    target = selection
    if (!model) return
    const rows = new Map(report?.rows.map((r) => [r.id, r]) || [])
    const excluded = new Set(report?.excluded || [])
    for (const node of nodes) {
      const id = Number(node.dataset.feature)
      const g = node.dataset.group
      const on = rows.get(g)?.enabled ?? groups.get(g).default
      node.classList.toggle('off', !on || excluded.has(id))
      node.classList.toggle(
        'selected',
        !!selection && (selection.id != null ? selection.id === id : selection.group === g),
      )
      node.classList.toggle('dimmed', !!selection && g !== selection.group)
    }
    draw()
  }
  function emphasize(group) {
    if (highlighted === group) return
    highlighted = group
    for (const node of nodes) node.classList.toggle('hot', node.dataset.group === group)
  }
  function setMode(next) {
    mode = next
    sheet.dataset.tool = mode
    $$('[data-mode]').forEach((b) => b.setAttribute('aria-pressed', String(mode === b.dataset.mode)))
  }
  $$('[data-mode]').forEach((b) => (b.onclick = () => setMode(b.dataset.mode)))
  $('#fit').onclick = $('#frame').onclick = fit
  $('#plus').onclick = () => change(1.28)
  $('#minus').onclick = () => change(1 / 1.28)
  for (const [selector, cls] of [
    ['#labels', 'no-labels'],
    ['#ref', 'no-refs'],
  ]) {
    $(selector).onclick = () => {
      $(selector).setAttribute('aria-pressed', String(!svg.classList.toggle(cls)))
    }
  }
  sheet.addEventListener(
    'wheel',
    (e) => {
      if (!model) return
      e.preventDefault()
      change(e.deltaY < 0 ? 1.16 : 1 / 1.16, point(e))
      hover.hidden = true
    },
    { passive: false },
  )
  sheet.addEventListener('pointerdown', (e) => {
    if (!model || e.button === 2 || drag) return
    drag = { pid: e.pointerId, at: point(e), x, y, key: activeId(e.target), moved: false }
    sheet.setPointerCapture(e.pointerId)
    hover.hidden = true
  })
  sheet.addEventListener('pointermove', (e) => {
    if (!model) return
    const [u, v] = point(e)
    if (drag && drag.pid === e.pointerId) {
      const dx = u - drag.at[0],
        dy = v - drag.at[1]
      if (!drag.moved && Math.hypot(dx, dy) < 4) return
      drag.moved = true
      sheet.classList.add('panning')
      x = drag.x - dx / scale
      y = drag.y + dy / scale
      draw()
      return
    }
    const pos = world([u, v])
    $('#coords').textContent = `X ${compact(pos[0])}   Y ${compact(pos[1])} ${data?.unit || ''}`
    const key = activeId(e.target)
    if (key == null || mode === 'pan' || e.pointerType !== 'mouse') {
      hover.hidden = true
      return
    }
    const f = model.features[Number(key)]
    hover.textContent = (f.block || f.layer) + ' · ' + f.handle
    hover.hidden = false
    hover.style.left = Math.max(6, Math.min(width - hover.offsetWidth - 8, u + 15)) + 'px'
    hover.style.top = (v < 47 ? v + 20 : v - 39) + 'px'
  })
  function end(e) {
    if (!drag || drag.pid !== e.pointerId) return
    const prev = drag
    drag = null
    sheet.classList.remove('panning')
    if (e.type === 'pointerup' && !prev.moved && mode === 'pick') {
      if (prev.key == null) select(null)
      else {
        const f = model.features[Number(prev.key)]
        select({ id: f.id, group: f.group })
      }
    }
  }
  for (const event of ['pointerup', 'pointercancel', 'lostpointercapture'])
    sheet.addEventListener(event, end)
  sheet.onpointerleave = () => {
    hover.hidden = true
  }
  sheet.ondblclick = fit
  window.addEventListener('keydown', (e) => {
    if (
      e.target.matches('input,select,textarea') ||
      $('dialog[open]') ||
      e.ctrlKey ||
      e.metaKey ||
      e.altKey
    )
      return
    const key = e.key.toLowerCase()
    if (key === 'f') fit()
    if (key === 'h') setMode('pan')
    if (key === 'v') setMode('pick')
    if (key === 'escape') select(null)
    if (key === '+' || key === '=') change(1.25)
    if (key === '-') change(0.8)
  })
  setMode('pick')
  return { render, update, fit, emphasize }
}
