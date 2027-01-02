FROM node:26.15.1-alpine AS build
WORKDIR /app
# 版は package.json の packageManager と揃える
RUN npm install -g pnpm@12.15.0
COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY . .
RUN pnpm build

# root ではない利用者で動く nginx
FROM nginx/nginx-unprivileged:1.30.9-alpine
# 起動時に ${PORT} などの環境変数が埋め込まれ、conf.d に置かれる
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
ENV PORT=8080 \
    BACKEND_ORIGIN=http://127.0.0.1:8081
