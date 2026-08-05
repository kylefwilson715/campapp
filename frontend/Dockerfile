# Frontend container: React app built to static files, served by nginx
#
# This is a TWO-STAGE build. Stage 1 uses Node to compile the React app into
# plain HTML/CSS/JS. Stage 2 throws Node away and serves those static files
# with a tiny web server. The final image doesn't carry Node or node_modules
# (hundreds of MB) — just the built files and nginx. Smaller, faster, safer.

# ---- Stage 1: build ----
    FROM node:20-slim AS build

    WORKDIR /app
    
    # Same caching trick as the backend: copy package files first, install, then
    # copy source. Editing a component doesn't trigger a full reinstall.
    COPY package*.json ./
    RUN npm install
    
    COPY . .
    
    # Vite compiles everything in src/ into static files in dist/.
    RUN npm run build
    
    # ---- Stage 2: serve ----
    # Start fresh from a tiny nginx image. Only the built output comes across from
    # stage 1 — none of the build tooling.
    FROM nginx:alpine
    
    # Copy the compiled site from stage 1 into nginx's web root.
    COPY --from=build /app/dist /usr/share/nginx/html
    
    # Our own nginx config: serves the app and proxies /api to the backend
    # container so the frontend and backend look like one origin (no CORS headache
    # in the browser).
    COPY nginx.conf /etc/nginx/conf.d/default.conf
    
    EXPOSE 80
    
    CMD ["nginx", "-g", "daemon off;"]