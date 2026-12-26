# Deployment

AudioBookRequest wird als einzelner Container ausgeliefert. Die SQLite-Datenbank (oder Postgres-Verbindung) und alle Einstellungen liegen außerhalb des Containers unter `/config` bzw. in der Datenbank.

## Image

- Registry: `ghcr.io/silverchairmfcu/audiobookrequest`
- Plattformen: `linux/amd64`, `linux/arm64` (Multi-Arch-Manifest, ein Tag für beide Architekturen)
- Tags: `nightly` (main), `edge` (apple-ui-refresh), `sha-<short>`, `vX.Y.Z`/`X.Y`/`X`/`latest` für Releases

```bash
docker pull ghcr.io/silverchairmfcu/audiobookrequest:nightly
```

`docker pull` wählt automatisch die passende Architektur. Für reproduzierbare Deployments `sha-...` oder einen Versions-Tag verwenden.

## Docker Run

```bash
mkdir -p ./config
docker run -d \
  --name audiobookrequest \
  --restart unless-stopped \
  -p 8000:8000 \
  -v "$(pwd)/config:/config" \
  -e TZ=Europe/Berlin \
  -e ABR_APP__DEFAULT_REGION=de \
  -e ABR_APP__FORWARDED_ALLOW_IPS=127.0.0.1 \
  ghcr.io/silverchairmfcu/audiobookrequest:nightly
```

Beim ersten Start wird der Root-Admin über die Weboberfläche angelegt, sofern nicht `ABR_APP__INIT_ROOT_USERNAME` und `ABR_APP__INIT_ROOT_PASSWORD` gesetzt sind. Das Container-Entrypoint führt vor dem Start `alembic upgrade heads` aus, Datenbankmigrationen laufen also automatisch.

Health-Check von außen:

```bash
curl -fsS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/auth/login
```

## Docker Compose (produktiv)

`docs/docker-compose.example.yml`:

```yaml
services:
  audiobookrequest:
    image: ghcr.io/silverchairmfcu/audiobookrequest:nightly
    container_name: audiobookrequest
    restart: unless-stopped
    environment:
      TZ: Europe/Berlin
      ABR_APP__DEFAULT_REGION: de
      ABR_APP__CONFIG_DIR: /config
      ABR_APP__PORT: "8000"
      ABR_APP__FORWARDED_ALLOW_IPS: "172.18.0.0/16"
      # Ersteinrichtung automatisieren:
      # ABR_APP__INIT_ROOT_USERNAME: admin
      # ABR_APP__INIT_ROOT_PASSWORD: "changeme"
    ports:
      - "8000:8000"
    volumes:
      - ./config:/config
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:8000/auth/login || exit 1"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 20s
```

Starten und aktualisieren:

```bash
docker compose up -d
# Update auf den aktuellen nightly-Stand
docker compose pull && docker compose up -d
```

## Reverse Proxy

ABR läuft standardmäßig auf Port 8000 und erwartet Forwarded-Header vom Proxy.

**Caddy**

```caddy
audiobooks.example.com {
    reverse_proxy 127.0.0.1:8000
}
```

**Traefik** (Labels am Service)

```yaml
labels:
  traefik.enable: "true"
  traefik.http.routers.abr.rule: Host(`audiobooks.example.com`)
  traefik.http.routers.abr.tls.certresolver: le
  traefik.http.services.abr.loadbalancer.server.port: "8000"
```

**nginx**

```nginx
server {
    listen 443 ssl http2;
    server_name audiobooks.example.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host $host;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

Wichtig:

- `ABR_APP__FORWARDED_ALLOW_IPS` muss die IP bzw. das Netz des Proxys enthalten (z. B. `127.0.0.1`, `172.18.0.0/16`), damit Uvicorn `X-Forwarded-*` vertraut. Die Dockerfile-Startzeile übergibt `--forwarded-allow-ips="$ABR_APP__FORWARDED_ALLOW_IPS"`.
- Läuft ABR unter einem Unterpfad (z. B. `https://example.com/abr`), `ABR_APP__BASE_URL=/abr` setzen. Die Startzeile nutzt `--root-path "${ABR_APP__BASE_URL%/}"`.
- Session-Cookies sind `HttpOnly`, `SameSite=Lax` und 14 Tage gültig. Links von anderen Dashboards (z. B. Homer) behalten die Anmeldung.

## ARM64 / Raspberry Pi

- Das Image ist für `linux/arm64` gebaut. Ein 64-Bit-Betriebssystem ist Pflicht (`aarch64`); 32-Bit-`armv7` wird nicht unterstützt.
- Auf einem Pi 4/5 reichen 1–2 GB RAM. SQLite ist der Standard und für kleine Instanzen ausreichend.
- Prüfen: `uname -m` muss `aarch64` liefern, danach `docker pull ghcr.io/silverchairmfcu/audiobookrequest:nightly` und im Log `Exec format error` ausschließen.
- Multi-Arch-Builds dauern wegen QEMU länger; Änderungen an `linux/arm64`-Layern werden über den GitHub-Actions-Cache beschleunigt.

## Postgres statt SQLite

```yaml
environment:
  ABR_DB__USE_POSTGRES: "true"
  ABR_DB__POSTGRES_HOST: postgres
  ABR_DB__POSTGRES_PORT: "5432"
  ABR_DB__POSTGRES_DB: audiobookrequest
  ABR_DB__POSTGRES_USER: abr
  ABR_DB__POSTGRES_PASSWORD: "secret"
  ABR_DB__POSTGRES_SSL_MODE: disable
```

Die Migrationen laufen unverändert über `alembic upgrade heads`. Für Postgres ein eigenes Volume nutzen und Backups über `pg_dump` fahren.

## Backup und Updates

SQLite-Backup (Container gestoppt oder im laufenden Betrieb mit SQLite-Backup-API):

```bash
docker stop audiobookrequest
tar czf "abr-backup-$(date +%Y%m%d-%H%M%S).tar.gz" ./config
docker start audiobookrequest
```

Update-Ablauf:

1. Backup von `/config` bzw. Postgres ziehen.
2. Neues Image pinnen und `docker compose up -d` (Container wird neu erstellt).
3. Logs prüfen (`docker logs -f audiobookrequest`): `alembic upgrade heads` und FastAPI-Start müssen ohne Fehler durchlaufen.
4. Oberfläche prüfen: Login, Suche, Buch-Sheet, Einstellungen.

Rollback: alten Image-Tag setzen und starten. Datenbankmigrationen sind rückwärts implementiert (`alembic downgrade`), bei stark abweichenden Ständen das Backup zurückspielen.

## Lokaler Multi-Arch-Build

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --build-arg VERSION=local \
  -t audiobookrequest:local .
```

Für einen Push nach GHCR siehe [build-and-release.md](build-and-release.md).
