# Konfiguration

Alle Einstellungen werden über Umgebungsvariablen mit Präfix `ABR_` und doppeltem Unterstrich für verschachtelte Felder gesetzt (z. B. `ABR_APP__CONFIG_DIR`). Zusätzlich liest die App `.env.local` und `.env` aus dem Arbeitsverzeichnis.

## Umgebungsvariablen

### Anwendung (`ABR_APP__*`)

| Variable | Standard | Beschreibung |
| --- | --- | --- |
| `ABR_APP__DEBUG` | `false` | Debug-Modus (FastAPI, Entwicklungs-Hilfen). |
| `ABR_APP__OPENAPI_ENABLED` | `false` | `/openapi.json` und Dokumentation aktivieren. |
| `ABR_APP__CONFIG_DIR` | `/config` | Verzeichnis für SQLite-Datei und Konfiguration. |
| `ABR_APP__PORT` | `8000` | Port, auf dem FastAPI im Container lauscht. |
| `ABR_APP__VERSION` | `local` | Versionsanzeige (Image-Build-Argument, z. B. `nightly-abc1234`). |
| `ABR_APP__LOG_LEVEL` | `INFO` | Log-Level (`DEBUG`, `INFO`, `WARNING`, `ERROR`). |
| `ABR_APP__BASE_URL` | leer | Basis-Pfad bei Betrieb unter einer Unter-URL. |
| `ABR_APP__DISABLE_CENSOR` | `false` | Benutzernamen in Logs nicht maskieren. |
| `ABR_APP__FORWARDED_ALLOW_IPS` | `127.0.0.1` | Proxy-IPs für `X-Forwarded-*`-Header. |
| `ABR_APP__DEFAULT_REGION` | `us` | Audible-Region: `us`, `ca`, `uk`, `au`, `fr`, `de`, `jp`, `it`, `in`, `es`, `br`. |
| `ABR_APP__FORCE_LOGIN_TYPE` | leer | Erzwingt `basic`, `forms`, `oidc` oder `none`; Einstellung in der UI ist dann gesperrt. |
| `ABR_APP__INIT_ROOT_USERNAME` | leer | Benutzername des Root-Admins beim ersten Start. |
| `ABR_APP__INIT_ROOT_PASSWORD` | leer | Passwort des Root-Admins beim ersten Start. |
| `ABR_APP__HOME_CATEGORIES` | leer | Kommagetrennte Keys der Startseiten-Kategorien in Anzeigereihenfolge; leer nutzt die Standardliste. Verfügbar: `trending`, `fiction`, `scifi_fantasy`, `mystery_thriller`, `romance`, `biography`, `business`, `science`, `kids`, `recent_releases`. |
| `ABR_APP__HOME_CUSTOM_CATEGORIES` | leer | JSON-Liste eigener Kategorien: `[{"key":"horror","title":"Horror","terms":["horror"],"query":"horror","sort_by":"BestSellers"}]`. |
| `ABR_APP__RELEASE_CHECK_INTERVAL_MINUTES` | `60` | Intervall in Minuten für den Check auf erschienene Wunschbücher (`onBookReleased`-Benachrichtigung). `0` deaktiviert den Hintergrund-Check. |

### Datenbank (`ABR_DB__*`)

| Variable | Standard | Beschreibung |
| --- | --- | --- |
| `ABR_DB__USE_POSTGRES` | `false` | `true` aktiviert Postgres statt SQLite. |
| `ABR_DB__SQLITE_PATH` | `db.sqlite` | SQLite-Datei relativ zu `ABR_APP__CONFIG_DIR` oder absoluter Pfad. |
| `ABR_DB__POSTGRES_HOST` | `localhost` | Postgres-Host. |
| `ABR_DB__POSTGRES_PORT` | `5432` | Postgres-Port. |
| `ABR_DB__POSTGRES_DB` | `audiobookrequest` | Datenbankname. |
| `ABR_DB__POSTGRES_USER` | `abr` | Datenbankbenutzer. |
| `ABR_DB__POSTGRES_PASSWORD` | `password` | Passwort. |
| `ABR_DB__POSTGRES_SSL_MODE` | `prefer` | `disable`, `prefer`, `require`, `verify-ca`, `verify-full`. |

## Einstellungen in der Oberfläche

### Mein Konto

- **Sprache:** UI-Sprache (`Deutsch`/`Englisch`) und gleichzeitig Filter für Suchergebnisse, Kategorien und Empfehlungen. Ohne Auswahl gilt die Browsersprache (`Accept-Language`), sonst Englisch. Nicht unterstützte Sprachen fallen auf Englisch zurück.
- **Passwort ändern:** nur verfügbar, wenn der Login-Typ Formular- oder Basic-Login erlaubt.
- **API-Schlüssel:** benannte Schlüssel für die REST-API; werden nur einmal beim Anlegen angezeigt und können aktiviert/deaktiviert/gelöscht werden.

### Benutzer (Admin)

- Drei Gruppen:
  - **Unvertraut:** Suchen und Anfordern.
  - **Vertraut:** wie unvertraut, darf bei aktivem Auto-Download Downloads starten.
  - **Admin:** Benutzer und Einstellungen verwalten.
- Pro Benutzer lassen sich Gruppe, Sprache und Zusatzdaten pflegen; Änderungen werden beim Verlassen des Feldes automatisch gespeichert.
- Der Root-Admin kann nicht herabgestuft oder gelöscht werden; man kann sich nicht selbst löschen.

### Download-Backend

- **Prowlarr:** ABR sucht Downloads über die Indexer in Prowlarr und übergibt die Freigabe an den in Prowlarr konfigurierten Download-Client. Dateiversechieben übernimmt ABR nicht.
- **Chaptarr:** ABR übergibt die ASIN an Chaptarr; Chaptarr sucht, lädt herunter und verschiebt/benennt die Dateien. Der Request gilt als erfüllt, sobald Chaptarr das Buch annimmt.
- Karten für Verbindung (Basis-URL, API-Schlüssel, Status), Kategorien und Indexer-Auswahl sind getrennt. Ohne Kategorie-/Indexer-Auswahl werden alle verwendet.

### Audiobookshelf

- **Verbindung:** Basis-URL, API-Token, Bibliothek.
- **Bibliotheksabgleich:** „Vorhandene Bücher als heruntergeladen markieren“ prüft Treffer per ASIN oder Titel+Autor und markiert sie als erfüllt; Abschluss-Scans werden an ABS angestoßen.

### Download-Regeln

- **Automatischer Download:** gilt für vertrauenswürdige Benutzer und Admins.
- **Qualitätsgrenzen (kbit/s):** Bitratenbereich für `flac`, `m4b`, `mp3`, unbekanntes Audio und unbekannt.
- **Quellen- und Trefferqualität:** Mindest-Seeder, Ähnlichkeit von Autor/Sprecher und Titel (Prozent).
- **Indexer-Flags:** Freigabe-Flags mit Score, z. B. `freeleech`.
- **Gefahrenzone:** setzt die Download-Regeln auf Standardwerte zurück.

### Indexer-Metadaten

Zusatz-Metadaten für Prowlarr-Quellen (nicht für Chaptarr genutzt): pro Indexer aktivierbar, mit indexerspezifischen Feldern; optional lassen sich Konfigurationswerte aus einer JSON-Datei im Container laden und automatisch beobachten.

### Benachrichtigungen

HTTP-Webhooks auf Ereignisse:

| Ereignis | Wert |
| --- | --- |
| Neuer Wunsch | `onNewRequest` |
| Wunsch erfüllt | `onFulfilled` |
| Erfüllung fehlgeschlagen | `onFailedFulfillment` |

Body-Typ `text` oder `json`; Header optional als JSON. Verfügbare Variablen im Body:

`eventType`, `eventUser`, `eventUserExtraData`, `joinedUsers`, `joinedUsersExtraData`, `bookTitle`, `bookAuthors`, `bookCover`, `bookNarrators`, `bookASIN`, `torrentInfoHash`, `sourceSizeMB`, `sourceTitle`, `indexerName`, `sourceProtocol` sowie bei fehlgeschlagener Erfüllung `errorStatus`, `errorReason`.

### Sicherheit

- **Anmeldeart:** `forms` (empfohlen), `basic`, `oidc`, `none` (nur für vertrauenswürdige Netze). `ABR_APP__FORCE_LOGIN_TYPE` kann die Auswahl erzwingen.
- **Sitzungsdauer:** Zugangs-Token-Gültigkeit in Minuten (Standard 7 Tage).
- **Mindestlänge Passwort:** Standard 1 Zeichen.
- **OpenID Connect:** Client-ID/-Secret, Konfigurations-Endpunkt (`.well-known/openid-configuration`), Scopes, Username-Claim (`sub`), Gruppen-Claim, Redirect-Schema (`http`/`https`/`auto`), Logout-URL. Bei Fehlkonfiguration bleibt `/login?backup=1` als Root-Admin-Notzugang.
- **Gefahrenzone:** Anmeldungs-Secret zurücksetzen (ungültig macht alle Sitzungen).

### Protokolle

Ringpuffer der letzten 10.000 Logeinträge seit dem letzten Neustart, filterbar nach `DEBUG`, `INFO`, `WARNING`, `ERROR`.

## REST-API

Die API liegt unter `/api/...` (OpenAPI optional über `ABR_APP__OPENAPI_ENABLED=true`). Authentifizierung per API-Schlüssel (`Authorization: Bearer <key>`) oder Session-Cookie. Wichtige Endpunkte:

- `GET /api/search?q=...` – Audible-Suche, `POST /api/requests` – Wunsch anlegen
- `GET /api/requests` – Wünsche auflisten/verwalten
- `GET /api/settings/...` – Einstellungen lesen/schreiben
- `GET /book/{asin}/detail` und `/book/{asin}/similar` – HTML-Fragmente für das Buch-Sheet (HTMX)
