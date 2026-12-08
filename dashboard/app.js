const $ = id => document.getElementById(id)
const escapeText = value => String(value ?? '').replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
const names = {heal: 'Self-healing', breaker: 'Circuit breaker', clean: 'Clean scan'}
const tools = {semgrep: 'Semgrep', sonar: 'SonarQube', gitleaks: 'Gitleaks', trivy: 'Trivy'}
const date = new Intl.DateTimeFormat(undefined, {month:'short', day:'numeric', hour:'numeric', minute:'2-digit', second:'2-digit'})
let state, selected, lastResult, tab = 'Findings'
let pending = false
const title = row => row.mode === 'repo' ? state.repo : (names[row.mode] || 'Inventory') + (row.source ? ` (${row.source})` : '')
const stamp = row => row.saved ? 'Saved example' : date.format(row.time * 1000)
const badge = bad => `<span class="badge ${bad ? 'warn' : ''}">${bad ? 'Manual review' : 'Passed'}</span>`

function historyList() {
  const query = $('search').value.trim().toLowerCase()
  const rows = state.runs.filter(row => [title(row), row.report.revision, stamp(row),
    row.report.exit_code ? 'manual review' : 'passed'].join(' ').toLowerCase().includes(query))
  $('count').textContent = rows.length
  $('history').innerHTML = rows.map(row => `
    <button class="run" aria-pressed="${selected === row.id}" data-id="${escapeText(row.id)}">
      <span class="line"><strong>${escapeText(title(row))}</strong>${badge(row.report.exit_code)}</span>
      <span class="meta">${stamp(row)} · ${escapeText(row.report.revision.slice(0,7))}</span>
    </button>`).join('') || '<p>No matching reviews</p>'
}

function wave(canvas, bad) {
  const ctx = canvas.getContext('2d')
  ctx.fillStyle = bad ? '#ffbd65' : '#66f8be'
  for (let i = 0; i < 56; i++) {
    for (let x = 0; x < 900; x += 5) {
      const t = x / 900
      const y = 184 + (i-28)*3.7 + 75*Math.sin(t*8+i*.043) + 43*Math.sin(t*5-i*.041)
      ctx.globalAlpha = t * (.44 + .55*Math.cos(i*.075)**2)
      ctx.beginPath()
      ctx.arc(x,y,1.35,0,Math.PI*2)
      ctx.fill()
    }
  }
}

function findings(r) {
  const key = f => JSON.stringify([f.tool,f.path,f.line,f.rule])
  const remaining = new Set(r.findings.map(key))
  const items = new Map(r.scans.flatMap(s => s.findings).map(f => [key(f), f]))
  if (!items.size) return '<p class="empty">No scanner findings in this review.</p>'
  return [...items.values()].map(f => `<details>
    <summary><span class="tool">${escapeText(tools[f.tool] || f.tool)}</span>
      <span class="rule">${escapeText(f.rule)}<small>${escapeText(f.path)}:${escapeText(f.line)}</small></span>
      <span class="${remaining.has(key(f)) ? 'open' : 'fixed'}">${remaining.has(key(f)) ? 'Open' : 'Cleared'}</span>
    </summary><p>${escapeText(f.hint)}</p></details>`).join('')
}

function timeline(r) {
  return r.scans.map((s,i) => `<div class="step"><strong>Scan ${i+1}</strong>
    <span>${s.findings.length} findings · Sonar gate ${escapeText(s.gate)}</span>
    <small>Analysis ${escapeText(s.analysis_id)}</small>
    ${r.validation?.[i] ? `<p>${escapeText(r.validation[i])}</p>` : ''}</div>`).join('') +
    (r.retry_context || []).map(text => `<p>${escapeText(text)}</p>`).join('')
}

function detail() {
  const row = state.runs.find(item => item.id === selected)
  if (!row) {
    $('detail').innerHTML = '<h1>No reviews yet</h1><p>Start a new review to inspect the results here.</p>'
    return
  }
  const r = row.report
  const bad = r.exit_code === 1
  const stats = [['Initial findings',r.scans[0].findings.length],['Repair attempts',r.attempts],
    ['Open findings',r.findings.length],['Quality gate',r.quality_gate]]
  $('detail').innerHTML = `
    <div class="line heading"><div><h1>${escapeText(title(row))}</h1>
    <small>${row.mode === 'repo' ? 'Local repository' : 'Inventory demo'} · ${stamp(row)} · ${escapeText(r.revision.slice(0,8))}</small></div>
    <button id="download">↓ &nbsp; Export JSON</button></div>
    <section class="hero ${bad ? 'amber' : ''}">
      <canvas aria-hidden="true" width="900" height="360"></canvas>
      <div class="verdict"><span>${bad ? '!' : '✓'}</span> Exit code ${r.exit_code}</div>
      <h2>${bad ? 'Manual review needed' : 'Review passed'}</h2>
      <p>${bad ? 'Inspect the remaining issues and scan history.' :
        r.attempts ? 'Unit tests passed and the final scan is clean.' : 'Clean scan. No repair needed.'}</p>
    </section>
    <div class="stats">${stats.map(([name,value])=>`<div>${name}<strong>${escapeText(value)}</strong></div>`).join('')}</div>
    ${r.delivery ? `<p>${escapeText(r.delivery)}</p>` : ''}
    <nav>${['Findings','Scan history','Report'].map(name=>`<button aria-pressed="${tab===name}" data-tab="${name}">${name}</button>`).join('')}</nav>
    <div class="results">${tab==='Findings' ? findings(r) : tab==='Scan history' ? timeline(r) :
      `<pre>${escapeText(JSON.stringify(r,null,2))}</pre>`}</div>`
  wave(document.querySelector('canvas'),bad)
  $('download').onclick = () => {
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([JSON.stringify(r,null,2)], {type:'application/json'}))
    link.download = row.id + '.json'
    link.click()
    setTimeout(()=>URL.revokeObjectURL(link.href),1000)
  }
}

$('history').onclick = event => {
  const button = event.target.closest('[data-id]')
  if (!button) return
  selected = button.dataset.id
  tab = 'Findings'
  historyList()
  detail()
  if (innerWidth < 800) $('detail').scrollIntoView()
}
$('detail').onclick = event => {
  if (!event.target.dataset.tab) return
  tab = event.target.dataset.tab
  detail()
  document.querySelector('nav [aria-pressed=true]').focus({preventScroll:true})
}
$('search').oninput = historyList
$('close').onclick = () => $('dialog').close()
$('health').onclick = () => {
  $('dialogTitle').textContent = 'Local services'
  $('submit').hidden = true
  $('options').innerHTML = `<p>${state.engine} · ${state.health}</p>
    <p>The runtime check verifies PostgreSQL, SonarQube, Ollama, and the offline scanner assets.</p>
    <a href="http://127.0.0.1:9000" target="_blank" rel="noopener">Open SonarQube ↗</a>`
  $('dialog').showModal()
}
$('start').onclick = () => {
  $('dialogTitle').textContent = 'New review'
  $('submit').hidden = false
  $('options').innerHTML = `<label>Repository<select id="repo"><option value="demo">Inventory demo</option>
    ${state.repo ? `<option value="repo">${escapeText(state.repo)}</option>` : ''}</select></label>
    <label>Review type<select id="mode"></select></label><p id="hint"></p>
    <label id="permission"><input type="checkbox" id="consent"> Allow validated repairs to edit my working files</label>`
  $('repo').onchange = () => {
    const repo = $('repo').value === 'repo'
    const modes = repo ? {working:'Working files',staged:'Staged files',commit:'Latest commit'} : names
    $('mode').innerHTML = Object.entries(modes).map(([id,label])=>`<option value="${id}">${label}</option>`).join('')
    $('permission').hidden = !repo
    $('consent').required = repo
    $('consent').checked = false
    $('mode').onchange()
  }
  $('mode').onchange = () => {
    $('hint').textContent = ({
      heal:'Scan a fresh Inventory copy, repair three seeded findings with Ollama, then test and rescan.',
      breaker:'Force unit tests to fail in a demo copy. Expect manual review after three attempts.',
      clean:'Run two clean reviews on staged and working files. Ollama skips repair.'
    })[$('mode').value] || 'This review can update matching files in the selected repository.'
  }
  $('repo').onchange()
  $('dialog').showModal()
}

$('form').onsubmit = async event => {
  event.preventDefault()
  if ($('submit').hidden) return
  $('submit').disabled = true
  try {
    const response = await fetch('/api/run',{method:'POST',headers:{'X-Exam':'review'},
      body:JSON.stringify({mode:$('mode').value,consent:$('consent').checked})})
    if (!response.ok) throw Error()
    $('dialog').close()
    $('start').disabled = true
    await refresh()
  } catch {
    $('hint').textContent = 'Could not start the review. Check the server or wait for the current run.'
  } finally { $('submit').disabled = false }
}

async function refresh() {
  if (pending) return
  pending = true
  try {
    const response = await fetch('/api/state')
    const next = await response.json()
    const changed = !state || next.runs.map(r=>r.id).join() !== state.runs.map(r=>r.id).join()
    state = next
    const result = state.job.result
    const completed = result && result !== lastResult
    lastResult = result
    if (completed || !state.runs.some(row=>row.id === selected)) {
      selected = completed ? result : state.runs[0]?.id
      tab = 'Findings'
    }
    if (changed || completed) { historyList(); detail() }
    $('start').disabled = state.job.busy
    $('health').disabled = false
    $('health').textContent = state.engine + ' · ' + state.health
    $('health').className = state.health === 'Ready' ? 'ready' : ''
    $('feedback').className = state.job.busy ? 'busy' : ''
    $('feedback').textContent = state.job.message
  } catch {
    $('feedback').textContent = 'Dashboard disconnected. Check the local server.'
    $('start').disabled = true
    $('health').disabled = true
  } finally { pending = false }
}
$('start').disabled = $('health').disabled = true
refresh()
setInterval(refresh,2500)
