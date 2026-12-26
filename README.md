<p align="center">
  <img src="media/AudioBookRequestIcon.png" width="120" alt="AudioBookRequest" />
</p>

<h1 align="center">AudioBookRequest — Fork mit Apple-inspirierter Oberfläche</h1>

<p align="center">
  Hörbuch-Wünsche für Plex, Audiobookshelf &amp; Co. — aufgeräumt, schnell, mobiltauglich und komplett auf Deutsch.
</p>

<p align="center">
  <a href="https://github.com/Silverchairmfcu/AudioBookRequest/actions/workflows/build.yaml"><img src="https://github.com/Silverchairmfcu/AudioBookRequest/actions/workflows/build.yaml/badge.svg" alt="Build" /></a>
  <a href="https://github.com/Silverchairmfcu/AudioBookRequest/pkgs/container/audiobookrequest"><img src="https://img.shields.io/badge/ghcr.io-silverchairmfcu%2Faudiobookrequest-2496ED?logo=docker&amp;logoColor=white" alt="Container Image" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/Lizenz-GPL--3.0-blue" alt="GPL-3.0" /></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Python-3.14-3776AB?logo=python&amp;logoColor=white" alt="Python 3.14" /></a>
</p>

Dieser Fork baut auf [markbeep/AudioBookRequest](https://github.com/markbeep/AudioBookRequest) auf und bringt eine neue Oberfläche, vollständige deutsche Übersetzungen, ein echtes Buch-Detail-Sheet und neu strukturierte Admin-Einstellungen mit. Die App bleibt eine Single-Container-Anwendung mit SQLite/Postgres, Prowlarr-/Chaptarr-Anbindung und Audiobookshelf-Integration.

![Startseite im hellen Design](docs/assets/home-desktop.jpg)

## Was dieser Fork anders macht

| Bereich | Änderung |
| --- | --- |
| **Oberfläche** | Apple-inspiriertes Design: transluzenter Header, mobile Bottom-Tabbar mit Safe-Area, Hero-Panel, horizontale Rails, Hell/Dunkel/System-Umschalter (Standard: System, Safari-Leisten folgen mit), ruhige Typografie und reduzierte Bewegung respektiert `prefers-reduced-motion`. |
| **Buch-Sheet** | Klick auf ein Cover öffnet ein Detail-Sheet (mobil Bottom-Sheet, Desktop Dialog) mit Cover, Metadaten, Request-Button, Audible-Link, Suchchips, Klappentext, Reihe/Band, Kategorien und ähnlichen Hörbüchern. |
| **Übersetzung** | Vollständige deutsche UI über `user.language` oder `Accept-Language`; englische Quellstrings als Schlüssel, JSON-Katalog `app/util/locales/de.json`, JinjaX-Global `t()`, übersetzte Toasts, Fehler und HTMX-Fragmente. |
| **Admin-Einstellungen** | Klare Gruppen (Konto & Zugänge, Bibliothek, System), Seitenköpfe mit Beschreibung, Backend-Auswahl als Auswahlkarten, getrennte Karten für Verbindung/Kategorien/Indexer, Security-Karten, komprimierte Benutzerverwaltung. |
| **Wishlist** | Filter nach anfragendem Nutzer (Admin), Sortierung nach Titel, Autor, Sprecher, Erscheinungsdatum, Länge, Anfragedatum und Anzahl, sowie Spalte mit dem frühesten Anfragedatum. |
| **Startseite** | Mehr Kategorien (u. a. Sci-Fi/Fantasy, Krimi/Thriller, Romance, Kinder) sowie echte Bestseller- und Release-Sortierung für Trending und Neuerscheinungen; Auswahl und eigene Kategorien per Env. |
| **Downloads** | Erlaubte Sprachen für automatische Downloads und Auswahl eines Prowlarr-Download-Clients pro Grab (für eigene Kategorien/Ordner in Prowlarr). |
| **Audiobookshelf** | Mehrere Bibliotheken gleichzeitig auswählen; Abgleich, Suche, Import und Scan laufen über alle ausgewählten Bibliotheken. |
| **Jellyfin** | Alternative Bibliotheksquelle: Jellyfin-URL, API-Schlüssel und eine oder mehrere Bibliotheken auswählen; vorhandene Hörbücher werden über ASIN/Provider-IDs oder Titel/Autor erkannt und als geladen markiert, Scans werden nach Downloads ausgelöst. |
| **Benachrichtigungen** | Neuer Event-Trigger `onBookReleased` („Buch erschienen“): periodischer Check der angefragten Hörbücher gegen das Erscheinungsdatum, Benachrichtigung genau einmal pro Buch. Intervall über `ABR_APP__RELEASE_CHECK_INTERVAL_MINUTES`. |
| **Sessions** | `SameSite=Lax` für Session-Cookies, damit Links von Dashboards oder anderen Apps nicht mehr auf dem Login-Formular landen, obwohl die Session gültig ist. |
| **Caching** | Stylesheet-URL hängt am Inhalts-Hash (`asset_version`); offene Tabs laden nach einem Deploy automatisch neu, statt neues HTML mit altem CSS zu mischen. |
| **Docker** | GitHub-Actions-Pipeline baut Multi-Arch-Images (`linux/amd64`, `linux/arm64`) und schiebt sie nach GHCR. |

Alle Upstream-Funktionen bleiben erhalten: Audible-Suche, manuelle Wünsche, Wishlist, Prowlarr/Chaptarr als Download-Backend, Audiobookshelf-Abgleich, Benachrichtigungen, OIDC, Logs und REST-API.

## Screenshots

| Startseite | Suche |
| --- | --- |
| ![Startseite hell](docs/assets/home-desktop.jpg) | ![Suche](docs/assets/search.jpg) |
| **Buch-Sheet (Desktop)** | **Startseite dunkel** |
| ![Buch-Sheet](docs/assets/book-sheet-desktop.jpg) | ![Dunkles Design](docs/assets/home-dark.jpg) |
| **Mobil** | **Buch-Sheet mobil** |
| <img src="docs/assets/home-mobile.jpg" width="300" alt="Startseite mobil" /> | <img src="docs/assets/book-sheet-mobile.jpg" width="300" alt="Buch-Sheet mobil" /> |
| **Admin: Download-Backend** | **Admin: Download-Regeln** |
| ![Download-Backend](docs/assets/settings-download-backend.jpg) | ![Download-Regeln](docs/assets/settings-download-rules.jpg) |
| **Admin: Sicherheit** | **Admin mobil** |
| ![Sicherheit](docs/assets/settings-security.jpg) | <img src="docs/assets/settings-mobile.jpg" width="300" alt="Admin mobil" /> |

## Schnellstart

Fertiges Multi-Arch-Image von GitHub Container Registry (funktioniert auf amd64-Servern und arm64-Hardware wie Raspberry Pi 4/5 mit 64-Bit-OS):

```bash
docker run -d \
  --name audiobookrequest \
  --restart unless-stopped \
  -p 8000:8000 \
  -v "$(pwd)/config:/config" \
  -e TZ=Europe/Berlin \
  -e ABR_APP__DEFAULT_REGION=de \
  ghcr.io/silverchairmfcu/audiobookrequest:nightly
```

Danach `http://localhost:8000` öffnen und beim ersten Start den Root-Admin anlegen (oder über `ABR_APP__INIT_ROOT_USERNAME`/`ABR_APP__INIT_ROOT_PASSWORD` vorbelegen).

Oder mit Compose:

```yaml
services:
  audiobookrequest:
    image: ghcr.io/silverchairmfcu/audiobookrequest:nightly
    container_name: audiobookrequest
    restart: unless-stopped
    environment:
      - TZ=Europe/Berlin
      - ABR_APP__DEFAULT_REGION=de
      # - ABR_APP__INIT_ROOT_USERNAME=admin
      # - ABR_APP__INIT_ROOT_PASSWORD=secret
    ports:
      - "8000:8000"
    volumes:
      - ./config:/config
```

Das Verzeichnis `/config` enthält `db.sqlite` und muss persistent gemountet werden. Eine vollständige Compose-Datei samt Reverse-Proxy-Hinweisen steht in [docs/deployment.md](docs/deployment.md).

### Images und Tags

| Tag | Herkunft | Bedeutung |
| --- | --- | --- |
| `nightly` | `main` | Aktueller Stand des Fork-Hauptzweigs, Multi-Arch. |
| `edge` | `apple-ui-refresh` | Feature-Zweig mit UI-/Doku-Änderungen, Multi-Arch. |
| `sha-<7 Zeichen>` | jeder Push | Unveränderlicher Tag für exakte Deployments. |
| `v1.2.3`, `1.2`, `1` | Git-Tag `v1.2.3` | Release-Tags, `latest` zeigt auf das jüngste Release. |

Für produktive Deployments einen unveränderlichen Tag (`sha-...` oder `vX.Y.Z`) pinnen. Die Pipeline läuft auf `main`, `apple-ui-refresh`, `v*`-Tags und manuell per `workflow_dispatch`.

## Bedienung

- **Entdecken:** Hero mit Suche, persönliche Empfehlungen, beliebte Titel und Kategorien.
- **Suche:** Audible-Suche mit Sprach-/Regionsfilter und manuellen Wünschen.
- **Buch-Sheet:** Cover antippen öffnet Details, Klappentext, Reihe/Band, Kategorien und ähnliche Hörbücher; „Hörbuch wünschen“ funktioniert direkt im Sheet, Suchchips springen mit vorbefüllter Suche zu Autor oder Sprecher.
- **Wunschliste:** offene und erfüllte Wünsche, Quellen aus Prowlarr, Admin-Notizen.
- **Einstellungen:** Konto (Sprache, Passwort, API-Schlüssel), Benutzer, Download-Backend, Audiobookshelf, Download-Regeln, Indexer-Metadaten, Benachrichtigungen, Sicherheit, Protokolle.

Die UI-Sprache folgt der Sprache am Benutzerkonto (`Deutsch` oder `Englisch`), bei leerer Einstellung der Browser-Sprache (`Accept-Language`), sonst Englisch. Die gewählte Sprache filtert zusätzlich Suchergebnisse, Kategorien und Empfehlungen.

## Dokumentation

| Dokument | Inhalt |
| --- | --- |
| [docs/deployment.md](docs/deployment.md) | Docker, Compose, Reverse Proxy, ARM64, Updates, Backup, Postgres |
| [docs/configuration.md](docs/configuration.md) | Alle Umgebungsvariablen und Einstellungsseiten im Detail |
| [docs/architecture.md](docs/architecture.md) | Aufbau, Datenfluss, HTMX/JinjaX, i18n, Buch-Sheet, Datenmodell |
| [docs/development.md](docs/development.md) | Lokale Entwicklung, Tests, Migrationen, Übersetzungen ergänzen |
| [docs/build-and-release.md](docs/build-and-release.md) | GitHub-Actions-Pipeline, Multi-Arch-Builds, Tags und Releases |
| [docs/changes-from-upstream.md](docs/changes-from-upstream.md) | Alle Änderungen gegenüber dem Upstream-Fork im Überblick |

## Konfiguration (Auswahl)

Die wichtigsten Umgebungsvariablen (vollständige Liste in [docs/configuration.md](docs/configuration.md)):

| Variable | Standard | Beschreibung |
| --- | --- | --- |
| `ABR_APP__CONFIG_DIR` | `/config` | Verzeichnis für Datenbank und Konfiguration. |
| `ABR_APP__PORT` | `8000` | HTTP-Port im Container. |
| `ABR_APP__DEFAULT_REGION` | `us` | Audible-Region (`de`, `us`, `uk`, …). |
| `ABR_APP__BASE_URL` | leer | Basis-Pfad, wenn ABR unter einer Unter-URL läuft. |
| `ABR_APP__FORWARDED_ALLOW_IPS` | `127.0.0.1` | Vertrauenswürdige Reverse-Proxy-IPs für Forwarded-Header. |
| `ABR_APP__INIT_ROOT_USERNAME` / `ABR_APP__INIT_ROOT_PASSWORD` | leer | Legt beim ersten Start den Root-Admin an. |
| `ABR_APP__FORCE_LOGIN_TYPE` | leer | Erzwingt `forms`, `basic`, `oidc` oder `none`. |
| `ABR_APP__HOME_CATEGORIES` | Standardliste | Kommagetrennte Kategorien-Keys der Startseite (z. B. `trending,scifi_fantasy,kids`). |
| `ABR_APP__HOME_CUSTOM_CATEGORIES` | leer | JSON-Liste eigener Startseiten-Kategorien mit `key`, `title`, `terms`, `query`, optional `sort_by` (`Relevance`, `BestSellers`, `ReleaseDate`). |
| `ABR_APP__RELEASE_CHECK_INTERVAL_MINUTES` | `60` | Intervall für den Check auf erschienene Wunschbücher; `0` deaktiviert ihn. |
| `ABR_DB__USE_POSTGRES` | `false` | Postgres statt SQLite verwenden. |
| `ABR_DB__SQLITE_PATH` | `db.sqlite` | SQLite-Datei relativ zu `CONFIG_DIR` oder absolut. |
| `ABR_DB__POSTGRES_HOST` / `PORT` / `DB` / `USER` / `PASSWORD` | siehe Doku | Postgres-Verbindung. |

## Entwicklung

Voraussetzungen: Python 3.14, [uv](https://docs.astral.sh/uv/), Tailwind CSS CLI 4.1.18 (oder `mise install`), optional Docker für den Test-Stack.

```bash
uv sync --all-extras
curl -sLo static/daisyui.mjs https://github.com/saadeghi/daisyui/releases/latest/download/daisyui.mjs
curl -sLo static/daisyui-theme.mjs https://github.com/saadeghi/daisyui/releases/latest/download/daisyui-theme.mjs
curl -sLo /tmp/tailwindcss https://github.com/tailwindlabs/tailwindcss/releases/download/v4.1.18/tailwindcss-linux-x64
chmod +x /tmp/tailwindcss
/tmp/tailwindcss -i static/tw.css -o static/globals.css -m
uv run app/util/fetch_js.py
uv run alembic upgrade heads
uv run fastapi dev
```

Prüfungen:

```bash
uv run basedpyright
uv run djlint templates --extension=jinja --check
uv run ruff format --check app && uv run ruff check app
uv run app/util/test_jinjax.py templates/ -g content base_url json_regexp audible_regions version changelog getattr t get_locale asset_version -f toJSstring
uv run pytest tests
```

Mehr dazu in [docs/development.md](docs/development.md).

## Build und Release

Jeder Push auf `main` oder `apple-ui-refresh` sowie jeder `v*`-Tag startet die Pipeline `.github/workflows/build.yaml`:

1. **Test:** Abhängigkeiten installieren, CSS bauen, Typprüfung (`basedpyright`), Lint (`ruff`), Templates (`djlint`, JinjaX) und `pytest`.
2. **Build:** Multi-Arch-Image mit Buildx/QEMU für `linux/amd64` und `linux/arm64`, Cache über GitHub Actions, Push nach `ghcr.io/silverchairmfcu/audiobookrequest` mit passenden Tags.

Release erstellen:

```bash
git tag v2.1.0
git push fork v2.1.0
```

Die Pipeline veröffentlicht dann `2.1.0`, `2.1`, `2`, `latest` und `sha-<short>`. Details und lokale Buildx-Befehle: [docs/build-and-release.md](docs/build-and-release.md).

## Fork-Strategie und Upstream

- `main` ist der stabile Fork-Stand, `apple-ui-refresh` die Feature-Entwicklung.
- Fixes, die auch für Upstream interessant sind, können als Pull Request gegen [markbeep/AudioBookRequest](https://github.com/markbeep/AudioBookRequest) gestellt werden. Die Fork-Änderungen sind in [docs/changes-from-upstream.md](docs/changes-from-upstream.md) dokumentiert.
- Dieses Projekt steht unter **GPL-3.0** (siehe [LICENSE](LICENSE)). Ein Fork und Änderungen sind unter denselben Lizenzbedingungen erlaubt; der Fork bleibt GPL-3.0.

## Danksagung

Danke an [markbeep](https://github.com/markbeep) für AudioBookRequest und an die Projekte, auf denen ABR aufbaut:

- [Prowlarr](https://github.com/Prowlarr/Prowlarr) für Indexer und Download-Clients
- [Chaptarr](https://github.com/) für die Hörbuch-Backend-Übergabe
- [Audiobookshelf](https://www.audiobookshelf.org/) für Bibliothek und Abgleich
- [Audible API](https://audible.readthedocs.io/en/latest/misc/external_api.html) für Suche und Metadaten
- [FastAPI](https://fastapi.tiangolo.com/), [SQLModel](https://sqlmodel.tiangolo.com/), [HTMX](https://htmx.org/), [Alpine.js](https://alpinejs.dev/), [daisyUI](https://daisyui.com/) und [Tailwind CSS](https://tailwindcss.com/)
