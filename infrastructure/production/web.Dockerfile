FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY apps/web/package.json apps/web/package-lock.json ./apps/web/
WORKDIR /app/apps/web
RUN npm ci --no-audit --no-fund
COPY apps/web/ ./
COPY packages/ /app/packages/
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM node:22-bookworm-slim AS runtime
WORKDIR /app/apps/web
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1
COPY --from=build --chown=node:node /app/apps/web/ /app/apps/web/
COPY --from=build --chown=node:node /app/packages/ /app/packages/
USER node
EXPOSE 8731
CMD ["node","node_modules/next/dist/bin/next","start","--hostname","0.0.0.0","--port","8731"]
