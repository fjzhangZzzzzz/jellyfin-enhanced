ARG BASE
FROM ${BASE}
RUN set -eu; test -d /jellyfin/jellyfin-web; find /jellyfin -mindepth 1 -maxdepth 1 ! -name jellyfin-web -exec rm -rf -- {} +
COPY server/ /jellyfin/
RUN test -x /jellyfin/jellyfin && test -f /jellyfin/jellyfin-web/index.html && test "$(/jellyfin/jellyfin --version 2>&1 || true)" = "Jellyfin.Server 12.4.0.0"
ARG UPSTREAM
ARG REVISION
ARG RELEASE
ARG BASE
LABEL org.opencontainers.image.revision="$REVISION" \
      org.opencontainers.image.source="https://github.com/fjzhangZzzzzz/jellyfin-enhanced" \
      org.opencontainers.image.title="Jellyfin Enhanced" \
      org.opencontainers.image.version="$RELEASE" \
      org.opencontainers.image.base.name="ghcr.io/jellyfin/jellyfin:12.4" \
      org.opencontainers.image.base.digest="sha256:fea863d0cd9ec445985d9c75fc6ed64e38a1d2766cf0c250a33d553f4fc1b771" \
      org.opencontainers.image.licenses="GPL-2.0-only" \
      org.jellyfin.enhanced.upstream="$UPSTREAM"
