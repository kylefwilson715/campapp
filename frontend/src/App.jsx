import { useState, useEffect } from 'react'
import './App.css'
import MapView from './MapView'

// --- small helpers -------------------------------------------------------

function tempRange(weather) {
  const temps = weather.map((p) => p.temperature)
  return { low: Math.min(...temps), high: Math.max(...temps) }
}

function summaryPeriod(weather) {
  return weather.find((p) => p.isDaytime) || weather[0]
}

function campsitesLink(region) {
  const stateName = region.state === 'WA' ? 'Washington' : 'Oregon'
  const query = `${region.name}, ${stateName}, United States`.replace(/\s+/g, '+')
  return `https://freecampsites.net/#!${query}`
}

// Local YYYY-MM-DD (built from local date parts, not UTC, so it doesn't
// slip a day near midnight the way toISOString() would).
function localISO(date) {
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

// --- active fire line ----------------------------------------------------

// The highest-stakes signal in the app. Graded, not binary: a 0.01-acre spot
// and a 29,000-acre incident both sit "within 40 km" but mean opposite things.
function ActiveFire({ fires }) {
  if (!fires) return null
  if (fires.status === 'none') return null // no line when nothing's burning nearby
  if (fires.status === 'unknown') {
    return <div className="active-fire unsure">Active fires: couldn't check</div>
  }

  const tone =
    fires.status === 'major' ? 'major'
    : fires.status === 'notable' ? 'notable'
    : 'minor'

  const mark = fires.status === 'minor' ? '△' : '▲'

  return (
    <div className={`active-fire ${tone}`}>
      <span className="af-mark">{mark}</span>
      <span className="af-head">{fires.headline}</span>
      <a
        className="af-src"
        href="https://inciweb.wildfire.gov/"
        target="_blank"
        rel="noreferrer"
      >
        details ↗
      </a>
    </div>
  )
}

// --- fire rules line -----------------------------------------------------

// Presentational — the fetch happens once in RegionCard and both this and
// ActiveFire read from it. Fire data isn't part of /api/search because
// scraping a forest's alerts takes a few seconds; folding it in would make
// every search crawl. The card renders immediately, then fills these in.
function FireRules({ state }) {
  if (state.status === 'loading') {
    return <div className="fire-rules loading">Checking fire restrictions…</div>
  }
  if (state.status === 'error') {
    return <div className="fire-rules">Fire restrictions unavailable</div>
  }

  const r = state.rules

  // State forests: honest handoff. We don't claim to know.
  if (r.source === 'link') {
    return (
      <div className="fire-rules link-out">
        <span className="fr-mark">⚑</span>
        <a href={r.url} target="_blank" rel="noreferrer" className="fr-head">
          {r.headline} ↗
        </a>
        <span className="fr-note">{r.detail}</span>
      </div>
    )
  }

  if (r.source === 'none') return null

  const tone =
    r.status === 'restricted' ? 'ban'
    : r.status === 'upcoming' ? 'upcoming'
    : r.status === 'unknown' ? 'unsure'
    : 'clear'

  const mark =
    r.status === 'restricted' ? '🔥'
    : r.status === 'upcoming' ? '🔶'
    : r.status === 'unknown' ? '⚠'
    : '○'

  return (
    <div className={`fire-rules ${tone}`}>
      <span className="fr-mark">{mark}</span>
      <span className="fr-head">{r.headline}</span>
      {r.window && <span className="fr-window data">{r.window}</span>}
      {r.url && (
        <a href={r.url} target="_blank" rel="noreferrer" className="fr-src">
          source ↗
        </a>
      )}
    </div>
  )
}

// --- one result card -----------------------------------------------------

function RegionCard({ result }) {
  const [open, setOpen] = useState(false)
  const [fireState, setFireState] = useState({ status: 'loading' })
  const { region, weather, alerts } = result

  // One request per card feeds both the active-fire line and the fire-rules
  // line. Runs after the card renders so weather shows instantly.
  useEffect(() => {
    let cancelled = false
    fetch(`/api/regions/${region.id}/fire-rules`)
      .then((r) => r.json())
      .then((d) => {
        if (cancelled) return
        if (d.success) {
          setFireState({ status: 'done', rules: d.fire_rules, fires: d.active_fires })
        } else {
          setFireState({ status: 'error' })
        }
      })
      .catch(() => !cancelled && setFireState({ status: 'error' }))
    return () => {
      cancelled = true
    }
  }, [region.id])

  const range = tempRange(weather)
  const summary = summaryPeriod(weather)
  const typeLabel =
    region.type === 'national_forest' ? 'National Forest' : 'State Forest'

  return (
    <article className="card">
      <div className="card-spine" aria-hidden="true" />

      <header className="card-head">
        <div>
          <div className="card-eyebrow">
            <span>{typeLabel}</span>
            <span className="dot">·</span>
            <span>{region.state}</span>
          </div>
          <h2 className="card-title">{region.name}</h2>
        </div>
        <div className="card-drive">
          <span className="data">{region.drive_time_hours}</span>
          <span className="unit">hrs from PDX</span>
        </div>
      </header>

      <div className="card-readout">
        <div className="readout-item">
          <span className="readout-label">Now</span>
          <span className="readout-value">{summary.shortForecast}</span>
        </div>
        <div className="readout-item">
          <span className="readout-label">Range</span>
          <span className="readout-value data">
            {range.low}°–{range.high}°F
          </span>
        </div>
        <div className="readout-item">
          <span className="readout-label">Coords</span>
          <span className="readout-value data">
            {Number(region.latitude).toFixed(3)},{' '}
            {Number(region.longitude).toFixed(3)}
          </span>
        </div>
      </div>

      <ActiveFire fires={fireState.status === 'done' ? fireState.fires : null} />
      <FireRules state={fireState} />

      {alerts && alerts.length > 0 && (
        <div className="alert-strip">
          {alerts.map((a) => (
            <span className="alert-chip" key={a}>
              {a}
            </span>
          ))}
        </div>
      )}

      {open && (
        <div className="forecast">
          {weather.map((p) => (
            <div className="forecast-row" key={p.number}>
              <span className="forecast-when">{p.name}</span>
              <span className="forecast-temp data">
                {p.temperature}°{p.temperatureUnit}
              </span>
              <span className="forecast-desc">{p.shortForecast}</span>
            </div>
          ))}
        </div>
      )}

      <footer className="card-foot">
        <button className="link-btn" onClick={() => setOpen((v) => !v)}>
          {open ? 'Hide forecast' : 'Full 7-day forecast'}
        </button>
        <a
          className="link-btn blaze"
          href={campsitesLink(region)}
          target="_blank"
          rel="noreferrer"
        >
          Find spots ↗
        </a>
      </footer>
    </article>
  )
}

// --- main app ------------------------------------------------------------

export default function App() {
  const [driveTime, setDriveTime] = useState(3)
  const [minTemp, setMinTemp] = useState('')
  const [maxTemp, setMaxTemp] = useState('')
  const [noRain, setNoRain] = useState(false)
  const [noFireSmoke, setNoFireSmoke] = useState(false)
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')

  const [status, setStatus] = useState('idle') // idle | loading | done | error
  const [results, setResults] = useState([])
  const [errorMsg, setErrorMsg] = useState('')

  const [view, setView] = useState('list') // list | map
  const [allRegions, setAllRegions] = useState([])

  // Forecast only reaches ~7 days out, so cap the date pickers to that window.
  const today = new Date()
  const minDate = localISO(today)
  const maxDateObj = new Date(today)
  maxDateObj.setDate(today.getDate() + 6)
  const maxDate = localISO(maxDateObj)

  // Load every region once on mount so the map has a full set of pins to
  // show, even before the first search.
  useEffect(() => {
    fetch('/api/regions')
      .then((res) => res.json())
      .then((data) => {
        if (data.success) setAllRegions(data.regions)
      })
      .catch(() => {
        /* map just stays empty; the search flow surfaces backend errors */
      })
  }, [])

  async function runSearch() {
    setStatus('loading')
    setErrorMsg('')

    const params = new URLSearchParams()
    params.set('max_drive_time', driveTime)
    if (minTemp !== '') params.set('min_temp', minTemp)
    if (maxTemp !== '') params.set('max_temp', maxTemp)
    if (noRain) params.set('no_rain', 'true')
    if (noFireSmoke) params.set('no_fire_smoke', 'true')
    if (startDate !== '') params.set('start_date', startDate)
    if (endDate !== '') params.set('end_date', endDate)

    try {
      const res = await fetch(`/api/search?${params.toString()}`)
      const data = await res.json()
      if (!data.success) throw new Error(data.error || 'Search failed')
      setResults(data.results)
      setStatus('done')
    } catch (err) {
      setErrorMsg(err.message)
      setStatus('error')
    }
  }

  // Look up matched results by region id, for coloring map pins.
  const matchedById = {}
  results.forEach((r) => {
    matchedById[r.region.id] = r
  })

  return (
    <div className="page">
      <header className="masthead">
        <div className="masthead-mark">◭</div>
        <div>
          <h1 className="masthead-title">Fieldnote</h1>
          <p className="masthead-sub">
            Where are conditions good for camping right now — Oregon &amp;
            Washington forests within a day's drive of Portland.
          </p>
        </div>
      </header>

      <section className="controls">
        <div className="control control-wide">
          <label className="control-label" htmlFor="drive">
            Max drive time
          </label>
          <div className="slider-row">
            <input
              id="drive"
              type="range"
              min="1"
              max="7"
              step="0.5"
              value={driveTime}
              onChange={(e) => setDriveTime(Number(e.target.value))}
            />
            <span className="slider-value data">{driveTime} hrs</span>
          </div>
        </div>

        <div className="control">
          <label className="control-label" htmlFor="min">
            Min temp °F
          </label>
          <input
            id="min"
            type="number"
            className="num data"
            placeholder="—"
            value={minTemp}
            onChange={(e) => setMinTemp(e.target.value)}
          />
        </div>

        <div className="control">
          <label className="control-label" htmlFor="max">
            Max temp °F
          </label>
          <input
            id="max"
            type="number"
            className="num data"
            placeholder="—"
            value={maxTemp}
            onChange={(e) => setMaxTemp(e.target.value)}
          />
        </div>

        <div className="control control-dates">
          <label className="control-label">When (optional)</label>
          <div className="date-row">
            <input
              type="date"
              className="date data"
              min={minDate}
              max={maxDate}
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
            />
            <span className="date-sep">→</span>
            <input
              type="date"
              className="date data"
              min={minDate}
              max={maxDate}
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
            />
          </div>
          <span className="date-hint">
            Blank = next few days · forecast reaches ~7 days out
          </span>
        </div>

        <div className="control control-check">
          <label className="check">
            <input
              type="checkbox"
              checked={noRain}
              onChange={(e) => setNoRain(e.target.checked)}
            />
            <span>No rain in forecast</span>
          </label>
          <label className="check">
            <input
              type="checkbox"
              checked={noFireSmoke}
              onChange={(e) => setNoFireSmoke(e.target.checked)}
            />
            <span>No fire or smoke alerts</span>
          </label>
        </div>

        <button
          className="search-btn"
          onClick={runSearch}
          disabled={status === 'loading'}
        >
          {status === 'loading' ? 'Checking conditions…' : 'Search conditions'}
        </button>
      </section>

      <section className="results">
        <div className="results-bar">
          <p className="results-count data">
            {status === 'done'
              ? `${results.length} region${results.length === 1 ? '' : 's'} match`
              : `${allRegions.length} regions`}
          </p>
          <div className="view-toggle">
            <button
              className={view === 'list' ? 'toggle on' : 'toggle'}
              onClick={() => setView('list')}
            >
              List
            </button>
            <button
              className={view === 'map' ? 'toggle on' : 'toggle'}
              onClick={() => setView('map')}
            >
              Map
            </button>
          </div>
        </div>

        {view === 'map' ? (
          <MapView regions={allRegions} matchedById={matchedById} />
        ) : (
          <>
            {status === 'idle' && (
              <p className="note">
                Set your criteria and search. Each result pulls a live forecast
                from the National Weather Service, so give it a few seconds.
              </p>
            )}

            {status === 'loading' && (
              <p className="note">Reading forecasts for regions in range…</p>
            )}

            {status === 'error' && (
              <p className="note note-error">
                Couldn't reach the backend: {errorMsg}. Is the Flask server
                running on port 5001?
              </p>
            )}

            {status === 'done' && results.length === 0 && (
              <p className="note">
                Nothing matched. Widen the drive time, loosen the temperature
                range, or check different dates.
              </p>
            )}

            {status === 'done' && results.length > 0 && (
              <>
                <p className="coverage-note">
                  Fire restriction status is scraped live for national forests.
                  State forests link to their managing district — those agencies
                  publish by district, not per forest.
                </p>
                <div className="card-grid">
                  {results.map((r) => (
                    <RegionCard key={r.region.id} result={r} />
                  ))}
                </div>
              </>
            )}
          </>
        )}
      </section>
    </div>
  )
}