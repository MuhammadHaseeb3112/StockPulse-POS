# ---- build ----
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ARG VITE_API_URL=/api/v1
ENV VITE_API_URL=$VITE_API_URL
# "true" only for the public demo server (one-tap demo logins on the login page).
ARG VITE_DEMO_MODE=false
ENV VITE_DEMO_MODE=$VITE_DEMO_MODE
# Optional error tracking (empty = Sentry code is not even built in).
ARG VITE_SENTRY_DSN=
ENV VITE_SENTRY_DSN=$VITE_SENTRY_DSN
RUN npm run build

# ---- serve ----
FROM nginx:1.27-alpine
# nginx.conf is a template: ${ADMIN_URL} is filled in when the container starts.
ENV ADMIN_URL=admin/
# Extra host allowed by the CSP for error reports (e.g. https://o123.ingest.sentry.io).
ENV CSP_CONNECT_EXTRA=""
RUN rm -f /etc/nginx/conf.d/default.conf
COPY nginx.conf /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
