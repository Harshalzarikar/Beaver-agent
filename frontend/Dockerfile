# Frontend Dockerfile — builds Vite app and serves via Nginx
FROM node:20-alpine AS builder

WORKDIR /app

# Install dependencies first (cached layer)
COPY package.json yarn.lock ./
RUN yarn install --frozen-lockfile

# Copy source and build. /api is the nginx proxy path in compose.
ARG VITE_API_URL=/api
ENV VITE_API_URL=$VITE_API_URL
COPY . .
RUN yarn build


# ---------- Runtime: Nginx ----------
FROM nginx:alpine AS runtime

# Copy Vite build output to nginx html dir
COPY --from=builder /app/dist /usr/share/nginx/html

# Copy nginx configuration
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
