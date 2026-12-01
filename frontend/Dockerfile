# Build context: repository root is not needed; build from ./frontend.
FROM node:24-alpine AS build
WORKDIR /app
ARG API_INTERNAL_URL=http://api:8000
ENV API_INTERNAL_URL=$API_INTERNAL_URL NEXT_TELEMETRY_DISABLED=1
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:24-alpine
WORKDIR /app
ARG API_INTERNAL_URL=http://api:8000
# Runtime value: the server-rendered briefing fetches the scenario from the API at request time (the rewrite is baked in at build).
ENV API_INTERNAL_URL=$API_INTERNAL_URL NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
USER node
EXPOSE 3000
CMD ["node", "server.js"]
