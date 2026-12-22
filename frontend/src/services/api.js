const API_BASE = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api').replace(/\/$/, '')
const API_ORIGIN = API_BASE.replace(/\/api$/i, '')

async function requestUrl(url, options = {}) {
  let response
  try {
    response = await fetch(url, {
      ...options,
      headers: { ...(options.body ? { 'Content-Type': 'application/json' } : {}), ...options.headers },
    })
  } catch {
    throw new Error(`Cannot reach TRANSITMIND API at ${API_ORIGIN}. Confirm the FastAPI server is running.`)
  }
  const payload = await response.json().catch(() => ({}))
  if (!response.ok) {
    const detail = typeof payload.detail === 'string'
      ? payload.detail
      : Array.isArray(payload.detail)
        ? payload.detail.map(item => `${(item.loc || []).slice(-1)[0] || 'input'}: ${item.msg}`).join('; ')
        : `Request failed (${response.status})`
    throw new Error(detail)
  }
  return payload
}

const request = (path, options) => requestUrl(`${API_BASE}${path}`, options)

export const api = {
  root: () => requestUrl(`${API_ORIGIN}/`),
  health: () => request('/health'),
  dataset: () => request('/dataset'),
  forecast: (items) => request('/forecast', { method: 'POST', body: JSON.stringify({ items }) }),
  optimize: (items) => request('/optimize', { method: 'POST', body: JSON.stringify({ items }) }),
  compare: (items) => request('/compare', { method: 'POST', body: JSON.stringify({ items }) }),
  simulate: (items, disruptions) => request('/simulate', { method: 'POST', body: JSON.stringify({ items, disruptions }) }),
}

export const makeScenario = (records, forecasts) => records.map((row, index) => ({
  route_id: row.route_id,
  stop_id: row.stop_id,
  time_period: row.time_period,
  predicted_demand: forecasts[index].predicted_demand,
  available_buses: row.available_buses,
  bus_capacity: row.bus_capacity,
  travel_time_minutes: row.travel_time_minutes,
}))
