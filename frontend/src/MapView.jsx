import { MapContainer, TileLayer, Marker, Popup } from 'react-leaflet'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'

// --- tiny helpers (kept local so this file stands on its own) ------------

function tempRange(weather) {
  const temps = weather.map((p) => p.temperature)
  return { low: Math.min(...temps), high: Math.max(...temps) }
}

function summaryPeriod(weather) {
  return weather.find((p) => p.isDaytime) || weather[0]
}

// Build a small colored circle marker. Using a divIcon (an HTML element)
// instead of Leaflet's default image marker avoids the broken-icon issue
// that bundlers like Vite otherwise hit, and lets us color by match status.
function dotIcon(color) {
  return L.divIcon({
    className: 'pin',
    html: `<span class="pin-dot" style="background:${color}"></span>`,
    iconSize: [18, 18],
    iconAnchor: [9, 9],
    popupAnchor: [0, -9],
  })
}

const MATCH_COLOR = '#6e7b4b' // moss — conditions match
const MISS_COLOR = '#b0ab9c' // muted grey — not in current results

export default function MapView({ regions, matchedById }) {
  return (
    <div className="map-wrap">
      <MapContainer center={[45.4, -121.6]} zoom={6} className="map" scrollWheelZoom={false}>
        <TileLayer
          attribution='&copy; OpenStreetMap contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        {regions.map((region) => {
          const match = matchedById[region.id] // the matched result, or undefined
          const color = match ? MATCH_COLOR : MISS_COLOR
          return (
            <Marker
              key={region.id}
              position={[Number(region.latitude), Number(region.longitude)]}
              icon={dotIcon(color)}
            >
              <Popup>
                <strong>{region.name}</strong>
                <br />
                {region.drive_time_hours} hrs from PDX
                {match && (
                  <>
                    <br />
                    {summaryPeriod(match.weather).shortForecast}
                    {' · '}
                    {tempRange(match.weather).low}°–
                    {tempRange(match.weather).high}°F
                    {match.alerts && match.alerts.length > 0 && (
                      <>
                        <br />
                        <span className="popup-alert">
                          ⚠ {match.alerts.join(', ')}
                        </span>
                      </>
                    )}
                  </>
                )}
              </Popup>
            </Marker>
          )
        })}
      </MapContainer>
    </div>
  )
}
