import { useEffect, useMemo, useState } from 'react'
import {
  Activity, AlertTriangle, ArrowDownRight, ArrowRight, ArrowUpRight, Bus, Check, ChevronDown,
  CircleHelp, Clock3, Command, Compass, Gauge, Layers3, LoaderCircle, Menu, Route, ShieldAlert,
  Sparkles, Waypoints, X,
} from 'lucide-react'
import {
  Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { api, makeScenario } from './services/api'

const NAV = [
  { id: 'overview', label: 'Overview', icon: Compass },
  { id: 'forecasting', label: 'Demand forecasting', icon: Activity },
  { id: 'fleet', label: 'Fleet optimization', icon: Bus },
  { id: 'performance', label: 'Performance', icon: Gauge },
  { id: 'disruptions', label: 'Disruption simulator', icon: ShieldAlert },
]
const DISRUPTIONS = [
  { kind: 'route_disruption', title: 'Route outage', detail: 'Take route buses out of service', needsRoute: true },
  { kind: 'reduced_bus_availability', title: 'Reduced bus availability', detail: 'Reduce available buses by a percentage', needsFactor: true },
  { kind: 'increased_demand', title: 'Increased passenger demand', detail: 'Apply a demand multiplier', needsFactor: true },
  { kind: 'increased_travel_time', title: 'Increased travel time', detail: 'Apply a travel time multiplier', needsFactor: true },
]

function App() {
  const [page, setPage] = useState('overview')
  const [dataset, setDataset] = useState(null)
  const [scenario, setScenario] = useState([])
  const [comparison, setComparison] = useState(null)
  const [optimization, setOptimization] = useState(null)
  const [forecastResult, setForecastResult] = useState(null)
  const [simulation, setSimulation] = useState(null)
  const [health, setHealth] = useState('connecting')
  const [bootLoading, setBootLoading] = useState(true)
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [menuOpen, setMenuOpen] = useState(false)
  const [forecastSelection, setForecastSelection] = useState({ route_id: '', stop_id: '', time_period: 'morning' })
  const [disruptionSelection, setDisruptionSelection] = useState({})
  const [disruptionFactors, setDisruptionFactors] = useState({ reduced_bus_availability: 0.5, increased_demand: 1.25, increased_travel_time: 1.5 })
  const [disruptionRoute, setDisruptionRoute] = useState('')

  useEffect(() => {
    let cancelled = false
    async function boot() {
      setBootLoading(true)
      setError('')
      try {
        const [healthData, data] = await Promise.all([api.health(), api.dataset()])
        if (cancelled) return
        setHealth(healthData.status === 'healthy' ? 'online' : 'degraded')
        setDataset(data)
        if (!Array.isArray(data.records) || data.records.length === 0) {
          setError('The backend dataset contains no records. Add scenario rows before running forecasts or fleet analysis.')
          return
        }
        const first = data.records[0]
        setForecastSelection({ route_id: first.route_id, stop_id: first.stop_id, time_period: first.time_period })
        setDisruptionRoute(data.routes[0] || '')
        const fitted = await api.forecast(data.records.map(({ route_id, stop_id, time_period }) => ({ route_id, stop_id, time_period })))
        if (cancelled) return
        const nextScenario = makeScenario(data.records, fitted.forecasts)
        const [compareData, optimized] = await Promise.all([api.compare(nextScenario), api.optimize(nextScenario)])
        if (cancelled) return
        setScenario(nextScenario)
        setForecastResult(fitted)
        setComparison(compareData)
        setOptimization(optimized)
      } catch (e) {
        if (!cancelled) {
          setHealth('offline')
          setError(e.message)
        }
      } finally {
        if (!cancelled) setBootLoading(false)
      }
    }
    boot()
    return () => { cancelled = true }
  }, [])

  const routes = dataset?.routes || []
  const stops = useMemo(() => dataset?.records.filter(r => r.route_id === forecastSelection.route_id).map(r => r.stop_id).filter((v, i, a) => a.indexOf(v) === i) || [], [dataset, forecastSelection.route_id])
  const currentPage = NAV.find(item => item.id === page)

  function navigate(id) {
    setPage(id)
    setMenuOpen(false)
    setError('')
  }
  async function runAction(name, operation, apply) {
    setBusy(name)
    setError('')
    try {
      apply(await operation())
      setHealth('online')
    } catch (e) {
      if (e.message.startsWith('Cannot reach TRANSITMIND API')) setHealth('offline')
      setError(e.message)
    } finally { setBusy('') }
  }
  async function runForecast() {
    await runAction('forecast', () => api.forecast([forecastSelection]), setForecastResult)
  }
  async function runOptimization() {
    await runAction('optimize', () => api.optimize(scenario), setOptimization)
  }
  async function runComparison() {
    await runAction('compare', () => api.compare(scenario), setComparison)
  }
  async function runSimulation() {
    const disruptions = DISRUPTIONS.filter(item => disruptionSelection[item.kind]).map(item => ({
      kind: item.kind,
      ...(item.needsRoute ? { route_id: disruptionRoute } : {}),
      ...(item.needsFactor ? { factor: Number(disruptionFactors[item.kind]) } : {}),
    }))
    await runAction('simulate', () => api.simulate(scenario, disruptions), setSimulation)
  }
  function updateForecast(key, value) {
    setForecastSelection(old => {
      if (key === 'route_id') {
        const nextStop = dataset.records.find(r => r.route_id === value)?.stop_id || ''
        return { ...old, route_id: value, stop_id: nextStop }
      }
      return { ...old, [key]: value }
    })
  }

  const demandChartData = useMemo(() => {
    if (!dataset) return []
    return dataset.time_periods.map(period => {
      const row = { period: period[0].toUpperCase() + period.slice(1) }
      dataset.routes.forEach(route => {
        row[route] = dataset.records.filter(item => item.time_period === period && item.route_id === route)
          .reduce((sum, item) => sum + item.passenger_demand, 0)
      })
      return row
    })
  }, [dataset])

  const allocationRows = optimization?.allocations || []
  const metricData = comparison ? [
    { metric: 'Served demand', baseline: comparison.baseline.demand_served, optimized: comparison.optimized.demand_served },
    { metric: 'Unserved demand', baseline: comparison.baseline.unserved_demand, optimized: comparison.optimized.unserved_demand },
  ] : []

  return (
    <div className="app-shell">
      <aside className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`}>
        <div className="brand-lockup">
          <div className="brand-mark"><Waypoints size={20} strokeWidth={2.2} /></div>
          <div><div className="brand-name">TRANSIT<span>MIND</span></div><div className="brand-sub">NETWORK INTELLIGENCE</div></div>
          <button className="icon-button mobile-close" aria-label="Close menu" onClick={() => setMenuOpen(false)}><X size={18} /></button>
        </div>
        <div className="workspace-label">OPERATIONS</div>
        <nav className="nav-list" aria-label="Main navigation">
          {NAV.map(item => {
            const Icon = item.icon
            return <button key={item.id} onClick={() => navigate(item.id)} className={`nav-item ${page === item.id ? 'active' : ''}`}>
              <Icon size={17} strokeWidth={1.8} /><span>{item.label}</span>{item.id === 'disruptions' && <span className="nav-new">SIM</span>}
            </button>
          })}
        </nav>
        <div className="sidebar-spacer" />
        <div className="fleet-health-card">
          <div className="health-card-top"><span className={`status-dot ${health}`} /> <span>API connection</span><span className="health-state">{health === 'online' ? 'LIVE' : health.toUpperCase()}</span></div>
          <div className="health-caption">{health === 'online' ? 'FastAPI services responding' : 'Waiting for backend response'}</div>
          <div className="health-track"><span className={health === 'online' ? 'track-live' : ''} /></div>
        </div>
        <div className="sidebar-footer"><div className="avatar">TM</div><div><b>Transit operations</b><small>Control workspace</small></div><CircleHelp size={16} className="help-icon" /></div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div className="topbar-left"><button className="icon-button mobile-menu" aria-label="Open menu" onClick={() => setMenuOpen(true)}><Menu size={20} /></button><div className="breadcrumb">Workspace <span>/</span> <b>{currentPage?.label}</b></div></div>
          <div className="topbar-right"><div className="live-pill"><i /> SYNTHETIC DATA ENVIRONMENT</div><div className="topbar-date"><span className="date-bullet" /> SYSTEM READY</div></div>
        </header>
        <div className="page-wrap">
          <div className="page-heading">
            <div><div className="eyebrow"><span className="eyebrow-line" /> TRANSIT OPERATIONS / 01</div><h1>{currentPage?.label}</h1><p>{pageDescription(page)}</p></div>
            <div className="heading-actions"><div className="scenario-chip"><span className="scenario-mark"><Layers3 size={15} /></span><span><b>Demo network</b><small>{dataset?.routes.length || '—'} routes · synthetic records</small></span><ChevronDown size={14} className="muted-icon" /></div></div>
          </div>
          {error && <div className="error-banner" role="alert"><AlertTriangle size={18} /><div><b>Request failed</b><span>{error}</span></div><button className="icon-button" onClick={() => setError('')} aria-label="Dismiss error"><X size={16} /></button></div>}
          {bootLoading ? <LoadingPanel /> : !dataset ? <EmptyPanel title="Backend unavailable" detail="No local or sample metrics are shown. Start the FastAPI backend and retry." action={<button className="button-primary" onClick={() => window.location.reload()}>Retry connection <ArrowRight size={16} /></button>} /> : !dataset.records?.length ? <EmptyPanel title="No dataset records" detail="The backend connected, but it returned no scenario records. No dashboard metrics can be calculated." action={<button className="button-secondary" onClick={() => window.location.reload()}>Retry dataset request <ArrowRight size={15} /></button>} /> : <>
            {page === 'overview' && <Overview dataset={dataset} comparison={comparison} demandChartData={demandChartData} busy={busy} onRefresh={runComparison} />}
            {page === 'forecasting' && <Forecasting dataset={dataset} selection={forecastSelection} stops={stops} result={forecastResult} busy={busy === 'forecast'} onChange={updateForecast} onRun={runForecast} />}
            {page === 'fleet' && <Fleet optimization={optimization} scenario={scenario} rows={allocationRows} busy={busy === 'optimize'} onRun={runOptimization} />}
            {page === 'performance' && <Performance comparison={comparison} chartData={metricData} busy={busy === 'compare'} onRun={runComparison} />}
            {page === 'disruptions' && <Disruptions dataset={dataset} selection={disruptionSelection} setSelection={setDisruptionSelection} factors={disruptionFactors} setFactors={setDisruptionFactors} route={disruptionRoute} setRoute={setDisruptionRoute} result={simulation} busy={busy === 'simulate'} onRun={runSimulation} />}
          </>}
          <footer className="page-footer"><span>TRANSITMIND <i>·</i> NETWORK PLANNING SYSTEM</span><span>MODEL OUTPUTS ARE ESTIMATES <i>·</i> SYNTHETIC DATA ONLY</span></footer>
        </div>
      </main>
    </div>
  )
}

function pageDescription(page) {
  return {
    overview: 'A live readout of forecast demand and service capacity across the demo network.',
    forecasting: 'Estimate passenger demand by route, stop and time period.',
    fleet: 'Allocate the available route fleet against forecast demand and inspect the solver rationale.',
    performance: 'Compare a round-robin baseline with demand-led allocation using the same scenario inputs.',
    disruptions: 'Stress-test fleet and demand conditions against the current forecast scenario.',
  }[page]
}

function Overview({ dataset, comparison, demandChartData, busy, onRefresh }) {
  if (!comparison) return <EmptyPanel title="Comparison is not available" detail="The backend did not return a comparison for the current scenario." />
  const data = comparison.optimized
  const total = data.passenger_demand
  const servedPercent = total ? (data.demand_served / total) * 100 : 0
  return <>
    <section className="metric-grid">
      <MetricCard label="Forecast passenger demand" value={formatNumber(total)} unit="passengers" icon={Activity} tone="mint" note={`${dataset.row_count} synthetic records`} />
      <MetricCard label="Demand served" value={formatNumber(data.demand_served)} unit="passengers" icon={Check} tone="blue" note={`${servedPercent.toFixed(1)}% of forecast demand`} />
      <MetricCard label="Unserved demand" value={formatNumber(data.unserved_demand)} unit="passengers" icon={AlertTriangle} tone="amber" note="Capacity gap in this scenario" />
      <MetricCard label="Fleet utilization" value={`${(data.fleet_utilization * 100).toFixed(1)}%`} unit="available fleet" icon={Bus} tone="purple" note="Across route and time periods" />
    </section>
    <div className="content-grid overview-grid">
      <section className="panel chart-panel">
        <PanelHeading eyebrow="DEMAND PROFILE" title="Passenger demand by period" detail="Synthetic observed values · grouped by route" />
        <div className="chart-legend"><span><i className="legend-dot mint-dot" /> R1</span><span><i className="legend-dot blue-dot" /> R2</span><span className="chart-unit">PASSENGERS</span></div>
        <div className="chart-box"><ResponsiveContainer width="100%" height="100%"><BarChart data={demandChartData} margin={{ top: 12, right: 8, left: -18, bottom: 0 }} barGap={8}>
          <CartesianGrid stroke="#26323a" vertical={false} strokeDasharray="3 5" /><XAxis dataKey="period" tick={{ fill: '#8a969f', fontSize: 11 }} axisLine={false} tickLine={false} /><YAxis tick={{ fill: '#6f7c85', fontSize: 10 }} axisLine={false} tickLine={false} />
          <Tooltip content={<ChartTooltip />} /><Bar dataKey="R1" fill="#52d6ad" radius={[4, 4, 0, 0]} maxBarSize={35} /><Bar dataKey="R2" fill="#72a5ff" radius={[4, 4, 0, 0]} maxBarSize={35} />
        </BarChart></ResponsiveContainer></div>
        <div className="chart-foot"><span><span className="foot-dot" /> Source: bundled synthetic dataset</span><span>3 TIME WINDOWS</span></div>
      </section>
      <section className="panel service-panel">
        <PanelHeading eyebrow="SERVICE DELIVERY" title="Current scenario" detail="Optimized allocation · forecast inputs" />
        <div className="service-score"><div className="score-ring" style={{ '--score': `${servedPercent}%` }}><span><b>{servedPercent.toFixed(0)}</b><small>%</small></span></div><div><div className="score-title">Demand coverage</div><p>Passenger demand met at current route capacity.</p></div></div>
        <div className="service-divider" />
        <div className="service-stat"><span>Estimated wait time</span><b>{data.estimated_waiting_time_minutes.toFixed(1)} <small>min</small></b></div>
        <div className="service-stat"><span>Baseline served</span><b>{formatNumber(comparison.baseline.demand_served)} <small>riders</small></b></div>
        <div className="service-stat"><span>Optimized served</span><b className="mint-text">{formatNumber(data.demand_served)} <small>riders</small></b></div>
        <div className="panel-note"><CircleHelp size={14} /> Wait time is a demand-weighted half-headway estimate.</div>
        <button className="button-quiet full-button" disabled={busy} onClick={onRefresh}>{busy ? <><LoaderCircle className="spin" size={15} /> Recalculating</> : <>Refresh performance <ArrowRight size={15} /></>}</button>
      </section>
    </div>
    <section className="panel network-panel">
      <div className="network-head"><PanelHeading eyebrow="NETWORK INVENTORY" title="Routes & operating windows" detail={dataset.availability_semantics} /><span className="data-count">{dataset.records.length} <small>scenario rows</small></span></div>
      <div className="route-strip">{dataset.routes.map((route, i) => {
        const rows = dataset.records.filter(r => r.route_id === route)
        const stops = [...new Set(rows.map(r => r.stop_id))]
        return <div className="route-item" key={route}><div className={`route-icon route-tone-${i % 2}`}><Route size={16} /></div><div className="route-item-copy"><b>{route} <small>DEMO ROUTE</small></b><span>{stops.join(' · ')}</span></div><div className="route-item-meta"><b>{rows[0].available_buses}</b><span>fleet buses</span></div><div className="route-periods">{dataset.time_periods.map(period => <i key={period}>{period.slice(0, 3).toUpperCase()}</i>)}</div></div>
      })}</div>
      <div className="synthetic-callout"><Sparkles size={15} /><span><b>Synthetic environment</b> — all demand and fleet values are generated examples, not real-world transit data.</span></div>
    </section>
  </>
}

function Forecasting({ dataset, selection, stops, result, busy, onChange, onRun }) {
  const forecast = result?.forecasts?.find(item => item.route_id === selection.route_id && item.stop_id === selection.stop_id && item.time_period === selection.time_period)
    || result?.forecasts?.[0]
  const metrics = result?.evaluation_metrics
  return <>
    <section className="panel forecast-control-panel">
      <PanelHeading eyebrow="FORECAST REQUEST" title="Choose a service segment" detail="Inputs are validated against the synthetic network in the API." />
      <div className="form-row">
        <SelectField label="ROUTE" value={selection.route_id} onChange={v => onChange('route_id', v)} options={dataset.routes.map(v => [v, v])} />
        <SelectField label="BUS STOP" value={selection.stop_id} onChange={v => onChange('stop_id', v)} options={stops.map(v => [v, v])} />
        <SelectField label="TIME PERIOD" value={selection.time_period} onChange={v => onChange('time_period', v)} options={dataset.time_periods.map(v => [v, v[0].toUpperCase() + v.slice(1)])} />
        <button className="button-primary forecast-button" disabled={busy || !selection.stop_id} onClick={onRun}>{busy ? <><LoaderCircle size={16} className="spin" /> Forecasting</> : <><Activity size={16} /> Run forecast</>}</button>
      </div>
    </section>
    {forecast ? <div className="forecast-result-grid">
      <section className="panel forecast-hero"><div className="forecast-orbit"><div className="orbit-core"><Activity size={23} /></div><i /><i /></div><div className="forecast-hero-copy"><div className="eyebrow">PREDICTED PASSENGER DEMAND</div><div className="forecast-number">{formatNumber(forecast.predicted_demand)} <span>passengers</span></div><div className="forecast-location"><Route size={14} /> {forecast.route_id} <span>/</span> {forecast.stop_id} <span>/</span> {capitalize(forecast.time_period)}</div></div><div className="forecast-tag"><span className="status-dot online" /> API RESULT</div></section>
      <section className="panel metric-explainer"><PanelHeading eyebrow="MODEL CHECK" title="Evaluation metrics" detail="Leave-one-out cross-validation" /><div className="mini-metric-row"><MiniMetric label="Mean absolute error" value={metrics ? metrics.mae.toFixed(2) : '—'} suffix="passengers" /><MiniMetric label="Root mean squared error" value={metrics ? metrics.rmse.toFixed(2) : '—'} suffix="passengers" /><MiniMetric label="R² score" value={metrics ? metrics.r2.toFixed(3) : '—'} suffix="fit score" /></div><div className="synthetic-callout"><AlertTriangle size={15} /><span><b>Interpret with care</b> — the model is trained and evaluated on only {dataset.row_count} synthetic rows. Scores do not represent real-world accuracy.</span></div></section>
    </div> : <EmptyPanel title="No forecast response yet" detail="Choose a route, stop, and time period, then run the forecast." />}
    <section className="panel forecast-table-panel"><PanelHeading eyebrow="SAMPLE DISTRIBUTION" title="Demand values by operating window" detail="Source values returned from the dataset endpoint." /><div className="compact-chart"><ResponsiveContainer width="100%" height="100%"><LineChart data={dataset.records.filter(r => r.route_id === selection.route_id && r.stop_id === selection.stop_id)} margin={{ top: 12, right: 18, bottom: 0, left: 2 }}><CartesianGrid stroke="#26323a" vertical={false} strokeDasharray="3 5" /><XAxis dataKey="time_period" tickFormatter={capitalize} tick={{ fill: '#8a969f', fontSize: 11 }} axisLine={false} tickLine={false} /><YAxis tick={{ fill: '#6f7c85', fontSize: 10 }} axisLine={false} tickLine={false} /><Tooltip content={<ChartTooltip />} /><Line dataKey="passenger_demand" name="Synthetic observed demand" type="monotone" stroke="#52d6ad" strokeWidth={2.5} dot={{ fill: '#52d6ad', r: 4, strokeWidth: 0 }} /></LineChart></ResponsiveContainer></div></section>
  </>
}

function Fleet({ optimization, scenario, rows, busy, onRun }) {
  if (!optimization) return <EmptyPanel title="Optimization is not available" detail="The backend did not return a fleet allocation for this scenario." />
  const totalAllocated = rows.reduce((sum, row) => sum + row.allocated_buses, 0)
  const totalAvailable = scenario.reduce((sum, row, i) => sum + (scenario.findIndex(x => x.route_id === row.route_id && x.time_period === row.time_period) === i ? row.available_buses : 0), 0)
  return <>
    <div className="section-toolbar"><div className="solver-pill"><span className="status-dot online" /> SOLVER <b>{optimization.solver_status}</b></div><div className="toolbar-spacer" /><span className="toolbar-caption">SCENARIO: FORECAST DEMAND / SHARED ROUTE-PERIOD FLEET</span><button className="button-primary" disabled={busy} onClick={onRun}>{busy ? <><LoaderCircle size={15} className="spin" /> Solving</> : <><Command size={15} /> Run optimization</>}</button></div>
    <section className="fleet-summary-grid"><SummaryTile label="Allocated buses" value={totalAllocated} sub="solver assignment" icon={Bus} color="mint" /><SummaryTile label="Available inventory" value={totalAvailable} sub="route-period fleet" icon={Layers3} color="blue" /><SummaryTile label="Served demand" value={formatNumber(rows.reduce((s, r) => s + r.demand_served, 0))} sub="passengers" icon={Check} color="purple" /><SummaryTile label="Unserved demand" value={formatNumber(rows.reduce((s, r) => s + r.unserved_demand, 0))} sub="passengers" icon={AlertTriangle} color="amber" /></section>
    <section className="panel allocation-panel"><div className="table-header"><PanelHeading eyebrow="SOLVER OUTPUT" title="Allocation by route and stop" detail="Explanations and constraints are returned by the optimization service." /><span className="solver-mark"><Command size={16} /> CP-SAT</span></div><div className="table-scroll"><table><thead><tr><th>ROUTE / STOP</th><th>PERIOD</th><th>BUSES<br /><small>ALLOC / AVAILABLE</small></th><th>DEMAND</th><th>SERVED</th><th>UNSERVED</th><th>DECISION EXPLANATION</th></tr></thead><tbody>{rows.map((row, i) => <tr key={`${row.route_id}-${row.stop_id}-${row.time_period}`}><td><b className="route-table-name"><span className={`table-route-dot tone-${i % 2}`} />{row.route_id}<i>/</i>{row.stop_id}</b></td><td><span className="period-label">{capitalize(row.time_period)}</span></td><td><div className="bus-count"><b>{row.allocated_buses}</b><span>/ {row.available_buses}</span></div><div className="bus-progress"><i style={{ width: `${row.available_buses ? Math.min(100, row.allocated_buses / row.available_buses * 100) : 0}%` }} /></div></td><td>{formatNumber(row.predicted_demand)}</td><td className="mint-text">{formatNumber(row.demand_served)}</td><td className={row.unserved_demand ? 'amber-text' : 'muted-cell'}>{formatNumber(row.unserved_demand)}</td><td><div className="decision-copy"><span>{row.explanation}</span><button title={row.constraints.join('\n')} aria-label={`Constraints for ${row.route_id} ${row.stop_id}`}><CircleHelp size={15} /></button></div></td></tr>)}</tbody></table></div><div className="table-foot"><span><i className="foot-dot" /> Allocation from live API response</span><span>{rows.length} ROUTE-STOP PERIODS</span></div></section>
    <div className="optimization-note"><Waypoints size={17} /><div><b>How the solver allocates</b><span>It first maximizes passengers served across each shared route-period inventory, then minimizes bus count for equal service. Remaining demand is capacity-constrained and shown per stop.</span></div></div>
  </>
}

function Performance({ comparison, chartData, busy, onRun }) {
  if (!comparison) return <EmptyPanel title="Comparison is not available" detail="The backend did not return baseline and optimized metrics." />
  const metrics = [
    { label: 'Passenger demand served', key: 'demand_served', unit: 'passengers', positive: 'higher' },
    { label: 'Unserved demand', key: 'unserved_demand', unit: 'passengers', positive: 'lower' },
    { label: 'Fleet utilization', key: 'fleet_utilization', unit: '%', positive: 'context' },
    { label: 'Estimated waiting time', key: 'estimated_waiting_time_minutes', unit: 'min', positive: 'lower' },
  ]
  function showValue(key, value) { return key === 'fleet_utilization' ? `${(value * 100).toFixed(1)}%` : key === 'estimated_waiting_time_minutes' ? `${value.toFixed(1)} min` : formatNumber(value) }
  return <>
    <div className="section-toolbar"><div className="comparison-label"><span className="legend-dot slate-dot" /> ROUND-ROBIN BASELINE <ArrowRight size={14} /><span className="legend-dot mint-dot" /> DEMAND-LED OPTIMIZED</div><div className="toolbar-spacer" /><button className="button-secondary" disabled={busy} onClick={onRun}>{busy ? <><LoaderCircle size={15} className="spin" /> Comparing</> : <>Recalculate comparison <ArrowRight size={15} /></>}</button></div>
    <section className="comparison-grid">{metrics.map((metric, i) => {
      const baseline = comparison.baseline[metric.key]
      const optimized = comparison.optimized[metric.key]
      const change = optimized - baseline
      const favorable = metric.positive === 'higher' ? change > 0 : metric.positive === 'lower' ? change < 0 : false
      const same = Math.abs(change) < 0.0001
      return <div className={`compare-card ${i === 0 ? 'compare-card-featured' : ''}`} key={metric.key}><div className="compare-label">{metric.label}</div><div className="compare-values"><div><small>BASELINE</small><b>{showValue(metric.key, baseline)}</b></div><ArrowRight size={15} /><div><small>OPTIMIZED</small><b className={favorable ? 'mint-text' : ''}>{showValue(metric.key, optimized)}</b></div></div><div className={`change-pill ${same ? 'neutral-change' : favorable ? 'good-change' : 'bad-change'}`}>{same ? <><span className="equals-sign">=</span> No change</> : <>{favorable ? <ArrowUpRight size={13} /> : <ArrowDownRight size={13} />}{metric.key === 'fleet_utilization' ? `${Math.abs(change * 100).toFixed(1)} pp` : formatNumber(Math.abs(change))} change</>}</div></div>
    })}</section>
    <section className="panel comparison-chart-panel"><div className="table-header"><PanelHeading eyebrow="CALCULATED OUTCOMES" title="Baseline vs optimized" detail="Values are the exact metrics returned by /api/compare; fleet utilization is shown in percent." /><div className="chart-legend"><span><i className="legend-dot slate-dot" />Baseline</span><span><i className="legend-dot mint-dot" />Optimized</span></div></div><div className="compare-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={chartData} margin={{ top: 10, right: 20, bottom: 0, left: -10 }} barGap={5}><CartesianGrid stroke="#26323a" vertical={false} strokeDasharray="3 5" /><XAxis dataKey="metric" tick={{ fill: '#8a969f', fontSize: 11 }} axisLine={false} tickLine={false} /><YAxis tick={{ fill: '#6f7c85', fontSize: 10 }} axisLine={false} tickLine={false} /><Tooltip content={<ChartTooltip />} /><Legend wrapperStyle={{ display: 'none' }} /><Bar dataKey="baseline" name="Baseline" fill="#5d6b77" radius={[4, 4, 0, 0]} maxBarSize={36} /><Bar dataKey="optimized" name="Optimized" fill="#52d6ad" radius={[4, 4, 0, 0]} maxBarSize={36} /></BarChart></ResponsiveContainer></div><div className="wait-assumption"><Clock3 size={15} /><span>{comparison.waiting_time_method}</span></div></section>
    <div className="synthetic-callout wide-callout"><AlertTriangle size={16} /><span>Results are scenario calculations, not a performance guarantee. In this run, the optimized plan {comparison.optimized.demand_served === comparison.baseline.demand_served ? 'served the same number of passengers as the baseline.' : comparison.optimized.demand_served > comparison.baseline.demand_served ? `served ${formatNumber(comparison.optimized.demand_served - comparison.baseline.demand_served)} more passengers than the baseline.` : `served ${formatNumber(comparison.baseline.demand_served - comparison.optimized.demand_served)} fewer passengers than the baseline.`}</span></div>
  </>
}

function Disruptions({ dataset, selection, setSelection, factors, setFactors, route, setRoute, result, busy, onRun }) {
  const [expanded, setExpanded] = useState(true)
  const available = dataset.records.reduce((sum, row, i, all) => sum + (all.findIndex(r => r.route_id === row.route_id && r.time_period === row.time_period) === i ? row.available_buses : 0), 0)
  return <>
    <div className="disruption-layout">
      <section className="panel disruption-builder"><div className="table-header"><PanelHeading eyebrow="SCENARIO BUILDER" title="Configure disruptions" detail="Select one or more changes. The backend applies them in order to a copy of the forecast scenario." /><button className="icon-button collapse-button" onClick={() => setExpanded(v => !v)} aria-label="Toggle scenario controls">{expanded ? <ChevronDown size={17} /> : <ArrowRight size={17} />}</button></div>
        {expanded && <><div className="route-select-row"><div><label className="field-label">AFFECTED ROUTE</label><p>Used for route outage; optional filter for other changes.</p></div><select value={route} onChange={e => setRoute(e.target.value)}>{dataset.routes.map(v => <option key={v} value={v}>{v}</option>)}</select></div>
          <div className="disruption-options">{DISRUPTIONS.map((item, index) => {
            const checked = Boolean(selection[item.kind])
            return <div className={`disruption-option ${checked ? 'option-selected' : ''}`} key={item.kind}><label className="option-check"><input type="checkbox" checked={checked} onChange={e => setSelection(old => ({ ...old, [item.kind]: e.target.checked }))} /><span className="custom-check">{checked && <Check size={12} />}</span></label><div className="option-number">0{index + 1}</div><div className="option-copy"><b>{item.title}</b><span>{item.detail}</span></div>{item.needsFactor && checked && <div className="factor-control"><input type="number" aria-label={`${item.title} factor`} value={factors[item.kind]} min={item.kind === 'reduced_bus_availability' ? 0 : 1} max="5" step="0.05" onChange={e => setFactors(old => ({ ...old, [item.kind]: e.target.value }))} /><span>×</span></div>}</div>
          })}</div>
          <div className="rounding-note"><CircleHelp size={15} /><span>Bus availability is rounded down to a whole bus. For example, 1 bus × 50% becomes 0 available buses.</span></div>
          <button className="button-primary run-scenario-button" onClick={onRun} disabled={busy || !Object.values(selection).some(Boolean)}>{busy ? <><LoaderCircle size={16} className="spin" /> Simulating conditions</> : <><ShieldAlert size={16} /> Run disruption scenario</>}</button>
          {!Object.values(selection).some(Boolean) && <div className="form-hint">Select at least one disruption to run a scenario.</div>}
        </>}
      </section>
      <div className="scenario-aside"><div className="scenario-aside-icon"><Waypoints size={19} /></div><div className="eyebrow">SCENARIO SCOPE</div><h3>Network model</h3><div className="aside-stat"><span>Routes in dataset</span><b>{dataset.routes.length}</b></div><div className="aside-stat"><span>Stops represented</span><b>{[...new Set(dataset.records.map(r => r.stop_id))].length}</b></div><div className="aside-stat"><span>Fleet per time window</span><b>{available}</b></div><div className="aside-rule" /><p>Disruptions are applied to the current forecast-derived scenario. The original input remains unchanged for the normal comparison.</p><div className="aside-synthetic"><span className="status-dot amber-dot" /> SYNTHETIC SCENARIO</div></div>
    </div>
    {result ? <section className="panel disruption-results"><div className="table-header"><PanelHeading eyebrow="SCENARIO OUTPUT" title="Normal vs disrupted service" detail="Both outcomes were calculated by the backend from the same original scenario." /><span className="solver-mark"><Check size={15} /> SIMULATION COMPLETE</span></div><div className="applied-tags">{result.applied_disruptions.map((item, i) => <span key={`${item.kind}-${i}`}>{labelForDisruption(item.kind)}{item.route_id ? ` · ${item.route_id}` : ''}{item.factor != null && item.kind !== 'route_disruption' ? ` · ${item.factor}×` : ''}</span>)}</div><div className="simulation-metric-grid">{[
      ['Served demand', 'demand_served', 'passengers'], ['Unserved demand', 'unserved_demand', 'passengers'], ['Fleet utilization', 'fleet_utilization', 'percent'], ['Estimated wait', 'estimated_waiting_time_minutes', 'minutes'],
    ].map(([label, key, unit]) => <div className="sim-metric" key={key}><div>{label}</div><div className="sim-metric-values"><span><small>NORMAL</small><b>{displayMetric(result.normal.optimized[key], unit)}</b></span><ArrowRight size={14} /><span><small>DISRUPTED</small><b className={result.changes[key] < 0 && key !== 'fleet_utilization' ? 'amber-text' : ''}>{displayMetric(result.disrupted.optimized[key], unit)}</b></span></div><div className="sim-change">Change: {result.changes[key] > 0 ? '+' : ''}{displayMetric(result.changes[key], unit)}</div></div>)}</div><div className="disrupted-table-wrap"><h3>Disrupted allocation detail</h3><div className="table-scroll"><table><thead><tr><th>ROUTE / STOP</th><th>PERIOD</th><th>AVAILABLE</th><th>ALLOCATED</th><th>SERVED</th><th>UNSERVED</th><th>DECISION</th></tr></thead><tbody>{result.disrupted.optimized_allocations.map(row => <tr key={`${row.route_id}-${row.stop_id}-${row.time_period}`}><td><b className="route-table-name">{row.route_id}<i>/</i>{row.stop_id}</b></td><td>{capitalize(row.time_period)}</td><td>{row.available_buses}</td><td>{row.allocated_buses}</td><td className="mint-text">{row.demand_served}</td><td className={row.unserved_demand ? 'amber-text' : ''}>{row.unserved_demand}</td><td className="disrupted-explain">{row.explanation}</td></tr>)}</tbody></table></div></div></section> : <EmptyPanel title="No scenario run yet" detail="Choose one or more disruptions, then run the scenario to see calculated service impacts." compact />}
  </>
}

function MetricCard({ label, value, unit, icon: Icon, tone, note }) {
  return <div className="metric-card"><div className="metric-card-top"><span>{label}</span><span className={`metric-icon ${tone}`}><Icon size={17} strokeWidth={1.9} /></span></div><div className="metric-value">{value}<small>{unit}</small></div><div className="metric-note"><span className="note-mark">↗</span>{note}</div></div>
}
function SummaryTile({ label, value, sub, icon: Icon, color }) { return <div className="summary-tile"><span className={`summary-icon ${color}`}><Icon size={16} /></span><div><div className="summary-label">{label}</div><b>{value}</b><small>{sub}</small></div></div> }
function MiniMetric({ label, value, suffix }) { return <div className="mini-metric"><span>{label}</span><b>{value}</b><small>{suffix}</small></div> }
function PanelHeading({ eyebrow, title, detail }) { return <div className="panel-heading"><div className="eyebrow">{eyebrow}</div><h2>{title}</h2>{detail && <p>{detail}</p>}</div> }
function SelectField({ label, value, onChange, options }) { return <label className="select-field"><span>{label}</span><select value={value} onChange={e => onChange(e.target.value)}>{options.map(([v, labelText]) => <option value={v} key={v}>{labelText}</option>)}</select><ChevronDown size={14} /></label> }
function EmptyPanel({ title, detail, action, compact = false }) { return <div className={`empty-panel ${compact ? 'empty-compact' : ''}`}><div className="empty-icon"><Layers3 size={20} /></div><h3>{title}</h3><p>{detail}</p>{action}</div> }
function LoadingPanel() { return <div className="loading-panel"><LoaderCircle size={22} className="spin" /><b>Connecting to the transit network</b><span>Loading synthetic data and calculating the initial scenario from the API.</span></div> }
function ChartTooltip({ active, payload, label }) { if (!active || !payload?.length) return null; return <div className="chart-tooltip"><small>{label}</small>{payload.map(item => <div key={item.dataKey}><i style={{ background: item.color }} />{item.name || item.dataKey}<b>{typeof item.value === 'number' ? Number(item.value.toFixed(1)).toLocaleString() : item.value}</b></div>)}</div> }
function displayMetric(value, unit) { if (unit === 'percent') return `${(value * 100).toFixed(1)}%`; if (unit === 'minutes') return `${value.toFixed(1)} min`; return `${formatNumber(value)} ${unit === 'passengers' ? 'pax' : ''}`.trim() }
function labelForDisruption(kind) { return DISRUPTIONS.find(item => item.kind === kind)?.title || kind }
function formatNumber(value) { return Number(value || 0).toLocaleString(undefined, { maximumFractionDigits: 1 }) }
function capitalize(value = '') { return value ? value[0].toUpperCase() + value.slice(1) : '' }

export default App
