from flask import Flask, jsonify, request
from flask_cors import CORS
import psycopg2
from psycopg2.extras import RealDictCursor
from config import Config
import requests

from fire_rules import get_fire_rules
from active_fires import get_active_fires

app = Flask(__name__)
CORS(app)  # Enable CORS for React frontend

# weather.gov asks API users to identify themselves with a User-Agent.
# Sending one makes 403s far less likely.
NWS_HEADERS = {'User-Agent': '(Fieldnote camping app, fieldnote@example.com)'}

# Alert event names that signal fire danger or smoke. Matched case-insensitively
# as substrings against the NWS "event" field.
FIRE_SMOKE_KEYWORDS = ['red flag', 'fire weather', 'air quality', 'smoke']


# Database connection helper
def get_db_connection():
    conn = psycopg2.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        database=Config.DB_NAME,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        cursor_factory=RealDictCursor
    )
    return conn


# Fetch weather data for a given lat/long
def get_weather(lat, lon):
    """Fetch weather forecast from National Weather Service API"""
    try:
        # Get grid point data
        points_url = f"https://api.weather.gov/points/{lat},{lon}"
        points_response = requests.get(points_url, headers=NWS_HEADERS, timeout=15)
        points_data = points_response.json()

        # Get forecast URL
        forecast_url = points_data['properties']['forecast']

        # Fetch forecast
        forecast_response = requests.get(forecast_url, headers=NWS_HEADERS, timeout=15)
        forecast_data = forecast_response.json()

        # Extract relevant periods (next few days)
        periods = forecast_data['properties']['periods'][:14]

        return {
            'success': True,
            'periods': periods
        }
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


# Fetch active weather alerts for a given lat/long
def get_alerts(lat, lon):
    """Return a list of unique active alert event names for this point.

    Uses the NWS active-alerts endpoint, which is keyed by forecast zone, so
    it covers remote areas that have no nearby air-quality monitor. Returns an
    empty list on any error so a failed alert lookup never breaks a search.
    """
    try:
        url = f"https://api.weather.gov/alerts/active?point={lat},{lon}"
        resp = requests.get(url, headers=NWS_HEADERS, timeout=15)
        data = resp.json()

        events = []
        for feature in data.get('features', []):
            event = feature.get('properties', {}).get('event')
            if event and event not in events:
                events.append(event)
        return events
    except Exception:
        return []


def has_fire_smoke_alert(alerts):
    """True if any alert event looks fire- or smoke-related."""
    for event in alerts:
        lowered = event.lower()
        if any(keyword in lowered for keyword in FIRE_SMOKE_KEYWORDS):
            return True
    return False


# Routes

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({'status': 'ok'})


@app.route('/api/regions', methods=['GET'])
def get_regions():
    """Get all regions, optionally filtered by max drive time"""
    max_drive_time = request.args.get('max_drive_time', type=float)

    try:
        conn = get_db_connection()
        cur = conn.cursor()

        if max_drive_time:
            cur.execute(
                'SELECT * FROM regions WHERE drive_time_hours <= %s ORDER BY drive_time_hours',
                (max_drive_time,)
            )
        else:
            cur.execute('SELECT * FROM regions ORDER BY drive_time_hours')

        regions = cur.fetchall()
        cur.close()
        conn.close()

        return jsonify({
            'success': True,
            'count': len(regions),
            'regions': regions
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/regions/<int:region_id>/weather', methods=['GET'])
def get_region_weather(region_id):
    """Get weather forecast and active alerts for a specific region"""
    try:
        conn = get_db_connection()
        cur = conn.cursor()

        cur.execute('SELECT * FROM regions WHERE id = %s', (region_id,))
        region = cur.fetchone()

        cur.close()
        conn.close()

        if not region:
            return jsonify({
                'success': False,
                'error': 'Region not found'
            }), 404

        # Fetch weather and alerts
        weather = get_weather(region['latitude'], region['longitude'])
        alerts = get_alerts(region['latitude'], region['longitude'])

        return jsonify({
            'success': True,
            'region': region,
            'weather': weather,
            'alerts': alerts
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/regions/<int:region_id>/fire-rules', methods=['GET'])
def get_region_fire_rules(region_id):
    """Fire restriction status for one region.

    Deliberately separate from /api/search. Scraping a forest's alerts takes
    a few seconds, so folding this into search would make every search crawl.
    Instead each card fetches its own rules after rendering, and results are
    cached server-side for hours (burn bans change ~twice a season).
    """
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute('SELECT * FROM regions WHERE id = %s', (region_id,))
        region = cur.fetchone()
        cur.close()
        conn.close()

        if not region:
            return jsonify({'success': False, 'error': 'Region not found'}), 404

        return jsonify({
            'success': True,
            'region_name': region['name'],
            'fire_rules': get_fire_rules(region['name'], region.get('slug')),
            'active_fires': get_active_fires(
                float(region['latitude']), float(region['longitude'])
            ),
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/search', methods=['GET'])
def search_regions():
    """
    Search regions with weather conditions and alerts.
    Query params:
    - max_drive_time: float (hours)
    - min_temp: int (fahrenheit)
    - max_temp: int (fahrenheit)
    - no_rain: boolean
    - no_fire_smoke: boolean (exclude regions with a fire/smoke alert)
    - start_date: 'YYYY-MM-DD' (optional; start of trip window)
    - end_date: 'YYYY-MM-DD' (optional; end of trip window)
    """
    max_drive_time = request.args.get('max_drive_time', type=float)
    min_temp = request.args.get('min_temp', type=int)
    max_temp = request.args.get('max_temp', type=int)
    no_rain = request.args.get('no_rain', 'false').lower() == 'true'
    no_fire_smoke = request.args.get('no_fire_smoke', 'false').lower() == 'true'
    start_date = request.args.get('start_date')  # 'YYYY-MM-DD' or None
    end_date = request.args.get('end_date')      # 'YYYY-MM-DD' or None

    try:
        conn = get_db_connection()
        cur = conn.cursor()

        # Get regions within drive time
        if max_drive_time:
            cur.execute(
                'SELECT * FROM regions WHERE drive_time_hours <= %s ORDER BY drive_time_hours',
                (max_drive_time,)
            )
        else:
            cur.execute('SELECT * FROM regions ORDER BY drive_time_hours')

        regions = cur.fetchall()
        cur.close()
        conn.close()

        # Fetch weather + alerts for each region and filter
        matching_regions = []

        for region in regions:
            weather = get_weather(region['latitude'], region['longitude'])

            if not weather['success']:
                continue

            periods = weather['periods']

            # Decide which forecast periods to judge. If the user gave a date
            # window, use the periods whose date falls inside it; otherwise
            # default to the next 3 periods (~ the next couple of days). ISO
            # date strings compare correctly with plain <= so no date math.
            if start_date or end_date:
                lo = start_date or '0000-00-00'
                hi = end_date or '9999-99-99'
                eval_periods = [
                    p for p in periods if lo <= p['startTime'][:10] <= hi
                ]
            else:
                eval_periods = periods[:3]

            # No periods cover those dates (e.g. beyond the ~7-day forecast) —
            # we can't confirm conditions, so leave this region out.
            if not eval_periods:
                continue

            matches = True

            for period in eval_periods:
                temp = period['temperature']
                forecast = period['shortForecast'].lower()

                if min_temp and temp < min_temp:
                    matches = False
                    break
                if max_temp and temp > max_temp:
                    matches = False
                    break
                if no_rain and ('rain' in forecast or 'shower' in forecast):
                    matches = False
                    break

            if not matches:
                continue

            # Weather passed — now check alerts
            alerts = get_alerts(region['latitude'], region['longitude'])

            if no_fire_smoke and has_fire_smoke_alert(alerts):
                continue

            matching_regions.append({
                'region': region,
                'weather': weather['periods'][:14],
                'alerts': alerts
            })

        return jsonify({
            'success': True,
            'count': len(matching_regions),
            'results': matching_regions
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


if __name__ == '__main__':
    app.run(debug=Config.DEBUG, port=Config.PORT)