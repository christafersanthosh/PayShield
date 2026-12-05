import React, { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Activity, AlertTriangle, ArrowDownToLine, ArrowLeft, ArrowUpRight, BarChart3,
  Bell, BookOpen, CheckCircle2, ChevronRight, CircleHelp, Clock3, Database,
  FileClock, FileSearch, Filter, Gauge, GitCompareArrows, Landmark, LayoutDashboard,
  LifeBuoy, ListFilter, Menu, RefreshCw, Search, Settings, ShieldCheck, Wallet,
  Webhook, X, Upload, ExternalLink
} from 'lucide-react'
import {
  Area, AreaChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer,
  Tooltip, XAxis, YAxis
} from 'recharts'
import { api } from './api'

const money = (minor, currency='INR') => new Intl.NumberFormat('en-IN', {
  style:'currency', currency, maximumFractionDigits:2
}).format((Number(minor || 0))/100)
const date = (v) => v ? new Date(v).toLocaleString('en-IN', {dateStyle:'medium', timeStyle:'short'}) : '—'
const shortId = (v='') => !v ? '—' : v.length > 19 ? `${v.slice(0,10)}…${v.slice(-5)}` : v

function Status({value}) {
  const v = (value || 'UNKNOWN').toUpperCase()
  const cls = ['SUCCEEDED','RESOLVED','AUTO_RESOLVED','MATCHED','ACTIVE'].includes(v) ? 'good'
    : ['PENDING','OPEN','UNKNOWN','UNMATCHED'].includes(v) ? 'warn'
    : ['FAILED','MISMATCH','INVALID'].includes(v) ? 'bad' : 'neutral'
  return <span className={`status ${cls}`}><i />{v.replaceAll('_',' ')}</span>
}

const nav = [
  {id:'dashboard', label:'Overview', group:'WORKSPACE', icon:LayoutDashboard},
  {id:'transactions', label:'Transactions', group:'WORKSPACE', icon:Activity},
  {id:'incidents', label:'Payment incidents', group:'WORKSPACE', icon:AlertTriangle},
  {id:'reconciliation', label:'Reconciliation', group:'FINANCIAL OPERATIONS', icon:GitCompareArrows},
  {id:'providers', label:'Providers', group:'FINANCIAL OPERATIONS', icon:Landmark},
  {id:'events', label:'Event timeline', group:'SYSTEM', icon:Webhook},
  {id:'audit', label:'Audit trail', group:'SYSTEM', icon:FileClock},
  {id:'ledger', label:'Financial ledger', group:'SYSTEM', icon:BookOpen},
]

function Sidebar({page, setPage, open, close, user, onLogout}) {
  const visibleNav = nav.filter(item => item.id !== 'audit' || ['ADMIN','AUDITOR'].includes(user?.role))
  const groups = [...new Set(visibleNav.map(n=>n.group))]
  return <aside className={`sidebar ${open?'sidebar-open':''}`}>
    <div className="brand"><div className="brand-mark"><ShieldCheck size={21}/></div><div><b>PayShield</b><small>PAYMENT OPERATIONS</small></div><button className="mobile-close" onClick={close}><X size={18}/></button></div>
    <div className="workspace-pill"><span className="workspace-dot"/> Local workspace <ChevronRight size={14}/></div>
    {groups.map(group=><div className="nav-group" key={group}>
      <div className="nav-label">{group}</div>
      {visibleNav.filter(n=>n.group===group).map(item=><button key={item.id} className={`nav-item ${page===item.id?'active':''}`} onClick={()=>{setPage(item.id);close()}}>
        <item.icon size={17}/><span>{item.label}</span>{item.id==='incidents'&&<span className="nav-badge">!</span>}
      </button>)}
    </div>)}
    <div className="sidebar-bottom"><div className="help-card"><CircleHelp size={17}/><div><b>Need help?</b><small>Read the project guide</small></div><ExternalLink size={13}/></div><div className="user-row"><div className="avatar">{(user?.full_name||'U').slice(0,1).toUpperCase()}</div><div><b>{user?.full_name||user?.email}</b><small>{user?.role||'USER'}</small></div><button className="logout-mini" onClick={onLogout} title="Sign out">↗</button></div></div>
  </aside>
}

function Header({title, subtitle, onMenu, connected, refresh}) {
  return <header className="topbar"><div className="top-left"><button className="menu-btn" onClick={onMenu}><Menu/></button><div><div className="crumb">PAYSHIELD <ChevronRight size={12}/> {title.toUpperCase()}</div><h1>{title}</h1><p>{subtitle}</p></div></div><div className="top-actions"><span className={`connection ${connected?'online':'offline'}`}><i/>{connected?'API connected':'API unavailable'}</span><button className="icon-btn" title="Refresh" onClick={refresh}><RefreshCw size={17}/></button><button className="icon-btn" title="Notifications"><Bell size={17}/></button><div className="avatar top-avatar">U</div></div></header>
}

function Metric({label,value,sub,icon:Icon,tone='blue'}) {
  return <div className="metric-card"><div className="metric-top"><span>{label}</span><div className={`metric-icon ${tone}`}><Icon size={18}/></div></div><strong>{value}</strong><small>{sub}</small></div>
}

function Empty({icon:Icon=FileSearch,title,detail}) {
  return <div className="empty"><div className="empty-icon"><Icon size={23}/></div><b>{title}</b><p>{detail}</p></div>
}

function Dashboard({data, loading, setPage, openPayment}) {
  const payments=data.payments || [], incidents=data.incidents || [], analytics=data.analytics || {}
  const success=payments.filter(p=>p.provider_status==='SUCCEEDED').length
  const pending=payments.filter(p=>p.provider_status==='PENDING'||p.provider_status==='UNKNOWN').length
  const failed=payments.filter(p=>p.provider_status==='FAILED').length
  const lastSevenDays = Array.from({length: 7}, (_, index) => {
    const day = new Date();
    day.setHours(0, 0, 0, 0);
    day.setDate(day.getDate() - (6 - index));
    return day;
  })
  const chart = lastSevenDays.map(day => {
    const nextDay = new Date(day); nextDay.setDate(nextDay.getDate() + 1);
    const dayPayments = payments.filter(payment => {
      if (!payment.created_at) return false;
      const created = new Date(payment.created_at);
      return created >= day && created < nextDay;
    });
    return {
      day: day.toLocaleDateString('en-IN', {weekday: 'short'}),
      success: dayPayments.filter(p => p.provider_status === 'SUCCEEDED').length,
      failed: dayPayments.filter(p => p.provider_status === 'FAILED').length,
    };
  })
  const pie=[
    {name:'Succeeded',value:success,color:'#16a36a'},
    {name:'Pending / unknown',value:pending,color:'#e5a23b'},
    {name:'Failed',value:failed,color:'#d85c66'},
  ].filter(item => item.value > 0)
  return <div className="page-stack">
    <div className="welcome-row"><div><div className="eyebrow">OPERATIONS OVERVIEW</div><h2>Payment health overview</h2><p>Metrics and charts are calculated from your payment records.</p></div></div>
    <div className="metrics-grid">
      <Metric label="Payments monitored" value={analytics.total_payments ?? payments.length} sub="Registered payment records" icon={Wallet}/>
      <Metric label="Provider successes" value={success} sub="Latest provider status" icon={CheckCircle2} tone="green"/>
      <Metric label="Pending / unknown" value={pending} sub="Awaiting a confirmed outcome" icon={Clock3} tone="amber"/>
      <Metric label="Open incidents" value={analytics.open_incidents ?? incidents.filter(i=>['OPEN','ACKNOWLEDGED','INVESTIGATING','PENDING_REVIEW'].includes(i.status)).length} sub="Require investigation" icon={AlertTriangle} tone="red"/>
    </div>
    <div className="content-grid">
      <section className="panel chart-panel"><div className="panel-head"><div><h3>Payment activity</h3><p>Successful and failed payments created in the last 7 days</p></div></div>
        {payments.length===0?<Empty icon={Activity} title="No payment activity yet" detail="Create payments and submit events to populate this chart."/>:<><div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><AreaChart data={chart} margin={{top:10,right:10,left:-18,bottom:0}}><defs><linearGradient id="successFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#278bca" stopOpacity={.22}/><stop offset="100%" stopColor="#278bca" stopOpacity={0}/></linearGradient></defs><CartesianGrid stroke="#edf0f4" vertical={false}/><XAxis dataKey="day" axisLine={false} tickLine={false} tick={{fill:'#8993a3',fontSize:11}}/><YAxis axisLine={false} tickLine={false} tick={{fill:'#8993a3',fontSize:11}} allowDecimals={false}/><Tooltip/><Area type="monotone" dataKey="success" name="Succeeded" stroke="#278bca" strokeWidth={2.5} fill="url(#successFill)"/><Area type="monotone" dataKey="failed" name="Failed" stroke="#df747b" strokeWidth={2} fill="transparent"/></AreaChart></ResponsiveContainer></div><div className="chart-legend"><span><i className="blue-dot"/>Successful payments</span><span><i className="red-dot"/>Failed payments</span></div></>}
      </section>
      <section className="panel"><div className="panel-head"><div><h3>Provider status split</h3><p>Based on current payment records</p></div></div>{payments.length===0?<Empty icon={Wallet} title="No payment records yet" detail="The status breakdown will appear after you add your own payments."/>:<><div className="donut-wrap"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={pie} dataKey="value" nameKey="name" innerRadius={58} outerRadius={82} paddingAngle={3}>{pie.map(x=><Cell key={x.name} fill={x.color}/>)}</Pie><Tooltip/></PieChart></ResponsiveContainer><div className="donut-center"><b>{payments.length}</b><small>payments</small></div></div><div className="status-legend">{pie.map(x=><div key={x.name}><span><i style={{background:x.color}}/>{x.name}</span><b>{x.value}</b></div>)}</div></>}</section>
    </div>
    <section className="panel"><div className="panel-head"><div><h3>Recent payment incidents</h3><p>Transactions that need attention</p></div><button className="text-btn" onClick={()=>setPage('incidents')}>View all <ArrowUpRight size={15}/></button></div>
      {incidents.length===0?<Empty icon={CheckCircle2} title="No incidents found" detail="When merchant and provider statuses disagree, incidents will appear here."/>:
      <div className="table-scroll"><table><thead><tr><th>INCIDENT</th><th>PAYMENT</th><th>TYPE</th><th>SEVERITY</th><th>STATUS</th><th/></tr></thead><tbody>{incidents.slice(0,5).map(i=><tr key={i.incident_id}><td className="mono">{shortId(i.incident_id)}</td><td className="mono">{shortId(i.payment_id)}</td><td>{i.incident_type.replaceAll('_',' ')}</td><td><Status value={i.severity}/></td><td><Status value={i.status}/></td><td><button className="row-link" onClick={()=>setPage('incidents')}>Inspect <ChevronRight size={14}/></button></td></tr>)}</tbody></table></div>}
    </section>
    <section className="panel"><div className="panel-head"><div><h3>Recent transactions</h3><p>Latest registered payments</p></div><button className="text-btn" onClick={()=>setPage('transactions')}>All transactions <ArrowUpRight size={15}/></button></div>
      <PaymentTable payments={payments.slice(0,5)} openPayment={openPayment}/>
    </section>
  </div>
}

function PaymentTable({payments,openPayment}) {
  if(!payments.length) return <Empty title="No payments yet" detail="Register a test payment through the API docs to populate this table."/>
  return <div className="table-scroll"><table><thead><tr><th>PAYMENT ID</th><th>MERCHANT REFERENCE</th><th>AMOUNT</th><th>MERCHANT</th><th>PROVIDER</th><th>CREATED</th><th/></tr></thead><tbody>{payments.map(p=><tr key={p.payment_id} onClick={()=>openPayment(p.payment_id)} className="click-row"><td className="mono">{shortId(p.payment_id)}</td><td>{p.merchant_reference}</td><td className="amount">{money(p.amount_minor,p.currency)}</td><td><Status value={p.merchant_status}/></td><td><Status value={p.provider_status}/></td><td>{date(p.created_at)}</td><td><ChevronRight size={15}/></td></tr>)}</tbody></table></div>
}

function Transactions({payments,openPayment}) {
  const [query,setQuery]=useState('')
  const [status,setStatus]=useState('ALL')
  const filtered=payments.filter(p=>(status==='ALL'||p.provider_status===status)&&`${p.payment_id} ${p.merchant_reference} ${p.provider}`.toLowerCase().includes(query.toLowerCase()))
  return <div className="page-stack"><div className="page-intro"><div><div className="eyebrow">PAYMENT MONITORING</div><h2>Transactions</h2><p>Search payment records and inspect their source statuses.</p></div><span className="count-pill">{filtered.length} records</span></div>
    <section className="panel"><div className="toolbar"><div className="search-box"><Search size={16}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Search payment ID, merchant reference..."/></div><select value={status} onChange={e=>setStatus(e.target.value)}><option value="ALL">All statuses</option>{['SUCCEEDED','PENDING','FAILED','UNKNOWN'].map(s=><option key={s}>{s}</option>)}</select><button className="filter-btn"><Filter size={15}/> Filters</button></div><PaymentTable payments={filtered} openPayment={openPayment}/></section>
  </div>
}

function Incidents({incidents,selectIncident}) {
  const [filter,setFilter]=useState('ALL')
  const visible=incidents.filter(i=>filter==='ALL'||i.status===filter)
  return <div className="page-stack"><div className="page-intro"><div><div className="eyebrow">EXCEPTION MANAGEMENT</div><h2>Payment incidents</h2><p>Investigate conflicting payment states and record resolution notes.</p></div><span className="count-pill">{visible.length} cases</span></div>
    <div className="filter-tabs">{['ALL','OPEN','ACKNOWLEDGED','INVESTIGATING','PENDING_REVIEW','RESOLVED'].map(s=><button key={s} className={filter===s?'selected':''} onClick={()=>setFilter(s)}>{s.replaceAll('_',' ')}</button>)}</div>
    <section className="panel">{visible.length===0?<Empty icon={ShieldCheck} title="No incidents in this view" detail="Incident cases are created when the latest merchant and provider statuses disagree."/>:
      <div className="table-scroll"><table><thead><tr><th>INCIDENT ID</th><th>PAYMENT ID</th><th>SUMMARY</th><th>SEVERITY</th><th>STATUS</th><th>CREATED</th><th/></tr></thead><tbody>{visible.map(i=><tr key={i.incident_id}><td className="mono">{shortId(i.incident_id)}</td><td className="mono">{shortId(i.payment_id)}</td><td className="summary-cell">{i.summary}</td><td><Status value={i.severity}/></td><td><Status value={i.status}/></td><td>{date(i.created_at)}</td><td><button className="row-link" onClick={()=>selectIncident(i)}>Investigate <ChevronRight size={14}/></button></td></tr>)}</tbody></table></div>}</section>
  </div>
}

function IncidentDetail({incident:initialIncident,onBack,onUpdated,user}) {
  const [incident,setIncident]=useState(initialIncident),[note,setNote]=useState('')
  const [assignee,setAssignee]=useState(initialIncident.assigned_to||user?.email||'')
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[success,setSuccess]=useState('')
  useEffect(()=>{api.incident(initialIncident.incident_id).then(data=>{setIncident(data);setAssignee(data.assigned_to||user?.email||'')}).catch(e=>setError(e.message))},[initialIncident.incident_id])
  const act=async(action)=>{
    if(note.trim().length<5){setError('Enter a note of at least 5 characters.');return}
    setBusy(true);setError('');setSuccess('')
    try{
      const payload={note:note.trim(),assignee:assignee.trim()||null}
      if(action==='ACKNOWLEDGE') await api.acknowledgeIncident(incident.incident_id,payload)
      else await api.investigateIncident(incident.incident_id,payload)
      const fresh=await api.incident(incident.incident_id);setIncident(fresh);setNote('')
      setSuccess(action==='ACKNOWLEDGE'?'Incident acknowledged.':'Investigation note added.');onUpdated(fresh)
    }catch(e){setError(e.message)}finally{setBusy(false)}
  }
  const resolve=async()=>{
    if(note.trim().length<5){setError('Add a resolution note of at least 5 characters.');return}
    setBusy(true);setError('');setSuccess('')
    try{await api.resolveIncident(incident.incident_id,{resolution_note:note.trim()});const fresh=await api.incident(incident.incident_id);setIncident(fresh);setNote('');setSuccess('Incident resolved and audit record created.');onUpdated(fresh)}
    catch(e){setError(e.message)}finally{setBusy(false)}
  }
  const active=['OPEN','ACKNOWLEDGED','INVESTIGATING','PENDING_REVIEW'].includes(incident.status)
  return <div className="page-stack"><button className="back-btn" onClick={onBack}><ArrowLeft size={15}/> Back to incidents</button>
    <div className="page-intro"><div><div className="eyebrow">INCIDENT INVESTIGATION</div><h2>{shortId(incident.incident_id)}</h2><p>{incident.summary}</p></div><Status value={incident.status}/></div>
    <div className="detail-grid"><section className="panel"><div className="panel-head"><div><h3>Incident evidence</h3><p>Snapshot captured when mismatch was detected</p></div><FileSearch size={18}/></div>
      <div className="evidence-grid"><div><small>{incident.incident_type==='RECONCILIATION_EXCEPTION'?'Reconciliation result':'Merchant status'}</small><Status value={incident.evidence?.result||incident.evidence?.merchant_status}/></div><div><small>{incident.incident_type==='RECONCILIATION_EXCEPTION'?'Settlement status':'Provider status'}</small><Status value={incident.evidence?.settlement_status||incident.evidence?.provider_status}/></div><div><small>Payment ID</small><b className="mono">{incident.payment_id||'No matching payment'}</b></div><div><small>{incident.incident_type==='RECONCILIATION_EXCEPTION'?'Provider reference':'Triggering event'}</small><b className="mono">{shortId(incident.evidence?.provider_reference||incident.evidence?.triggering_event_id||'—')}</b></div><div><small>Created</small><b>{date(incident.created_at)}</b></div><div><small>Assigned to</small><b>{incident.assigned_to||'Unassigned'}</b></div></div>
    </section><section className="panel"><div className="panel-head"><div><h3>Investigation workflow</h3><p>Assign, acknowledge, document and resolve</p></div><ShieldCheck size={18}/></div>
      {active?<><label className="field-label">Assignee email / identifier</label><input className="form-input" value={assignee} onChange={e=>setAssignee(e.target.value)} placeholder="operator@company.com"/><label className="field-label">Investigation or resolution note</label><textarea value={note} onChange={e=>setNote(e.target.value)} placeholder="Describe the evidence reviewed and next action..." rows={4}/><p className="field-help">Actions are attributed to your signed-in account and written to the audit trail. Resolving an incident does not initiate a refund or change payment status.</p>
      {error&&<div className="error-box">{error}</div>}{success&&<div className="success-box">{success}</div>}
      <div className="action-row"><button className="secondary-btn" disabled={busy||note.trim().length<5} onClick={()=>act('ACKNOWLEDGE')}>Acknowledge</button><button className="secondary-btn" disabled={busy||note.trim().length<5} onClick={()=>act('INVESTIGATE')}>Add investigation note</button></div><button className="primary-btn" disabled={busy||note.trim().length<5} onClick={resolve}>{busy?'Saving...':'Resolve incident'}</button></>:<div className="resolved-note"><CheckCircle2 size={20}/><b>{incident.resolution_note||'This incident is closed.'}</b><small>{date(incident.resolved_at)}</small></div>}
    </section></div>
    <section className="panel"><div className="panel-head"><div><h3>Investigation history</h3><p>Recorded actions and notes</p></div><FileClock size={18}/></div>
      {(incident.investigation_notes||[]).length===0?<Empty icon={FileClock} title="No investigation activity yet" detail="Acknowledgements and investigation notes will appear here."/>:<div className="timeline">{[...incident.investigation_notes].reverse().map((entry,index)=><div className="timeline-item" key={`${entry.actor}-${index}`}><div className="timeline-dot"/><div className="timeline-content"><div className="timeline-head"><b>{(entry.action||'NOTE').replaceAll('_',' ')}</b><span className="mono">{entry.actor}</span></div><p>{entry.note}</p></div></div>)}</div>}
    </section>
  </div>
}

function Reconciliation({onRun}) {
  const [file,setFile]=useState(null),[busy,setBusy]=useState(false),[error,setError]=useState(''),[run,setRun]=useState(null)
  const submit=async()=>{if(!file)return;setBusy(true);setError('');try{const r=await api.reconcile(file);const details=await api.reconciliationRun(r.run_id);setRun(details);onRun(details)}catch(e){setError(e.message)}finally{setBusy(false)}}
  return <div className="page-stack"><div className="page-intro"><div><div className="eyebrow">FINANCIAL OPERATIONS</div><h2>Reconciliation</h2><p>Compare provider settlement rows with registered payment records.</p></div></div>
    <div className="recon-grid"><section className="panel upload-panel"><div className="panel-head"><div><h3>Import settlement file</h3><p>Upload a provider settlement CSV</p></div><Upload size={19}/></div><div className="upload-zone"><div className="upload-icon"><ArrowDownToLine size={23}/></div><b>Choose a settlement CSV</b><p>Required columns: provider_reference, amount_minor, currency, settlement_status</p><input type="file" accept=".csv,text/csv" onChange={e=>{setFile(e.target.files?.[0]||null);setRun(null)}}/><span className="file-name">{file?file.name:'No file selected'}</span></div>{error&&<div className="error-box">{error}</div>}<button className="primary-btn" disabled={!file||busy} onClick={submit}>{busy?'Processing...':'Run reconciliation'}</button></section>
      <section className="panel"><h3>How matching works</h3><div className="how-list"><div><span>01</span><p><b>Read settlement rows</b><small>Import the provider reference, amount and currency.</small></p></div><div><span>02</span><p><b>Find internal payment</b><small>Match the provider reference to a payment record.</small></p></div><div><span>03</span><p><b>Compare financial values</b><small>Check amount and currency; flag unmatched or mismatched rows.</small></p></div></div><div className="notice">This MVP performs basic reference, amount and currency matching. It does not yet calculate fees, settlement timing or bank-level net settlement.</div></section></div>
    {run&&<section className="panel"><div className="panel-head"><div><h3>Reconciliation result</h3><p>Run {shortId(run.run_id)}</p></div><Status value={run.exception_rows?'MISMATCH':'MATCHED'}/></div><div className="mini-metrics"><div><small>Total rows</small><b>{run.total_rows}</b></div><div><small>Matched</small><b className="green-text">{run.matched_rows}</b></div><div><small>Exceptions</small><b className="red-text">{run.exception_rows}</b></div></div><div className="table-scroll"><table><thead><tr><th>ROW</th><th>PAYMENT</th><th>RESULT</th><th>REASON</th></tr></thead><tbody>{(run.results||[]).map((r,i)=><tr key={i}><td>{r.row}</td><td className="mono">{shortId(r.payment_id||'—')}</td><td><Status value={r.result}/></td><td>{r.reason||'Reference, amount and currency matched'}</td></tr>)}</tbody></table></div></section>}
  </div>
}

function Providers() {
  const [providers,setProviders]=useState([]),[error,setError]=useState(''),[loading,setLoading]=useState(true)
  useEffect(()=>{api.providers().then(setProviders).catch(e=>setError(e.message)).finally(()=>setLoading(false))},[])
  return <div className="page-stack"><div className="page-intro"><div><div className="eyebrow">INTEGRATIONS</div><h2>Payment providers</h2><p>Configured payment provider connections.</p></div></div>{error&&<div className="error-box">{error}</div>}<section className="panel">{loading?<div className="loading">Loading provider connections...</div>:providers.length===0?<Empty icon={Landmark} title="No providers configured" detail="Provider connections will appear here after you implement and configure an integration."/>:<div className="provider-grid">{providers.map(provider=><div className="panel provider-card" key={provider.name}><div className="provider-logo"><Landmark/></div><div><h3>{provider.name}</h3><p>{provider.environment||'Environment not specified'}</p></div><Status value={provider.status}/></div>)}</div>}</section></div>
}

function EventTimeline({payments}) {
  const [selected,setSelected]=useState(payments[0]?.payment_id||''),[events,setEvents]=useState([]),[error,setError]=useState(''),[busy,setBusy]=useState(false)
  useEffect(()=>{if(!selected){setEvents([]);return}setBusy(true);api.events(selected).then(setEvents).catch(e=>setError(e.message)).finally(()=>setBusy(false))},[selected])
  return <div className="page-stack"><div className="page-intro"><div><div className="eyebrow">SYSTEM TRACE</div><h2>Event timeline</h2><p>Inspect the append-only event history for a payment.</p></div></div><section className="panel"><div className="toolbar"><label className="field-label">Select payment</label><select value={selected} onChange={e=>{setSelected(e.target.value);setError('')}}>{payments.map(p=><option key={p.payment_id} value={p.payment_id}>{p.merchant_reference} · {shortId(p.payment_id)}</option>)}</select></div>{error&&<div className="error-box">{error}</div>}{busy?<div className="loading">Loading events...</div>:!selected||!events.length?<Empty icon={Webhook} title="No events found" detail="Send merchant and provider events through the API to see the timeline."/>:<div className="timeline">{events.map(e=><div className="timeline-item" key={e.event_id}><div className="timeline-dot"/><div className="timeline-content"><div className="timeline-head"><b>{e.event_type.replaceAll('_',' ')}</b><Status value={e.status}/></div><p>{e.source} · {e.provider} · Event {shortId(e.provider_event_id)}</p><small>Occurred {date(e.occurred_at)} · Received {date(e.received_at)}</small></div></div>)}</div>}</section></div>
}

function Audit() {
  const [rows,setRows]=useState([]),[error,setError]=useState(''),[loading,setLoading]=useState(true)
  useEffect(()=>{api.auditLogs().then(setRows).catch(e=>setError(e.message)).finally(()=>setLoading(false))},[])
  return <div className="page-stack"><div className="page-intro"><div><div className="eyebrow">GOVERNANCE</div><h2>Audit trail</h2><p>Review operator and system actions.</p></div></div>
    {error&&<div className="error-box">{error}</div>}<section className="panel">{loading?<div className="loading">Loading audit records...</div>:rows.length===0?<Empty icon={FileClock} title="No audit activity yet" detail="Incident actions will appear here."/>:<div className="table-scroll"><table><thead><tr><th>TIME</th><th>ENTITY</th><th>ENTITY ID</th><th>ACTION</th><th>ACTOR</th><th>DETAILS</th></tr></thead><tbody>{rows.map(row=><tr key={row.id}><td>{date(row.created_at)}</td><td>{row.entity_type}</td><td className="mono">{shortId(row.entity_id)}</td><td><Status value={row.action}/></td><td>{row.actor}</td><td className="summary-cell">{JSON.stringify(row.details||{})}</td></tr>)}</tbody></table></div>}</section>
  </div>
}

function Ledger() {
  const [accounts, setAccounts] = useState([])
  const [entries, setEntries] = useState([])
  const [loading, setLoading] = useState(true)
  const [savingAccount, setSavingAccount] = useState(false)
  const [postingEntry, setPostingEntry] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const [accountCode, setAccountCode] = useState('')
  const [accountName, setAccountName] = useState('')
  const [accountCurrency, setAccountCurrency] = useState('INR')

  const [reference, setReference] = useState('')
  const [description, setDescription] = useState('')
  const [debitAccount, setDebitAccount] = useState('')
  const [creditAccount, setCreditAccount] = useState('')
  const [amount, setAmount] = useState('')
  const [entryCurrency, setEntryCurrency] = useState('INR')

  const loadLedger = async () => {
    setLoading(true)
    setError('')
    try {
      const [accountData, entryData] = await Promise.all([
        api.ledgerAccounts(),
        api.ledgerEntries(),
      ])
      setAccounts(accountData)
      setEntries(entryData)
      setDebitAccount(current => current || accountData[0]?.account_code || '')
      setCreditAccount(current => current || accountData[1]?.account_code || '')
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadLedger()
  }, [])

  const createAccount = async (event) => {
    event.preventDefault()
    setError('')
    setSuccess('')
    if (!accountCode.trim() || !accountName.trim()) {
      setError('Enter an account code and account name.')
      return
    }
    setSavingAccount(true)
    try {
      await api.createLedgerAccount({
        account_code: accountCode.trim().toUpperCase(),
        account_name: accountName.trim(),
        currency: accountCurrency.trim().toUpperCase(),
      })
      setAccountCode('')
      setAccountName('')
      setSuccess('Ledger account created successfully.')
      await loadLedger()
    } catch (e) {
      setError(e.message)
    } finally {
      setSavingAccount(false)
    }
  }

  const postEntry = async (event) => {
    event.preventDefault()
    setError('')
    setSuccess('')
    const numericAmount = Number(amount)
    const amountMinor = Math.round(numericAmount * 100)

    if (!reference.trim() || !description.trim()) {
      setError('Enter a reference and description for the journal entry.')
      return
    }
    if (!debitAccount || !creditAccount) {
      setError('Select both debit and credit accounts.')
      return
    }
    if (debitAccount === creditAccount) {
      setError('Choose different accounts for debit and credit.')
      return
    }
    if (!Number.isFinite(numericAmount) || numericAmount <= 0 || amountMinor <= 0) {
      setError('Enter a valid amount greater than zero.')
      return
    }

    setPostingEntry(true)
    try {
      await api.postJournalEntry({
        reference: reference.trim(),
        description: description.trim(),
        currency: entryCurrency,
        lines: [
          { account_code: debitAccount, side: 'DEBIT', amount_minor: amountMinor },
          { account_code: creditAccount, side: 'CREDIT', amount_minor: amountMinor },
        ],
      })
      setReference('')
      setDescription('')
      setAmount('')
      setSuccess('Journal entry posted successfully. Debit and credit are balanced.')
      await loadLedger()
    } catch (e) {
      setError(e.message)
    } finally {
      setPostingEntry(false)
    }
  }

  const totalDebits = entries.reduce(
    (sum, entry) => sum + (entry.lines || [])
      .filter(line => line.side === 'DEBIT')
      .reduce((total, line) => total + Number(line.amount_minor || 0), 0),
    0
  )

  const totalCredits = entries.reduce(
    (sum, entry) => sum + (entry.lines || [])
      .filter(line => line.side === 'CREDIT')
      .reduce((total, line) => total + Number(line.amount_minor || 0), 0),
    0
  )

  const availableCurrencies = [...new Set(accounts.map(account => account.currency))]
  const compatibleAccounts = accounts.filter(account => account.currency === entryCurrency)

  return (
    <div className="page-stack">
      <div className="page-intro">
        <div>
          <div className="eyebrow">FINANCIAL RECORDS</div>
          <h2>Financial ledger</h2>
          <p>Double-entry accounting and journal entry records.</p>
        </div>
        <button className="secondary-btn" onClick={loadLedger} disabled={loading}>
          <RefreshCw size={15} />
          {loading ? 'Refreshing...' : 'Refresh ledger'}
        </button>
      </div>

      {error && <div className="error-box">{error}</div>}
      {success && <div className="success-box">{success}</div>}

      {loading ? (
        <div className="loading">Loading ledger records...</div>
      ) : (
        <>
          <div className="metrics-grid">
            <Metric label="Ledger accounts" value={accounts.length} sub="Registered accounts" icon={Database} />
            <Metric label="Journal entries" value={entries.length} sub="Recorded entries" icon={BookOpen} tone="green" />
            <Metric label="Total debits" value={money(totalDebits)} sub="Across displayed entries" icon={ArrowDownToLine} tone="blue" />
            <Metric label="Total credits" value={money(totalCredits)} sub="Across displayed entries" icon={CheckCircle2} tone="green" />
          </div>

          <section className="panel">
            <div className="panel-head"><div><h3>Chart of accounts</h3><p>Accounts configured in the ledger.</p></div></div>
            {accounts.length === 0 ? (
              <Empty icon={Database} title="No accounts found" detail="Create your first ledger account using the form below." />
            ) : (
              <div className="table-scroll">
                <table>
                  <thead><tr><th>ACCOUNT CODE</th><th>ACCOUNT NAME</th><th>CURRENCY</th></tr></thead>
                  <tbody>{accounts.map(account => (
                    <tr key={account.account_code}>
                      <td className="mono">{account.account_code}</td>
                      <td>{account.account_name}</td>
                      <td>{account.currency}</td>
                    </tr>
                  ))}</tbody>
                </table>
              </div>
            )}
          </section>

          <section className="panel">
            <div className="panel-head"><div><h3>Create ledger account</h3><p>Add an account to the chart of accounts.</p></div><Database size={18}/></div>
            <form onSubmit={createAccount}>
              <label className="field-label">Account code</label>
              <input className="form-input" value={accountCode} onChange={e => setAccountCode(e.target.value)} placeholder="e.g. BANK_ACCOUNT" required />
              <label className="field-label">Account name</label>
              <input className="form-input" value={accountName} onChange={e => setAccountName(e.target.value)} placeholder="e.g. Bank Account" required />
              <label className="field-label">Currency</label>
              <select className="form-input" value={accountCurrency} onChange={e => setAccountCurrency(e.target.value)}>
                <option value="INR">INR</option>
                <option value="USD">USD</option>
                <option value="EUR">EUR</option>
              </select>
              <div className="action-row">
                <button className="primary-btn" type="submit" disabled={savingAccount}>
                  {savingAccount ? 'Creating...' : 'Create account'}
                </button>
              </div>
            </form>
          </section>

          <section className="panel">
            <div className="panel-head"><div><h3>Post journal entry</h3><p>Post equal debit and credit lines to two ledger accounts.</p></div><BookOpen size={18}/></div>
            <form onSubmit={postEntry}>
              <label className="field-label">Reference</label>
              <input className="form-input" value={reference} onChange={e => setReference(e.target.value)} placeholder="e.g. PAY-ORDER-1002" required />
              <label className="field-label">Description</label>
              <input className="form-input" value={description} onChange={e => setDescription(e.target.value)} placeholder="Describe this journal entry" required />
              <label className="field-label">Currency</label>
              <select className="form-input" value={entryCurrency} onChange={e => setEntryCurrency(e.target.value)}>
                {(availableCurrencies.length ? availableCurrencies : ['INR']).map(currency => <option key={currency} value={currency}>{currency}</option>)}
              </select>
              <label className="field-label">Debit account</label>
              <select className="form-input" value={debitAccount} onChange={e => setDebitAccount(e.target.value)} required>
                <option value="">Select debit account</option>
                {compatibleAccounts.map(account => <option key={account.account_code} value={account.account_code}>{account.account_code} — {account.account_name}</option>)}
              </select>
              <label className="field-label">Credit account</label>
              <select className="form-input" value={creditAccount} onChange={e => setCreditAccount(e.target.value)} required>
                <option value="">Select credit account</option>
                {compatibleAccounts.map(account => <option key={account.account_code} value={account.account_code}>{account.account_code} — {account.account_name}</option>)}
              </select>
              <label className="field-label">Amount ({entryCurrency})</label>
              <input className="form-input" type="number" min="0.01" step="0.01" value={amount} onChange={e => setAmount(e.target.value)} placeholder="5000.00" required />
              <p className="field-help">The amount is entered in major currency units and converted to minor units before posting. The form creates equal debit and credit lines.</p>
              <div className="action-row">
                <button className="primary-btn" type="submit" disabled={postingEntry || compatibleAccounts.length < 2}>
                  {postingEntry ? 'Posting...' : 'Post balanced journal entry'}
                </button>
              </div>
              {compatibleAccounts.length < 2 && <p className="field-help">Create at least two accounts in the selected currency before posting a journal entry.</p>}
            </form>
          </section>

          <section className="panel">
            <div className="panel-head"><div><h3>Journal entries</h3><p>Posted debit and credit transactions.</p></div><Status value="POSTED" /></div>
            {entries.length === 0 ? (
              <Empty icon={BookOpen} title="No journal entries found" detail="Posted journal entries will appear here." />
            ) : (
              <div className="table-scroll">
                <table>
                  <thead><tr><th>REFERENCE</th><th>DESCRIPTION</th><th>DEBIT</th><th>CREDIT</th><th>STATUS</th></tr></thead>
                  <tbody>{entries.map(entry => {
                    const lines = entry.lines || []
                    const debit = lines.filter(line => line.side === 'DEBIT').reduce((sum, line) => sum + Number(line.amount_minor || 0), 0)
                    const credit = lines.filter(line => line.side === 'CREDIT').reduce((sum, line) => sum + Number(line.amount_minor || 0), 0)
                    return (
                      <tr key={entry.entry_id}>
                        <td className="mono">{entry.reference}</td>
                        <td>{entry.description}</td>
                        <td className="amount">{money(debit, entry.currency)}</td>
                        <td className="amount">{money(credit, entry.currency)}</td>
                        <td><Status value={entry.status} /></td>
                      </tr>
                    )
                  })}</tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  )
}

const titles = {
  dashboard:['Overview','Monitor payment health and operational exceptions.'],
  transactions:['Transactions','Search and inspect payment records.'],
  incidents:['Payment incidents','Investigate conflicting payment states.'],
  reconciliation:['Reconciliation','Compare provider settlement data with internal records.'],
  providers:['Providers','View configured provider integrations.'],
  events:['Event timeline','Reconstruct the sequence of payment events.'],
  audit:['Audit trail','Review investigation and resolution activity.'],
  ledger:['Financial ledger','Review balanced financial journal entries.'],
}

function AuthScreen({onAuthenticated}) {
  const [mode,setMode]=useState('login'),[email,setEmail]=useState(''),[name,setName]=useState(''),[password,setPassword]=useState('')
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[message,setMessage]=useState('')
  const submit=async(e)=>{e.preventDefault();setBusy(true);setError('');setMessage('');try{
    if(mode==='register'){await api.register({email,full_name:name,password});setMessage('Account created. Signing you in…')}
    await api.login(email,password);const current=await api.me();onAuthenticated(current)
  }catch(err){setError(err.message)}finally{setBusy(false)}}
  return <div className="auth-shell"><div className="auth-card"><div className="auth-brand"><div className="brand-mark"><ShieldCheck size={22}/></div><div><b>PayShield</b><small>PAYMENT OPERATIONS</small></div></div><div className="eyebrow">{mode==='login'?'SECURE WORKSPACE ACCESS':'CREATE WORKSPACE ACCOUNT'}</div><h1>{mode==='login'?'Welcome back':'Create your account'}</h1><p className="auth-subtitle">{mode==='login'?'Sign in to review payment events and incidents.':'The first registered account in an empty database becomes Admin.'}</p>
    <form onSubmit={submit} className="auth-form">{mode==='register'&&<><label>Full name</label><input className="form-input" required minLength={2} value={name} onChange={e=>setName(e.target.value)} placeholder="Your name"/></>}
      <label>Email address</label><input className="form-input" type="email" required value={email} onChange={e=>setEmail(e.target.value)} placeholder="you@example.com"/>
      <label>Password</label><input className="form-input" type="password" required minLength={10} value={password} onChange={e=>setPassword(e.target.value)} placeholder="At least 10 characters"/>
      {error&&<div className="error-box">{error}</div>}{message&&<div className="success-box">{message}</div>}<button className="primary-btn auth-submit" disabled={busy}>{busy?'Please wait…':mode==='login'?'Sign in':'Create account'}</button>
    </form><div className="auth-switch">{mode==='login'?"Don't have an account?":"Already registered?"} <button onClick={()=>{setMode(mode==='login'?'register':'login');setError('');setMessage('')}}>{mode==='login'?'Create account':'Sign in'}</button></div><div className="auth-note">Local portfolio environment · Use a strong unique password.</div>
  </div></div>
}

export default function App() {
  const [page,setPage]=useState('dashboard'),[mobileOpen,setMobileOpen]=useState(false)
  const [payments,setPayments]=useState([]),[incidents,setIncidents]=useState([]),[analytics,setAnalytics]=useState({})
  const [connected,setConnected]=useState(false),[loading,setLoading]=useState(true),[error,setError]=useState('')
  const [selectedIncident,setSelectedIncident]=useState(null),[selectedPayment,setSelectedPayment]=useState(null)
  const [user,setUser]=useState(null),[authChecking,setAuthChecking]=useState(true)
  const logout=()=>{api.logout();setUser(null);setPayments([]);setIncidents([]);setSelectedIncident(null);setSelectedPayment(null)}
  useEffect(()=>{if(!localStorage.getItem('payshield_access_token')){setAuthChecking(false);return}api.me().then(setUser).catch(()=>{api.logout();setUser(null)}).finally(()=>setAuthChecking(false))},[])
  const refresh=useCallback(async()=>{if(!user)return;setLoading(true);setError('');try{
    const [p,i,h,a]=await Promise.all([api.payments(),api.incidents(),api.health(),api.analytics()])
    setPayments(p);setIncidents(i);setConnected(h.status==='ok');setAnalytics(a)
  }catch(e){setConnected(false);setError(e.message)}finally{setLoading(false)}},[user])
  useEffect(()=>{if(user)refresh()},[user,refresh])
  const headerTitle=selectedIncident?'Incident investigation':selectedPayment?'Payment details':titles[page][0]
  const openPayment=async id=>{try{setSelectedPayment(await api.payment(id))}catch(e){setError(e.message)}}
  const content=()=>{
    if(selectedIncident)return <IncidentDetail incident={selectedIncident} user={user} onBack={()=>setSelectedIncident(null)} onUpdated={fresh=>{setSelectedIncident(fresh);refresh()}}/>
    if(selectedPayment)return <PaymentDetail payment={selectedPayment} onBack={()=>setSelectedPayment(null)}/>
    switch(page){
      case 'dashboard':return <Dashboard data={{payments,incidents,analytics}} loading={loading} setPage={setPage} openPayment={openPayment}/>
      case 'transactions':return <Transactions payments={payments} openPayment={openPayment}/>
      case 'incidents':return <Incidents incidents={incidents} selectIncident={setSelectedIncident}/>
      case 'reconciliation':return <Reconciliation onRun={()=>refresh()}/>
      case 'providers':return <Providers/>
      case 'events':return <EventTimeline payments={payments}/>
      case 'audit':return ['ADMIN','AUDITOR'].includes(user?.role)?<Audit/>:<Empty title="Access restricted" detail="Audit records are available to Admin and Auditor roles."/>
      case 'ledger':return <Ledger/>
      default:return null
    }
  }
  if(authChecking)return <div className="loading auth-loading">Checking your session…</div>
  if(!user)return <AuthScreen onAuthenticated={setUser}/>
  return <div className="app-shell"><Sidebar page={page} setPage={p=>{setPage(p);setSelectedIncident(null);setSelectedPayment(null)}} open={mobileOpen} close={()=>setMobileOpen(false)} user={user} onLogout={logout}/><div className="main-area"><Header title={headerTitle} subtitle={selectedIncident?'Review evidence, assignment and investigation history.':selectedPayment?'Review payment state and event history.':titles[page][1]} onMenu={()=>setMobileOpen(true)} connected={connected} refresh={refresh}/><main className="main-content">{error&&<div className="global-error"><AlertTriangle size={16}/>{error}<button onClick={()=>setError('')}><X size={15}/></button></div>}{loading&&page==='dashboard'?<div className="loading">Connecting to PayShield API…</div>:content()}<footer>PayShield workspace <span>•</span> Authenticated session <span>•</span> Provider integrations are not live</footer></main></div></div>
}

function PaymentDetail({payment,onBack}) {
  const [events,setEvents]=useState([])
  useEffect(()=>{api.events(payment.payment_id).then(setEvents).catch(()=>setEvents([]))},[payment.payment_id])
  return <div className="page-stack"><button className="back-btn" onClick={onBack}><ArrowLeft size={15}/> Back to transactions</button><div className="page-intro"><div><div className="eyebrow">PAYMENT RECORD</div><h2>{payment.merchant_reference}</h2><p className="mono">{payment.payment_id}</p></div><Status value={payment.provider_status}/></div>
    <div className="metrics-grid"><Metric label="Amount" value={money(payment.amount_minor,payment.currency)} sub="Minor units stored in database" icon={Wallet}/><Metric label="Merchant status" value={payment.merchant_status} sub="Latest merchant event" icon={Activity}/><Metric label="Provider status" value={payment.provider_status} sub={payment.provider} icon={Landmark}/><Metric label="Events received" value={events.length} sub="Stored event history" icon={Webhook}/></div>
    <section className="panel"><div className="panel-head"><div><h3>Payment event history</h3><p>Chronological event records</p></div></div>{!events.length?<Empty title="No events yet" detail="Send payment events to see the transaction history."/>:<div className="timeline">{events.map(e=><div className="timeline-item" key={e.event_id}><div className="timeline-dot"/><div className="timeline-content"><div className="timeline-head"><b>{e.event_type}</b><Status value={e.status}/></div><p>{e.source} · {e.provider}</p><small>{date(e.occurred_at)}</small></div></div>)}</div>}</section>
  </div>
}
