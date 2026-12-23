# TestKalkan frontend imajı — H8-02 / Issue #59.
#
# Derleme (bağlam: frontend/):  docker build -t testkalkan-frontend:h8-02 frontend
#
# Aşamalar:
#   build    Node 22 ile bağımlılıklar package-lock.json'dan (npm ci) kurulur, `tsc --noEmit && vite build` çalışır.
#   runtime  Yalnızca derlenmiş statik dosyalar + nginx yapılandırması; Node, kaynak kod ve node_modules imaja girmez.
#
# API adresi: VITE_API_BASE_URL derleme zamanında pakete gömülür. Varsayılan "/" = aynı köken: tarayıcı istekleri
# göreli /api/... yoluna gider, nginx bunları Compose ağındaki backend:8000'e iletir (CORS gerekmez, konteyner içi
# servis adı tarayıcıya sızmaz). VITE_ değişkenleri tarayıcıda görünür; buraya gizli değer verilmez.
#
# Güvenlik: nginx ayrıcalıksız kullanıcıyla (uid 101) 8080'de çalışır; yapılandırma ve dosyalar root'a ait, salt
# okunur. Compose'da kök dosya sistemi salt okunur, yazma yalnızca /tmp tmpfs'inde.

ARG NODE_IMAGE=node:22.24.0-alpine
ARG NGINX_IMAGE=nginxinc/nginx-unprivileged:1.30.6-alpine

# ---------------------------------------------------------------- derleme
FROM ${NODE_IMAGE} AS build
WORKDIR /src
ENV CI=true \
    npm_config_fund=false \
    npm_config_audit=false \
    npm_config_update_notifier=false
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
ARG VITE_API_BASE_URL=/
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
RUN npm run build

# ---------------------------------------------------------------- çalışma zamanı
FROM ${NGINX_IMAGE} AS runtime
USER 0
# H8-05 / #62: taban imaj etiketi yayımlanmadan önce çıkan güvenlik düzeltmeleri (ör. nginx 1.30.7, brotli) alınır.
# Paket depolarındaki yalnızca güncellemeler uygulanır; yeni paket eklenmez (Trivy taraması: docs/deployment/h8-05).
RUN apk upgrade --no-cache
# Varsayılan site ve imajın giriş betikleri (yapılandırmayı çalışma anında değiştirir) kullanılmaz.
RUN rm -f /etc/nginx/conf.d/default.conf \
    && rm -rf /usr/share/nginx/html/* /docker-entrypoint.d/* \
    && install -d -o root -g root -m 0755 /etc/nginx/testkalkan.d
COPY nginx/testkalkan.conf /etc/nginx/conf.d/testkalkan.conf
COPY nginx/security-headers.conf /etc/nginx/snippets/security-headers.conf
COPY --from=build /src/dist/ /usr/share/nginx/html/
RUN chown -R root:root /etc/nginx/conf.d /etc/nginx/snippets /usr/share/nginx/html \
    && chmod -R a+rX,go-w /etc/nginx/conf.d /etc/nginx/snippets /usr/share/nginx/html \
    && nginx -t
USER 101:101
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1:8080/healthz || exit 1
ENTRYPOINT []
CMD ["nginx", "-g", "daemon off;"]
