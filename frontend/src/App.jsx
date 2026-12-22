import { useEffect, useState } from 'react'
import {
  Activity, AlertTriangle, ArrowUpRight, Bug, Check, CheckCircle2,
  CircleDot, Clipboard, Code2, ExternalLink, FileCode2, FolderGit2, Globe2,
  LoaderCircle, Plus, RefreshCw, ShieldCheck, TerminalSquare, X, Zap,
} from 'lucide-react'

const API_BASE = 'http://127.0.0.1:8000'

async function api(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...options.headers,
    },
  })
  const text = await response.text()
  const data = text ? JSON.parse(text) : null
  if (!response.ok) throw new Error(data?.detail || `Request failed (${response.status})`)
  return data
}

function Spinner({ size = 15 }) {
  return <LoaderCircle className="spin" size={size} aria-hidden="true" />
}

function App() {
  const [projects, setProjects] = useState([])
  const [projectId, setProjectId] = useState(null)
  const [bugs, setBugs] = useState([])
  const [bugId, setBugId] = useState(null)
  const [loadingProjects, setLoadingProjects] = useState(true)
  const [loadingBugs, setLoadingBugs] = useState(false)
  const [running, setRunning] = useState(false)
  const [action, setAction] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState({
    name: '',
    target_url: '',
    github_repo: '',
    local_file_path: '',
  })
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [copied, setCopied] = useState(false)

  const project = projects.find((item) => item.id === projectId)
  const bug = bugs.find((item) => item.id === bugId)
  const openCount = bugs.filter((item) => item.status?.toLowerCase() !== 'closed').length
  const closedCount = bugs.length - openCount
  const screenshotUrl = bug?.screenshot_path
    ? `${API_BASE}/${bug.screenshot_path.replace(/^\/+/, '')}`
    : ''

  async function loadBugs(id = projectId) {
    if (!id) {
      setBugs([])
      setBugId(null)
      return
    }
    setLoadingBugs(true)
    try {
      const data = await api(`/bugs?project_id=${id}`)
      setBugs(data)
      setBugId((current) => data.some((item) => item.id === current) ? current : data[0]?.id ?? null)
      setError('')
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setLoadingBugs(false)
    }
  }

  useEffect(() => {
    api('/projects')
      .then((data) => {
        setProjects(data)
        setProjectId(data[0]?.id ?? null)
      })
      .catch((requestError) => setError(requestError.message))
      .finally(() => setLoadingProjects(false))
  }, [])

  useEffect(() => {
    if (!projectId) return undefined
    let ignore = false
    api(`/bugs?project_id=${projectId}`)
      .then((data) => {
        if (ignore) return
        setBugs(data)
        setBugId((current) => data.some((item) => item.id === current) ? current : data[0]?.id ?? null)
      })
      .catch((requestError) => {
        if (!ignore) setError(requestError.message)
      })
    return () => { ignore = true }
  }, [projectId])

  async function createProject(event) {
    event.preventDefault()
    setAction('project')
    setError('')
    try {
      const created = await api('/projects', {
        method: 'POST',
        body: JSON.stringify({
          ...form,
          github_repo: form.github_repo.trim() || null,
          local_file_path: form.local_file_path.trim() || null,
        }),
      })
      setProjects((current) => [...current, created])
      setProjectId(created.id)
      setForm({ name: '', target_url: '', github_repo: '', local_file_path: '' })
      setShowForm(false)
      setNotice('Project added to your workspace.')
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setAction('')
    }
  }

  async function runTest() {
    if (!project) return
    setRunning(true)
    setError('')
    setNotice('Playwright is checking the target…')
    try {
      const result = await api(`/projects/${project.id}/run-test`, { method: 'POST' })
      setNotice(result.status === 'passed' ? result.message : `Bug detected: ${result.title}`)
      await loadBugs(project.id)
      if (result.id) setBugId(result.id)
    } catch (requestError) {
      setError(requestError.message)
      setNotice('')
    } finally {
      setRunning(false)
    }
  }

  async function analyzeBug() {
    if (!bug) return
    setAction('analyze')
    setError('')
    try {
      await api(`/bugs/${bug.id}/analyze`, { method: 'POST' })
      await loadBugs()
      setNotice('AI analysis updated.')
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setAction('')
    }
  }

  async function createPr() {
    if (!bug) return
    setAction('pr')
    setError('')
    try {
      await api(`/bugs/${bug.id}/create-pr`, { method: 'POST' })
      await loadBugs()
      setNotice('Pull request created.')
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setAction('')
    }
  }

  async function applyFix() {
    if (!bug) return
    setAction('fix')
    setError('')
    try {
      await api(`/bugs/${bug.id}/apply-fix`, { method: 'POST' })
      setNotice('AI fix applied! Now click Verify / Retest Bug.')
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setAction('')
    }
  }

  async function retestBug() {
    if (!bug) return
    setAction('retest')
    setError('')
    try {
      const result = await api(`/bugs/${bug.id}/retest`, { method: 'POST' })
      await loadBugs()
      setNotice(result.passed === false ? 'The issue is still reproducible.' : 'Retest passed. Bug closed.')
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setAction('')
    }
  }

  async function copyFix() {
    if (!bug?.ai_code_fix) return
    try {
      await navigator.clipboard.writeText(bug.ai_code_fix)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1500)
    } catch {
      setError('Clipboard access is unavailable in this browser context.')
    }
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#top" aria-label="SmartBug AI home">
          <span className="brand-mark"><Bug size={19} /></span><span>smartbug<span className="brand-ai">.ai</span></span>
        </a>
        <div className="sidebar-label">WORKSPACE</div>
        <div className="workspace-chip"><Activity size={15} /> Project monitoring</div>
        <div className="project-heading"><span className="sidebar-label">PROJECTS</span><button className="icon-button quiet" title="Add project" aria-label="Add project" onClick={() => setShowForm(true)}><Plus size={16} /></button></div>
        <div className="project-list">
          {loadingProjects && !projects.length ? <div className="sidebar-loading"><Spinner /> Loading projects</div> : projects.length ? projects.map((item) => (
            <button className={`project-link ${item.id === projectId ? 'active' : ''}`} key={item.id} onClick={() => setProjectId(item.id)}>
              <span className="project-dot" /><span className="project-link-copy"><strong>{item.name}</strong><small>{item.github_repo || item.target_url.replace(/^https?:\/\//, '')}</small></span>
            </button>
          )) : <p className="sidebar-empty">No projects yet</p>}
        </div>
        <button className="new-project" onClick={() => setShowForm(true)}><Plus size={16} /> New Project</button>
        <div className="sidebar-bottom"><div className="connection"><span /> API connected</div><code>127.0.0.1:8000</code></div>
      </aside>

      <main className="main-content" id="top">
        <header className="topbar">
          <div className="breadcrumb"><span>Workspace</span><i>/</i><strong>{project?.name || 'Overview'}</strong></div>
          <div className="topbar-right"><span className="env-pill"><span /> LOCAL ENVIRONMENT</span><span className="avatar">S</span></div>
        </header>
        <div className="dashboard-content">
          {error && <div className="alert error-alert"><AlertTriangle size={16} /><span>{error}</span><button aria-label="Dismiss error" onClick={() => setError('')}><X size={15} /></button></div>}
          {notice && <div className="alert notice-alert"><CheckCircle2 size={16} /><span>{notice}</span><button aria-label="Dismiss notice" onClick={() => setNotice('')}><X size={15} /></button></div>}

          {project ? <>
            <section className="project-overview">
              <div><p className="project-kicker"><span /> ACTIVE PROJECT</p><h1>{project.name}</h1><div className="project-meta"><a href={project.target_url} target="_blank" rel="noreferrer"><Globe2 size={14} />{project.target_url}<ExternalLink size={12} /></a>{project.github_repo && <span><FolderGit2 size={14} />{project.github_repo}</span>}</div></div>
              <button className="run-button" disabled={running} onClick={runTest}>{running ? <Spinner size={17} /> : <Zap size={17} fill="currentColor" />}{running ? 'Running browser test…' : 'Run Automated Test'}</button>
            </section>

            <section className="stats-grid" aria-label="Bug statistics">
              <Stat icon={Bug} label="Total bugs" value={bugs.length} />
              <Stat icon={CircleDot} label="Open" value={openCount} tone="red" />
              <Stat icon={CheckCircle2} label="Closed" value={closedCount} tone="green" />
              <div className="scan-ready"><ShieldCheck size={16} /> Browser checks are ready</div>
            </section>

            <section className="bug-workspace">
              <div className="bug-list-panel">
                <div className="panel-heading"><div><h2>Detected bugs</h2><p>Issues found in this project</p></div><button className="icon-button" title="Refresh bugs" aria-label="Refresh bugs" disabled={loadingBugs} onClick={() => loadBugs()}><RefreshCw size={15} className={loadingBugs ? 'spin' : ''} /></button></div>
                <div className="bug-list">{loadingBugs && !bugs.length ? <div className="list-loading"><Spinner /> Loading issues…</div> : bugs.length ? bugs.map((item) => (
                  <button className={`bug-row ${item.id === bugId ? 'selected' : ''}`} key={item.id} onClick={() => setBugId(item.id)}>
                    <span className={`bug-symbol ${item.status?.toLowerCase() === 'closed' ? 'closed' : 'open'}`}><Bug size={15} /></span>
                    <span className="bug-row-copy"><strong>{item.title}</strong><small><span className={`status-dot ${item.status?.toLowerCase() === 'closed' ? 'closed' : 'open'}`} />{item.status || 'Open'}<i>·</i> #{item.id}</small></span><ArrowUpRight size={14} className="row-arrow" />
                  </button>
                )) : <Empty icon={ShieldCheck} title="No bugs found" text="Run an automated test to check this project." />}</div>
              </div>

              <div className="detail-panel">{bug ? <>
                <div className="detail-heading"><div><div className="detail-eyebrow">BUG #{bug.id} <i>·</i> {bug.created_at ? new Date(bug.created_at).toLocaleString() : ''}</div><h2>{bug.title}</h2></div><span className={`status-badge ${bug.status?.toLowerCase() === 'closed' ? 'closed' : 'open'}`}>{bug.status?.toLowerCase() === 'closed' ? <Check size={12} /> : <span />}{bug.status || 'Open'}</span></div>
                <div className="detail-scroll">
                  {screenshotUrl && <section className="detail-section"><div className="section-title"><span className="section-icon"><Activity size={14} /></span><h3>Playwright capture</h3><a href={screenshotUrl} target="_blank" rel="noreferrer">Open image <ArrowUpRight size={12} /></a></div><a className="screenshot-frame" href={screenshotUrl} target="_blank" rel="noreferrer"><img src={screenshotUrl} alt={`Browser screenshot for bug ${bug.id}`} /></a></section>}
                  <section className="detail-section"><div className="section-title"><span className="section-icon ai-icon"><Zap size={14} /></span><h3>AI analysis</h3><button className="text-action" disabled={action === 'analyze'} onClick={analyzeBug}>{action === 'analyze' ? <Spinner size={13} /> : <RefreshCw size={13} />} Analyze again</button></div>
                    <div className="analysis-card"><Analysis label="WHAT HAPPENED" text={bug.ai_explanation || 'No AI explanation yet. Run analysis to generate one.'} /><Analysis label="ROOT CAUSE" text={bug.ai_root_cause || 'No root cause analysis available.'} /><div className="fix-heading"><span className="analysis-label"><Code2 size={13} /> SUGGESTED FIX</span><button className="copy-button" disabled={!bug.ai_code_fix} onClick={copyFix}>{copied ? <Check size={12} /> : <Clipboard size={12} />}{copied ? 'Copied' : 'Copy'}</button></div><pre className="code-block"><code>{bug.ai_code_fix || 'AI code fix will appear here after analysis.'}</code></pre></div>
                  </section>
                  <section className="detail-section"><div className="section-title"><span className="section-icon error-icon"><TerminalSquare size={14} /></span><h3>Runtime details</h3></div><div className="log-block"><div className="log-label"><AlertTriangle size={12} /> ERROR LOG</div><pre>{bug.error_log || 'No error log was recorded.'}</pre>{bug.stack_trace && <><div className="log-label stack-label"><FileCode2 size={12} /> STACK TRACE</div><pre>{bug.stack_trace}</pre></>}</div></section>
                </div>
                <footer className="detail-actions">{bug.pr_url ? <a className="pr-link" href={bug.pr_url} target="_blank" rel="noreferrer"><CheckCircle2 size={15} /> View PR on GitHub ↗</a> : <button className="secondary-action" disabled={action === 'pr'} onClick={createPr}>{action === 'pr' ? <Spinner /> : <FolderGit2 size={15} />}Create GitHub PR</button>}<button className="secondary-action" disabled={action === 'fix'} onClick={applyFix}>{action === 'fix' ? <Spinner /> : <Zap size={15} />}{action === 'fix' ? 'Applying fix...' : 'Apply AI Fix'}</button><button className="primary-action" disabled={action === 'retest'} onClick={retestBug}>{action === 'retest' ? <Spinner /> : <RefreshCw size={15} />}Verify / Retest Bug</button></footer>
              </> : <Empty icon={Bug} title={bugs.length ? 'Select a bug to inspect' : 'Your issue details will appear here'} text={bugs.length ? 'Choose an issue to see its screenshot and analysis.' : 'Run the browser test to begin monitoring this project.'} />}</div>
            </section>
          </> : <section className="welcome-panel"><div className="welcome-mark"><Bug size={25} /></div><p className="project-kicker">SMARTBUG AI WORKSPACE</p><h1>{loadingProjects ? 'Connecting to your workspace…' : 'Start with a project'}</h1><p>Connect a target URL and let Playwright surface bugs, screenshots, and AI-powered fixes.</p>{!loadingProjects && <button className="run-button" onClick={() => setShowForm(true)}><Plus size={16} /> Add your first project</button>}</section>}
        </div>
      </main>

      {showForm && <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setShowForm(false) }}><section className="project-modal" role="dialog" aria-modal="true" aria-labelledby="modal-title"><div className="modal-header"><div><span>WORKSPACE SETUP</span><h2 id="modal-title">Add a project</h2></div><button className="icon-button" aria-label="Close dialog" onClick={() => setShowForm(false)}><X size={17} /></button></div><form onSubmit={createProject}><label htmlFor="project-name">Project name</label><input id="project-name" required autoFocus value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} placeholder="e.g. ShopEasy" /><label htmlFor="target-url">Target URL</label><input id="target-url" required type="url" value={form.target_url} onChange={(event) => setForm({ ...form, target_url: event.target.value })} placeholder="http://127.0.0.1:5173" /><label htmlFor="github-repo">GitHub repository <small>OPTIONAL</small></label><input id="github-repo" value={form.github_repo} onChange={(event) => setForm({ ...form, github_repo: event.target.value })} placeholder="owner/repository" /><label htmlFor="local-file-path">Local File Path <small>OPTIONAL, FOR AUTO-FIX</small></label><input id="local-file-path" value={form.local_file_path} onChange={(event) => setForm({ ...form, local_file_path: event.target.value })} placeholder="C:\Users\...\index.html" /><div className="modal-actions"><button className="cancel-button" type="button" onClick={() => setShowForm(false)}>Cancel</button><button className="run-button" type="submit" disabled={action === 'project'}>{action === 'project' ? <Spinner /> : <Plus size={15} />}Create project</button></div></form></section></div>}
    </div>
  )
}

function Stat({ icon: Icon, label, value, tone = 'neutral' }) {
  return <article className="stat-card"><span className={`stat-icon ${tone}`}><Icon size={16} /></span><span className="stat-copy"><small>{label}</small><strong>{value}</strong></span></article>
}

function Analysis({ label, text }) {
  return <div className="analysis-item"><span className="analysis-label">{label}</span><p>{text}</p></div>
}

function Empty({ icon: Icon, title, text }) {
  return <div className="empty-state"><span><Icon size={19} /></span><strong>{title}</strong><p>{text}</p></div>
}

export default App
