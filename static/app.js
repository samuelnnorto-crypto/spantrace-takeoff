import { $, $$, escapeHTML as esc, icon, request, download, toast } from './common.js'
import { viewport } from './plan.js'

const fmt = (n, d = 2) =>
  Number(n).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d })
const qty = (n, u) => fmt(n, u === 'ea' ? 0 : 2)
const suffix = (u) => (u === 'ea' ? 'pcs' : u)
const labels = { area: 'Area', length: 'Length', block: 'Blocks', hatch: 'Hatches', count: 'Count' }
const basis = (metric, g) =>
  metric === 'length' && ['hatch', 'area'].includes(g.kind) ? 'Perimeter' : labels[metric]
const samples = {
  'Q-TIMBER': [62, 8],
  'Q-TILE': [48, 10],
  'Q-DECK': [87, 5],
  'Q-PARTITIONS': [73, 5],
  'Q-RAILING': [120, 3],
  'Q-DOORS': [310, 0],
  'Q-WINDOWS': [455, 0],
}
const mobile = () => matchMedia('(max-width:780px)').matches
let model,
  token,
  report,
  source,
  selection = null,
  view = 'takeoff',
  revision = 0,
  delay,
  invalid = false,
  busy = false,
  rateDemo = false
let settings = {},
  keys = {},
  rowmap = {}
const plan = viewport(setSelection)
function ask(title, text, action, label = 'Apply') {
  $('#task').textContent = title
  $('#why').textContent = text
  $('#agree').textContent = label
  $('#agree').onclick = () => {
    $('#question').close()
    action()
  }
  $('#question').showModal()
}
$$('.close').forEach((b) => (b.onclick = () => b.closest('dialog').close()))
function openFile() {
  $('#opener').showModal()
}
$('#open').onclick = $('#emptyOpen').onclick = openFile
$('#openAgain').onclick = () => {
  $('#notice').close()
  openFile()
}
$('#choose').onclick = () => $('#input').click()
$('#input').onchange = (e) => {
  const f = e.target.files[0]
  if (!f) return
  e.target.value = ''
  $('#opener').close()
  load(f)
}
$$('[data-sample]').forEach(
  (b) =>
    (b.onclick = () => {
      $('#opener').close()
      load(Number(b.dataset.sample))
    }),
)
$('#mobileList').onclick = () => $('#panel').classList.add('reveal')
$('#mobileClose').onclick = () => $('#panel').classList.remove('reveal')
function toggleState() {
  $('#export').disabled = !report || busy || invalid
  $('#open').disabled = busy
  $('#restore').disabled = !report || busy
  $('#configure').disabled = $('#unitSettings').disabled = !model || busy
  $('#all').disabled = !report || busy || !$('#schedule .entry')
  $('#example').disabled = !report || busy
}
function payload() {
  return { token, settings }
}
async function load(file, mode = 'symbols', custom = null) {
  if (busy) return
  if (typeof file !== 'number' && file.size > 12 * 1024 ** 2) {
    toast('DXF limit is 12 MB. Export a smaller model.', true)
    return
  }
  const oldToken = token
  const form = new FormData()
  if (typeof file === 'number') form.append('sample', file)
  else form.append('file', file)
  form.append('mode', mode)
  busy = true
  revision++
  clearTimeout(delay)
  toggleState()
  $('#loading').hidden = false
  $('#empty').hidden = true
  $('#panel').inert = true
  try {
    const data = await request('/api/read', { body: form })
    model = data.model
    report = data.report
    invalid = false
    token = data.token
    source = file
    rateDemo = false
    selection = null
    keys = Object.fromEntries(model.groups.map((g) => [g.id, g]))
    settings = {
      unit: custom?.unit || model.unit,
      system: custom?.system || 'metric',
      currency: 'USD',
      rules: {},
      excluded: [],
    }
    $('#name').textContent = model.file
    $('#name').title = model.file
    $('#demo').hidden = typeof file !== 'number'
    $('#meta').textContent = model.modelCount + ' entities · ' + model.labels.length + ' labels'
    $('#notes span').textContent = model.issues.length
      ? 'Import notes (' + model.issues.length + ')'
      : 'Import notes'
    $('#notes').classList.toggle('advice', model.issues.length > 0)
    $('#filter').value = ''
    $('#currency').value = 'USD'
    $('#example').hidden = source !== 0
    $('#panel').classList.remove('reveal')
    plan.render(model, report)
    setView('takeoff')
    if (custom && settings.unit) await update()
    else reflect()
    if (oldToken) request('/api/release', { body: { token: oldToken } }).catch(() => {})
    if (!settings.unit) settingsDialog()
  } catch (err) {
    toast(err.message, true)
    $('#empty').hidden = !!model
    if (model && settings.unit) await update()
  } finally {
    busy = false
    $('#panel').inert = false
    $('#loading').hidden = true
    toggleState()
  }
}
function reflect(prices = false) {
  rowmap = Object.fromEntries((report?.rows || []).map((r) => [r.id, r]))
  const metric = settings.system === 'metric'
  $('#unitLabel').textContent = settings.unit
    ? settings.unit + ' → ' + (metric ? 'm' : 'ft')
    : 'Set units'
  const totals = report?.totals
  for (const [key, id, u] of [
    ['area', 'Area', metric ? 'm²' : 'ft²'],
    ['length', 'Length', metric ? 'm' : 'ft'],
    ['count', 'Count', 'ea'],
  ]) {
    $('#total' + id).innerHTML = totals ? `${qty(totals[key], u)} <small>${suffix(u)}</small>` : '—'
  }
  $('#included').textContent = report
    ? `${report.used} / ${report.objects} objects included`
    : 'Choose drawing units'
  $('#totalPrice').textContent = report ? report.currency + ' ' + fmt(report.cost) : '—'
  $('#demoRates').textContent = rateDemo ? 'Sample rates' : ''
  $('#example').hidden =
    source !== 0 || !metric || settings.unit !== model.unit || settings.currency !== 'USD'
  drawRows()
  if (prices) {
    for (const row of report.rows) {
      const out = $('#cost-' + row.id)
      if (out) out.textContent = fmt(row.cost)
    }
  } else drawRates()
  plan.update(report, selection)
  chosen()
  toggleState()
}
async function update(prices = false) {
  clearTimeout(delay)
  const id = ++revision
  invalid = true
  toggleState()
  try {
    const data = await request('/api/calculate', { body: payload() })
    if (id !== revision) return
    invalid = false
    report = data
    reflect(prices)
  } catch (err) {
    if (id === revision) {
      toast(err.message, true)
      $('#totalPrice').textContent = 'Check values'
    }
  }
}
function rule(id) {
  return (settings.rules[id] ??= Object.create(null))
}
function setView(next) {
  view = next
  for (const btn of $$('[data-view]'))
    btn.setAttribute('aria-pressed', String(btn.dataset.view === view))
  for (const id of ['schedule', 'qtyBar', 'foot']) $('#' + id).hidden = view !== 'takeoff'
  for (const id of ['pricing', 'costBar', 'priceFoot']) $('#' + id).hidden = view !== 'price'
}
$$('[data-view]').forEach((b) => (b.onclick = () => setView(b.dataset.view)))
function groupName(g) {
  const base = g.layer.replace(/^Q-/i, '').replace(/[-_]/g, ' ').toLowerCase()
  return g.layer.startsWith('Q-') ? base.replace(/(^|\s)\S/g, (v) => v.toUpperCase()) : g.layer
}
function drawRows() {
  const el = $('#schedule')
  if (!report) {
    el.innerHTML = '<div class="hint">Set the drawing unit to calculate quantities.</div>'
    return
  }
  const query = $('#filter').value.trim().toLowerCase()
  const rows = report.rows.filter((r) => {
    const g = keys[r.id]
    return [g.layer, g.block, g.kind, r.metric].join(' ').toLowerCase().includes(query)
  })
  let section = '',
    html = ''
  for (const row of rows) {
    const g = keys[row.id]
    if (section !== g.kind) {
      section = g.kind
      html += `<div class="group-title">${labels[g.kind]}</div>`
    }
    html += `<div class="entry ${row.enabled ? '' : 'disabled'} ${selection?.group === g.id ? 'current' : ''}" data-id="${g.id}" style="--color:${g.color}">
      <input type="checkbox" aria-label="Include ${esc(g.layer + ' ' + g.block)}" ${row.enabled ? 'checked' : ''}>
      <button class="row-name" title="${esc(g.layer + ' ' + g.block)}"><span class="line-name"><b>${esc(groupName(g))}</b>${g.block ? '<small>' + esc(g.block) + '</small>' : ''}</span>
      <span class="value">${qty(row.qty, row.unit)} <small>${suffix(row.unit)}</small></span>${icon('chevron-right')}</button>
    </div>`
  }
  el.innerHTML = html || '<div class="hint">No matching layers.</div>'
  $('#all').textContent = rows.every((r) => r.enabled) && rows.length ? 'All off' : 'All on'
  $('#all').disabled = !rows.length
}
function drawRates() {
  $('#pricing').innerHTML = report
    ? `<div class="price-head"><span>Layer / Unit</span><span>Rate</span><span>Extra %</span><span>Cost</span></div>` +
      report.rows
        .map((row) => {
          const g = keys[row.id]
          return `<div class="price-row ${row.enabled ? '' : 'disabled'}" data-id="${g.id}" style="--color:${g.color}">
      <span><b>${esc(groupName(g))}</b><small>${qty(row.qty, row.unit)} ${suffix(row.unit)}${g.block ? ' · ' + esc(g.block) : ''}</small></span>
      <input aria-label="${esc(g.layer + ' ' + g.block)} rate" type="number" min="0" max="99999999" step="0.0001" data-price="rate" placeholder="0" value="${row.rate || ''}" ${row.enabled ? '' : 'disabled'}>
      <input aria-label="${esc(g.layer + ' ' + g.block)} allowance" type="number" min="0" max="100" step="0.0001" data-price="waste" placeholder="0" value="${row.waste || ''}" ${row.enabled ? '' : 'disabled'}>
      <span id="cost-${g.id}">${fmt(row.cost)}</span></div>`
        })
        .join('') +
      `<p class="hint">Net quantity × (1 + extra %) × rate. Allowances change cost only. Each group is rounded to cents. All prices are your inputs or fictional examples.</p>`
    : '<p class="hint">Choose drawing units first.</p>'
}
function setSelection(sel) {
  selection = sel
  if (sel && mobile()) $('#panel').classList.remove('reveal')
  for (const row of $$('.entry')) row.classList.toggle('current', row.dataset.id === selection?.group)
  plan.emphasize(null)
  plan.update(report, sel)
  chosen()
}
const metricValue = (f, r) =>
  r.metric === 'count' ? 1 : r.metric === 'area' ? f.area * report.factor ** 2 : f.length * report.factor
function chosen() {
  const dest = $('#selection')
  dest.hidden = !selection || !report
  if (dest.hidden) return
  const g = keys[selection.group],
    r = rowmap[g.id],
    f = selection.id != null ? model.features[selection.id] : null
  const omitted = !!f && settings.excluded.includes(f.id)
  const value = f ? metricValue(f, r) : r.qty
  const metric = r.choices
    .map((k) => `<option value="${k}" ${r.metric === k ? 'selected' : ''}>${basis(k, g)}</option>`)
    .join('')
  dest.innerHTML = `<div class="selection-head"><span><i style="background:${g.color}"></i>${esc(g.layer)}${f ? ' · #' + esc(f.handle) : ''}</span>
    <button aria-label="Clear selection" id="clearSelection">${icon('x')}</button></div>
    <div class="selection-value"><strong>${qty(value, r.unit)} ${suffix(r.unit)}</strong>
    <small>${f ? esc(f.entity + (g.block ? ' / ' + g.block : '')) : r.active + ' of ' + r.size + ' objects'}${!r.enabled ? ' · Group off' : omitted ? ' · Excluded' : ''}</small></div>
    <div class="selection-bar">${!f ? '<label>Basis <select aria-label="Measurement basis" id="basis">' + metric + '</select></label>' : ''}
    <button id="omit">${!r.enabled ? 'Enable group' : f ? (omitted ? 'Restore object' : 'Exclude object') : 'Disable group'}</button></div>`
  $('#clearSelection').onclick = () => setSelection(null)
  if (!f)
    $('#basis').onchange = (e) => {
      const target = rule(g.id)
      target.metric = e.target.value
      target.rate = 0
      target.waste = 0
      rateDemo = false
      update()
    }
  $('#omit').onclick = () => {
    if (!r.enabled || !f) rule(g.id).enabled = !r.enabled
    else if (omitted) settings.excluded = settings.excluded.filter((id) => id !== f.id)
    else settings.excluded.push(f.id)
    update()
  }
}

$('#filter').oninput = drawRows
$('#schedule').onclick = (e) => {
  const row = e.target.closest('.entry')
  if (!row) return
  const key = row.dataset.id
  if (e.target.matches('input')) {
    rule(key).enabled = e.target.checked
    update()
  } else setSelection(selection?.group === key && selection.id == null ? null : { group: key })
}
$('#schedule').onmouseover = (e) => plan.emphasize(e.target.closest('.entry')?.dataset.id || null)
$('#schedule').onmouseleave = () => plan.emphasize(null)
$('#all').onclick = () => {
  const active = $('#all').textContent === 'All on'
  for (const row of $$('.entry')) rule(row.dataset.id).enabled = active
  update()
}
$('#pricing').oninput = (e) => {
  const el = e.target
  if (!el.dataset.price) return
  rateDemo = false
  $('#demoRates').textContent = ''
  rule(el.closest('.price-row').dataset.id)[el.dataset.price] = el.value
  invalid = true
  revision++
  clearTimeout(delay)
  toggleState()
  if (!el.validity.valid) {
    $('#totalPrice').textContent = 'Check values'
    return
  }
  delay = setTimeout(() => update(true), 175)
}
function clearPrices() {
  for (const row of Object.values(settings.rules)) {
    row.rate = 0
    row.waste = 0
  }
  rateDemo = false
}
$('#currency').onchange = (e) => {
  const next = e.target.value
  e.target.value = settings.currency
  const change = () => {
    clearPrices()
    settings.currency = next
    $('#currency').value = next
    update()
  }
  if (Object.values(settings.rules).some((r) => r.rate || r.waste))
    ask(
      'Change currency?',
      'The current rates and allowances will be cleared. The app does not convert currencies.',
      change,
    )
  else change()
}
$('#example').onclick = () => {
  if (
    !report ||
    source !== 0 ||
    settings.system !== 'metric' ||
    settings.unit !== model.unit ||
    settings.currency !== 'USD'
  )
    return
  const apply = () => {
    for (const row of report.rows) {
      const g = keys[row.id],
        values = samples[g.layer]
      if (values) {
        rule(row.id).rate = values[0]
        rule(row.id).waste = values[1]
        rule(row.id).metric = row.choices[0]
      }
    }
    rateDemo = true
    update()
  }
  ask(
    'Use sample rates?',
    'This restores the original measurement basis and fills in illustrative USD rates and allowances. The prices are fictional.',
    apply,
    'Load rates',
  )
}
$('#restore').onclick = () => {
  if (!report) return
  ask(
    'Reset this takeoff?',
    'Restore the default layer rules and clear object exclusions and prices. The drawing and its units stay the same.',
    () => {
      settings.rules = {}
      settings.excluded = []
      selection = null
      rateDemo = false
      $('#filter').value = ''
      update()
    },
    'Reset',
  )
}
function settingsDialog() {
  if (!model) return
  $('#unit').value = settings.unit
  $('#system').value = settings.system
  $('#blockMode').value = model.mode
  $('#declared').textContent = model.unit
    ? 'DXF header specifies ' + model.unit + '. Check a known dimension before estimating.'
    : 'The DXF has no supported unit. Choose the drawing unit before calculating.' +
      (source === 2 ? ' The wrapped sample is in millimetres.' : '')
  $('#settings').showModal()
}
$('#configure').onclick = $('#unitSettings').onclick = settingsDialog
$('#settingsForm').onsubmit = (e) => {
  e.preventDefault()
  const unit = $('#unit').value,
    system = $('#system').value,
    mode = $('#blockMode').value
  $('#settings').close()
  if (model.mode !== mode) load(source, mode, { unit, system })
  else {
    if (system !== settings.system) clearPrices()
    Object.assign(settings, { unit, system })
    update()
  }
}
function notes() {
  const list = model?.issues || []
  $('#issues').innerHTML = model
    ? `<p class="check">${esc(model.file)} · ${esc(model.version)} · ${model.layerCount} layers · ${model.modelCount} top-level entities</p>` +
      (list.length
        ? list
            .map(
              (i) =>
                `<div class="warning">${icon('triangle-alert')}<span>${esc(i.reason)}</span><b>${i.count}</b></div>`,
            )
            .join('')
        : '<p class="pass">' +
          icon('circle-check') +
          ' No import warnings. Check scale and overlaps manually.</p>')
    : ''
  $('#notice').showModal()
}
$('#notes').onclick = $('#help').onclick = notes
$('#export').onclick = async () => {
  if (invalid || !report) return
  $('#export').disabled = true
  try {
    await download('/api/export', 'Spantrace-quantities.xlsx', payload())
    toast('Workbook prepared. Check Quantities, Objects and Import notes.')
  } catch (err) {
    toast(err.message, true)
  } finally {
    toggleState()
  }
}
let depth = 0
for (const type of ['dragenter', 'dragover', 'dragleave', 'drop'])
  window.addEventListener(type, (e) => {
    if (!e.dataTransfer?.types.includes('Files')) return
    e.preventDefault()
    if (type === 'dragenter') depth++
    if (type === 'dragleave') depth = Math.max(depth - 1, 0)
    if (type === 'drop') {
      depth = 0
      const f = e.dataTransfer.files[0]
      if (f && !busy) {
        if ($('dialog[open]')) $('dialog[open]').close()
        if (e.dataTransfer.files.length > 1) toast('Choose one DXF at a time.', true)
        else if (settings.excluded?.length || Object.keys(settings.rules || {}).length)
          ask(
            'Replace the drawing?',
            'The current quantities and prices will be replaced.',
            () => load(f),
            'Open file',
          )
        else load(f)
      }
    }
    document.body.classList.toggle('dragging', depth > 0)
  })
load(0)
