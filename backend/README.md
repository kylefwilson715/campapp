# Backend API

Flask REST API for the Camping Trip Planner.

## Setup

1. **Create virtual environment:**
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

2. **Install dependencies:**
```bash
pip install -r requirements.txt
```

3. **Configure environment:**
```bash
cp .env.example .env
# Edit .env with your database credentials
```

4. **Set up database:**
```bash
# Create PostgreSQL database
createdb campapp

# Run schema
psql campapp < ../database/schema.sql

# Load seed data
psql campapp < ../database/seed_data.sql
```

5. **Run the app:**
```bash
python app.py
```

The API will be available at `http://localhost:5000`

## API Endpoints

### `GET /api/health`
Health check endpoint.

**Response:**
```json
{
  "status": "ok"
}
```

### `GET /api/regions`
Get all regions, optionally filtered by drive time.

**Query Parameters:**
- `max_drive_time` (optional): Maximum drive time in hours

**Response:**
```json
{
  "success": true,
  "count": 16,
  "regions": [...]
}
```

### `GET /api/regions/:id/weather`
Get weather forecast for a specific region.

**Response:**
```json
{
  "success": true,
  "region": {...},
  "weather": {
    "success": true,
    "periods": [...]
  }
}
```

### `GET /api/search`
Search regions with weather filtering.

**Query Parameters:**
- `max_drive_time` (optional): Maximum drive time in hours
- `min_temp` (optional): Minimum temperature in Fahrenheit
- `max_temp` (optional): Maximum temperature in Fahrenheit
- `no_rain` (optional): Set to "true" to exclude rainy forecasts

**Response:**
```json
{
  "success": true,
  "count": 5,
  "results": [
    {
      "region": {...},
      "weather": [...]
    }
  ]
}
```

## Testing

Test endpoints with curl:

```bash
# Get all regions
curl http://localhost:5000/api/regions

# Get regions within 3 hours
curl http://localhost:5000/api/regions?max_drive_time=3

# Get weather for region 1
curl http://localhost:5000/api/regions/1/weather

# Search with filters
curl "http://localhost:5000/api/search?max_drive_time=3&min_temp=50&no_rain=true"
```
