# Architektur

## Stack

- **Backend:** FastAPI (Python 3.14), SQLModel/SQLAlchemy, Alembic, aiohttp für Audible- und Integrationsaufrufe.
- **Templates:** Jinja2 über JinjaX-Komponenten (`templates/components`, `templates/pages`, `templates/layouts`), HTML-Minifizierung über `jinja2_htmlmin`, Attribute wie `hx-*`/`x-*` direkt in den Templates.
- **Frontend:** HTMX 2 (Navigation, Formulare, Fragmente, `hx-ext="preload"`), Alpine.js (lokale UI-Zustände), Toastify, noUiSlider. Kein Frontend-Build-Node-Prozess zur Laufzeit.
- **CSS:** Tailwind CSS 4 + daisyUI 5. `static/tw.css` wird im Dockerfile zur Build-Zeit zu `static/globals.css` kompiliert; `static/globals.css` ist ein Build-Artefakt (gitignored). Eigene Komponenten liegen in `@layer components`, gezielte Overrides gegen unlayered daisyUI-Regeln stehen am Dateiende.
- **Datenhaltung:** SQLite (`/config/db.sqlite`) oder Postgres. Migrationen laufen beim Containerstart (`alembic upgrade heads`).

## Verzeichnisstruktur

```
app/
  main.py                 FastAPI-App, Middleware, Exception-Handler
  routers/pages/          HTML-Seiten (index, search, wishlist, book, settings, auth)
  routers/api/            JSON-API (/api/...)
  internal/audible/       Audible-API (Suche, Details, Similar, Kategorien, Sprachen)
  internal/auth/          Authentifizierung, Session-Middleware, Config
  internal/models.py      SQLModel-Tabellen und DTOs
  util/i18n.py            Übersetzungsschicht (Katalog, Locale-Auflösung)
  util/locale_middleware.py  setzt Locale pro Request
  util/templates.py       JinjaX-Katalog, Globals (t, asset_version, base_url …)
  util/locales/de.json    deutscher Katalog (Keys = englische Quellstrings)
templates/
  layouts/                BaseLayout, SettingsLayout, WishlistLayout
  components/             BookCard, BookSheet*, SettingsHeader, ToastBlock, icons/*
  pages/                  Index, Search, Wishlist, Settings/*, Auth/*, …
alembic/versions/         Migrationen
static/                   tw.css, Icons, gebaute globals.css, JS-Dependencies
tests/                    pytest-Suite (FastAPI TestClient, Mock-Services)
docs/                     diese Dokumentation
```

## Request-Fluss

1. **Middleware-Kette** (`app/main.py`): `DynamicSessionMiddleware` (signierte Session-Cookies, `SameSite=Lax`) → `LocaleMiddleware` (Locale aus Benutzer oder `Accept-Language`) → `GZipMiddleware`.
2. **Seitenrouten** liefern über `catalog_response(...)` gerenderte JinjaX-Templates. `catalog_response` setzt die Locale passend zum übergebenen Benutzer, damit auch HTMX-Fragmente konsistent übersetzt sind.
3. **HTMX-Fragmente:** Routen mit `/hx-...` oder `/seite/hx-...` liefern nur Komponenten/Teilbereiche (z. B. `BookCard`, `Settings.Users.List`, `BookSheetDetail`) und tauschen sie per `hx-target`/`hx-swap` aus. Fehlermeldungen laufen über `ToastException`; der zentrale Handler übersetzt die Meldung und gibt sie als `HX-Trigger`-Toast weiter.
4. **Voll-Navigation:** Links mit `preload` und `hx-ext="preload"` nutzen HTMX-Boost-ähnliches Nachladen; das Layout setzt `aria-current` anhand des Pfads.

## Authentifizierung und Sessions

- Login-Typen: `forms` (Standard, Cookie-Session), `basic`, `oidc`, `none`.
- `auth_secret` wird in der Tabelle `config` gespeichert (nicht in der Umgebung) und überlebt Container-Neustarts; nur ein explizites Reset in „Sicherheit → Gefahrenzone" erzeugt ein neues Secret und meldet alle Sitzungen ab.
- Session-Cookies sind `HttpOnly`, `SameSite=Lax`, 14 Tage gültig (konfigurierbare Token-Gültigkeit für API/OIDC).
- Grund für `Lax` statt `Strict`: Links von anderen Anwendungen (z. B. Homer-Dashboard) sind Cross-Site-Navigationen; mit `Strict` fehlt das Cookie beim ersten Aufruf und die App zeigt trotz gültiger Session das Login-Formular.

## i18n

- Quellstrings im Code sind Englisch und dienen gleichzeitig als Schlüssel: `t("Discover")`.
- `app/util/i18n.py`:
  - `SUPPORTED_LOCALES = {"en": "English", "de": "Deutsch"}`, `LANGUAGE_TO_LOCALE` bildet Audible-Sprachnamen (`german`, `english`) auf UI-Locales ab.
  - `translate(key, locale=None, **kwargs)` sucht im JSON-Katalog der aktiven Locale, formatiert `{platzhalter}` und fällt auf den Schlüssel zurück.
  - `use_locale()` setzt eine `ContextVar`; `resolve_locale()`/`locale_from_accept_language()` implementieren die Reihenfolge: Benutzersprache → Browser-Sprache → Englisch. Eine gesetzte, aber nicht übersetzte Sprache (z. B. Französisch) fällt bewusst auf Englisch zurück.
- `LocaleMiddleware` liest die Sprache des Session-Benutzers (eine kleine DB-Abfrage pro HTML-Request, Static-Pfade werden übersprungen) und setzt für anonyme Seiten `Accept-Language`.
- Templates nutzen das JinjaX-Global `t(...)`; Python-Code nutzt `translate(...)` mit `locale=user_locale(user)` in Toasts/Fehlern. `HtmlResponse`-Toasts werden zentral in `app/util/templates.py` und im Exception-Handler übersetzt.
- Neue Sprache: JSON-Datei `app/util/locales/<code>.json` anlegen, in `SUPPORTED_LOCALES` und ggf. `LANGUAGE_TO_LOCALE` eintragen.
- Absichtlich nicht übersetzt: von Audible gelieferte Inhalte (Buchtitel, Klappentexte, Genre-Namen wie „Coming of Age“), Upstream-CHANGELOG, Produktnamen.

## Oberfläche und CSS

- **Designsystem:** System-Schriften, transluzente Chrome-Elemente (`backdrop-filter`), großzügige Rundungen, ruhige Schatten. `prefers-reduced-motion`, `prefers-reduced-transparency` und `prefers-contrast` werden respektiert.
- **App-Shell (`BaseLayout.jinja`):** Header mit Brand/Navigation/Theme-Umschalter, mobile Bottom-Tabbar (`lg:hidden`, `env(safe-area-inset-bottom)`), Hauptbereich mit `padding-bottom: calc(5.5rem + env(safe-area-inset-bottom))`.
- **Theme:** Drei Modi `system` (Standard, folgt `prefers-color-scheme` inkl. Live-Wechsel), `light` und `dark`, gespeichert in `localStorage` (`theme`). Ein Inline-Skript setzt `data-theme`, `.dark`, `data-theme-mode`, `color-scheme` und die `theme-color`-Meta (für Safaris obere/untere Leisten) vor dem ersten Paint; der Header-Button zeigt je Modus Sonne/Mond/Auto-Icon und nennt den aktuellen Modus im Tooltip. Beim Umschalten werden die `backdrop-filter`-Layer von Header und Tabbar einmal neu gezeichnet, damit Safari die Glasflächen sofort aktualisiert.
- **Cache-Busting:** `asset_version` in `app/util/templates.py` ist ein SHA1-Prefix der gebauten `static/globals.css`. Alle statischen Links tragen `?v=<asset_version>`. Das Layout enthält `data-asset-version`; nach einem HTMX-Swap vergleicht ein Listener die Version und lädt die Seite einmal neu, wenn HTML und CSS auseinanderlaufen.
- **Rails:** horizontale Scroll-Listen (`.rail`) mit Snap, Rand-Bleed und Scroll-Buttons ab Desktop.
- **Buch-Sheet:** `templates/components/BookSheet.jinja` mit `BookSheetActions`, `BookSheetDetail`, `BookSheetSimilar`. Öffnen per `openBookSheet(asin)`; Detail und Similar werden beim ersten Öffnen per HTMX geladen (`loadsheet`-Event, `data-sheet-detail`/`data-sheet-similar`). Mobile ist es ein Bottom-Sheet (`align-items: end`, bündig am Viewport), Desktop ein zentrierter Dialog. `dialog.modal`-Padding von daisyUI wird am Dateiende unlayered überschrieben.

## Datenmodell (Auszug)

- `user`: `username`, `password`, `group` (`untrusted`/`trusted`/`admin`), `root`, `extra_data`, `language` (Audible-Sprachname oder leer).
- `audiobook`: gecachte Audible-Treffer (`asin`, `title`, `subtitle`, `authors`, `narrators`, `cover_image`, `release_date`, `runtime_length_min`, `admin_note`, `fulfilled`, `updated_at`).
- `audiobookrequest`: Wunsch je Benutzer und ASIN.
- `manualbookrequest`: manuelle Wünsche ohne Audible-ASIN.
- `bookdetail`: gecachte Audible-Detaildaten für das Sheet (`asin`, `summary`, `series` als JSON-Liste `{title, sequence}`, `categories` als JSON-Liste von Pfaden, `fetched_at` mit 7-Tage-TTL).
- `notification`, `apikey`, `config` (Key/Value für Einstellungen inkl. `auth_secret`).

Migrationen: letzte Fork-Migrationen sind `b8f3a1c9d2e4` (`user.language`) und `c7d8e9f0a1b2` (`bookdetail`).

## Audible-Anbindung

- Suche/Kategorien/Similar nutzen die externen Audible-Endpunkte (`api.audible.<tld>/1.0/catalog/products`), Region aus dem Request oder `ABR_APP__DEFAULT_REGION`.
- `app/internal/audible/detail.py` lädt Detaildaten mit `response_groups=product_desc,series,category_ladders,media` (Audible erwartet die Gruppen als kommagetrennten String). Als Beschreibung wird die erste nicht-leere Quelle aus `publisher_summary`, `short_summary`, `short_description`, `merchandising_summary` verwendet, HTML entfernt und Whitespace normalisiert. Serien und Kategorie-Ladder werden bereinigt (doppelte Blattkategorien und Teilstring-Dubletten werden verworfen).
- Similar nutzt `/products/{asin}/sims` mit Fallback auf eine Autorensuche; maximal 8 Titel werden im Sheet gezeigt.
- Fehler werden geloggt und liefern leere/gecachte Daten statt Fehlerseiten; das Sheet zeigt dann „Keine Beschreibung verfügbar." bzw. „Keine ähnlichen Hörbücher gefunden.".

## Buch-Sheet Endpunkte

| Route | Methode | Antwort |
| --- | --- | --- |
| `/book/{asin}/detail?region=de` | GET | HTML-Fragment `BookSheetDetail` (Beschreibung, Tags, „Mehr anzeigen“) |
| `/book/{asin}/similar?region=de` | GET | HTML-Fragment `BookSheetSimilar` (Rail mit `BookCard`s) |
| `/request/hx-add/{asin}?sheet=1` | POST | `BookSheetActions` (Button-Zustand) plus `HX-Trigger: book-requested` |

`book-requested` aktualisiert über JavaScript alle Karten-Buttons derselben ASIN (inkl. Done-Zustand und deaktiviert).

## Admin-Einstellungen

- `SettingsLayout.jinja` definiert die Gruppen (Konto & Zugänge, Bibliothek, System) und rendert Sidebar (Desktop) bzw. umbrechende Pill-Navigation (Mobil).
- `SettingsHeader.jinja` liefert Titel + Beschreibung je Seite.
- Jede Seite ist in Karten (`.settings-card`) gegliedert, mit `.settings-card-title`/`.settings-card-desc`, Formular-Grids (`.settings-form-grid`), Abschnitten (`.settings-subsection`) und Aktionszeilen (`.settings-actions`).
- Interaktive Teilformen (Sprache, Passwort, API-Keys, Benutzerliste, Benachrichtigungen, Kategorien, Indexer, Slider) tauschen sich per HTMX selbst aus; ganzseitige Aktionen antworten mit `HX-Refresh` (z. B. Backend-Wechsel).

## Tests

`tests/` nutzt FastAPI `TestClient` mit in-memory-naher SQLite-DB, Seed-Daten (`tests/constants.py`) und Mock-Services (`tests/mock_services.py`) für externe Aufrufe. Abgedeckt sind Seitenrouten, API, Suche/Requests, Empfehlungen, Buch-Sheet (Detail-Cache, Empty-State, Similar, Chips, Sheet-Request), i18n (Übersetzung, Locale-Auflösung, deutsche Seiten, HTMX-Antworten), Sprachfilter, Statik, Chaptarr und Smoke-Tests.

## Jellyfin-Integration

- Konfiguration in `app/internal/jellyfin/config.py` (`jellyfin_base_url`, `jellyfin_api_key`, `jellyfin_library_ids`, `jellyfin_check_downloaded`), client in `app/internal/jellyfin/client.py`.
- Authentifizierung per `X-Emby-Token`. Bibliotheken kommen aus `GET /Library/VirtualFolders`, Benutzer/Admin-ID aus `GET /Users`, Items aus `GET /Users/{id}/Items` (pro ausgewählter Bibliothek mit `ParentId`, `includeItemTypes=AudioBook,Book`, `searchTerm`, Feldern `ProviderIds,Artists,AlbumArtists,People`).
- Existenzprüfung: zuerst Suche nach ASIN und Vergleich der Provider-IDs, dann Suche nach Titel und normalisierter Titel-/Autorenvergleich. Treffer setzen `fulfilled=True` wie beim Audiobookshelf-Abgleich.
- Scan nach Download/Erfüllung: `POST /Library/Refresh` im Hintergrund, analog zu Audiobookshelf.
