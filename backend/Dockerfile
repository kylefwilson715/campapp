# Backend container: Flask API
#
# A Dockerfile is a recipe. Each line is a build step, run top to bottom, and
# the result is a sealed image containing Python + your code + its deps.

# Start from a slim official Python image. "slim" = Debian with Python and
# little else, so the image stays small. 3.11 is stable and has prebuilt
# wheels for psycopg2-binary (avoids the compile failure you hit on 3.13).
FROM python:3.11-slim

# Where our code lives inside the container.
WORKDIR /app

# Copy requirements FIRST, install, THEN copy the rest of the code. This
# ordering matters for build caching: as long as requirements.txt doesn't
# change, Docker reuses the cached install layer even when you edit app.py,
# so rebuilds are fast.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Now copy the application code.
COPY . .

# The Flask app listens on 5001 (from config.py's PORT default). EXPOSE is
# documentation — it signals which port the container serves on.
EXPOSE 5001

# How the container starts. Note host=0.0.0.0 is essential in a container:
# Flask's default (127.0.0.1) only accepts connections from inside the
# container itself, which would make it unreachable from other containers or
# the host. 0.0.0.0 means "listen on all interfaces."
#
# We run via flask directly so it binds the right host. FLASK_APP tells it
# where the app is; the compose file supplies the env vars (DB_HOST etc).
CMD ["python", "-c", "from app import app; app.run(host='0.0.0.0', port=5001)"]