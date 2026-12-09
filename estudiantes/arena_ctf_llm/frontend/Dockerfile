FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# URL pública del panel, horneada en el build (vacía → http://localhost:8000). Nunca una llave.
ARG VITE_API_URL
# URL del lanzador. Normalmente vacía: /lanzador, el proxy del nginx de esta imagen. Nunca una llave.
ARG VITE_LANZADOR_URL
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
