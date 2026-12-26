# Änderungen gegenüber dem Upstream

Basis: [markbeep/AudioBookRequest](https://github.com/markbeep/AudioBookRequest), Branch `main` (Commit `16d74ff`). Der Fork `Silverchairmfcu/AudioBookRequest` führt die Änderungen auf `apple-ui-refresh` (später `main`) und steht wie der Upstream unter GPL-3.0.

## Überblick

| Bereich | Commits (Auszug) | Kurzbeschreibung |
| --- | --- | --- |
| Sprachfilter pro Benutzer | `0b28b40` | `user.language`, Migration `b8f3a1c9d2e4`, Filter für Suche/Kategorien/Empfehlungen. |
| UI-Refresh | `5ea70f7` | App-Shell, Header, mobile Bottom-Tabbar, Hero, Rails, Dark/Light, CSS-Layer-Fixes. |
| i18n Deutsch | `ee1c0b8`, `8e112b4` | Übersetzungsschicht, deutscher Katalog, übersetzte Toasts/Fehler/HTMX-Fragmente. |
| Session-Fix | `36f91d8` | `SameSite=Lax` statt `Strict` für Session-Cookies. |
| Cache/Mobil-Fixes | `9af1ac9` | `asset_version` (CSS-Hash), Reload-Guard, gestapelte Sektionsköpfe, Rail-Bleed, mehr Tabbar-Abstand. |
| Buch-Sheet | `5c78fb9` | Detail-Modal mit Metadaten, Audible-Details, Ähnlichen, Chips, Sheet-Request, Migration `c7d8e9f0a1b2`. |
| Admin-Einstellungen | `2a403ce` | Neue Gruppen/Navigation, Seitenköpfe, Kartenstruktur, Backend-Auswahlkarten, Security-Karten, Benutzerformular. |
| Theme-Modi | Theme-Commit | System/Hell/Dunkel-Zyklus mit Auto-Icon, Live-OS-Wechsel, dynamische `theme-color`-Meta für Safari-Leisten, Repaint der Glas-Chrome. |
| Doku & CI | siehe `docs/`, `.github/workflows/build.yaml` | README, Doku, Multi-Arch-GHCR-Pipeline. |

## Oberfläche

- Neues `BaseLayout.jinja`: transluzenter Sticky-Header mit Brand, Desktop-Navigation und Theme-Umschalter; mobil fixe Bottom-Tabbar mit `env(safe-area-inset-bottom)`; `scrollRail()`-Helper respektiert `prefers-reduced-motion`; `aria-current` aus dem Pfad.
- `static/tw.css`: eigener Komponentenblock in `@layer components`, damit Tailwind-Utilities greifen; gezielte unlayered Overrides für daisyUI (`.modal`-Padding beim Buch-Sheet, Zellborders der mobilen Wishlist-Tabelle, Fokusringe der Suchleiste).
- Neue Komponenten: `BookCard.jinja`, `BookSheet.jinja`, `BookSheetActions.jinja`, `BookSheetDetail.jinja`, `BookSheetSimilar.jinja`, `SettingsHeader.jinja`.
- Seiten: `Index` (Hero, „Für dich“, „Beliebt“, Kategorien inkl. „Diese Woche im Trend“), `Search`, `Wishlist`, Auth/Init und alle Settings-Seiten überarbeitet.
- `prefers-reduced-motion`, `prefers-reduced-transparency` und `prefers-contrast` werden in CSS und JS berücksichtigt.

### Asset-Version und Cache

- `asset_version` in `app/util/templates.py`: SHA1-Prefix (10 Zeichen) der gebauten `static/globals.css`, als `?v=...` an allen statischen Links.
- `data-asset-version` im Layout; `htmx:afterSettle` vergleicht Stylesheet-URL und Marker und lädt die Seite einmal neu, wenn ein offener Tab nach einem Deploy neues HTML mit altem CSS erhält.
- `static/globals.css` bleibt Build-Artefakt; im Dockerfile wird sie aus `static/tw.css` erzeugt.

## Internationalisierung (i18n)

- `app/util/i18n.py`: `translate()`, `use_locale()` (ContextVar), `get_locale()`, `user_locale()`, `locale_from_accept_language()`, `resolve_locale()`, `SUPPORTED_LOCALES = {"en", "de"}`, `LANGUAGE_TO_LOCALE` (`german` → `de`, `english` → `en`).
- `app/util/locales/de.json`: ~500 Schlüssel; Keys sind die englischen Quellstrings. Fehlende Keys fallen auf Englisch zurück; gesetzte, aber nicht übersetzte Sprachen (z. B. Französisch) ebenfalls auf Englisch.
- `app/util/locale_middleware.py`: setzt Locale pro Request aus Session-Benutzer oder `Accept-Language`; überspringt `/static/...`.
- `app/util/templates.py`: JinjaX-Global `t`, Locale beim Rendern in `catalog_response`, Toast-Übersetzung in `catalog_response_toast`; `app/main.py` übersetzt `ToastException`-Meldungen zentral.
- Alle Seitenrouten, Settings-Formulare, Toasts, Validierungs- und API-Fehlermeldungen wurden auf `translate()`/`t()` umgestellt; das JinjaX-Global `asset_version`/`t`/`get_locale` steht in der Globals-Liste des Checks im `justfile`.
- Absichtlich englisch: Audible-Inhalte (Titel, Beschreibungen, Genre-Namen), Upstream-CHANGELOG, Produktnamen.

## Theme und Safari-Leisten

- Der Header-Button zyklisiert `system` (Standard) → `light` → `dark`; das Icon zeigt Sonne, Mond oder Auto-Symbol, Tooltip/`aria-label` nennen den Modus (übersetzt).
- `matchMedia('(prefers-color-scheme: dark)')`-Listener aktualisiert im `system`-Modus sofort, wenn das Betriebssystem umschaltet.
- Die früheren zwei `theme-color`-Meta-Tags mit `media`-Abfragen (die nur dem System folgten) sind durch ein dynamisch aktualisiertes Meta ersetzt; zusätzlich werden `color-scheme`, `html`-Hintergrund und `data-theme` gesetzt, damit Safari-Adressleiste und Toolbar der App-Palette folgen.
- Beim Wechsel werden die `backdrop-filter`-Layer von `.app-header` und `.tabbar` für einen Frame zurückgesetzt, damit Safari die transluzenten Flächen nicht mit veralteter Farbe stehen lässt.

## Session-Cookies

- `app/internal/auth/session_middleware.py`: `same_site="lax"` in allen drei `SessionMiddleware`-Konstruktionen. Mit `Strict` fehlte das Cookie bei Navigation von externen Dashboards (Homer) und die Login-Route zeigte trotz gültiger Session das Formular.
- `auth_secret` bleibt unverändert in der `config`-Tabelle; Container-Neustarts melden keine Sitzungen ab.

## Buch-Sheet

- **Datenmodell:** Tabelle `bookdetail` (`BookDetail` in `app/internal/models.py`), Migration `c7d8e9f0a1b2_add_book_detail.py` (`asin`, `summary`, `series` JSON, `categories` JSON, `fetched_at`).
- **Audible-Details:** `app/internal/audible/detail.py` mit `AudibleProductDetail`, `fetch_book_detail()`, `get_book_detail()` (7-Tage-TTL, stale Daten bei API-Fehler). Response-Groups als Komma-String `product_desc,series,category_ladders,media`; Region wird aus dem Request durchgereicht. Beschreibung: erste nicht-leere Quelle aus `publisher_summary`, `short_summary`, `short_description`, `merchandising_summary`, HTML entfernt. Serien als `{title, sequence}`; Kategorien dedupliziert (gleiche Blätter und Teilstring-Dubletten).
- **Endpunkte:** `app/routers/pages/book.py`:
  - `GET /book/{asin}/detail?region=de` → `BookSheetDetail`
  - `GET /book/{asin}/similar?region=de` → `BookSheetSimilar` (bis zu 8 Titel über `list_similar_audible_books`, `upsert_books`, ABS-Abgleich)
- **Request aus dem Sheet:** `POST /request/hx-add/{asin}?sheet=1` liefert `BookSheetActions` und `HX-Trigger: book-requested`; JavaScript aktualisiert alle Karten-Buttons derselben ASIN.
- **UI:** Buch-Sheet mit Cover, Titel, Untertitel, Autoren, Sprechern (3 + N), Erscheinungsjahr, Dauer, Status, Audible-Link, Suchchips zu `/search?q=...`, Klappentext („Mehr anzeigen“ ab 160 Zeichen), Reihen-/Kategorie-Tags und Similar-Rail. Mobil Bottom-Sheet bündig am Viewport, Desktop zentriert.

## Admin-Einstellungen

- Navigation in `SettingsLayout.jinja`: **Konto & Zugänge** (Mein Konto, Benutzer), **Bibliothek** (Download-Backend, Audiobookshelf, Download-Regeln, Indexer), **System** (Benachrichtigungen, Sicherheit, Protokolle). Mobil umbrechende Pills (3 Reihen) statt horizontal abgeschnitten.
- `SettingsHeader.jinja` auf jeder Seite; einheitliche Karten-Klassen in `static/tw.css`.
- Download-Backend (`/settings/prowlarr`): Auswahlkarten mit Radio-Optik und Beschreibung, einklappbarer Backend-Vergleich, getrennte Karten für Verbindung (Status-Pill), Kategorien und Indexer.
- Audiobookshelf: Karten „Verbindung“ und „Bibliotheksabgleich“.
- Download-Regeln: Abschnitte „Automatischer Download“, „Qualitätsgrenzen (kbit/s)“, „Quellen- und Trefferqualität“, „Indexer-Flags“, „Gefahrenzone“.
- Sicherheit: Formular in Karten „Anmeldung“ und „OpenID Connect“ plus Aktionskarte mit Speichern-Hinweis.
- Benutzer: Rollenlegende als einklappbares `<details>`, kompaktes zweispaltiges Anlege-Formular mit Pflichtfeld-Markierung; doppelte Element-IDs (`select-group`, `select-language`) behoben; Auto-Save-Hinweis ergänzt.
- Indexer: „Enable Indexer“-Checkbox lag außerhalb des Alpine-`x-if`-Templates und wurde pro Indexer gerendert → in das Template verschoben, Formular-ID korrigiert.
- Benachrichtigungen: Ereignis-/Body-Bezeichnungen übersetzt, Formular in „Ziel“ und „Ereignis und Inhalt“ gegliedert.

## Tests

Neu/erweitert:

- `tests/test_i18n.py`: Übersetzung/Fallback, Locale-Auflösung, deutsche Startseite, Accept-Language-Fallback, Wunschliste/Einstellungen, HTMX-Sprachwechsel, Fehlermeldung.
- `tests/test_book_sheet.py`: HTML-Strip, Parsen der Audible-Antwort, Detail-Cache, Empty-State, Similar (leer und mit Karten), Sheet-Markup mit Suchchips, Sheet-Request mit `HX-Trigger`.
- `tests/test_page_endpoints.py`: `SameSite=lax` im Login-Set-Cookie.
- Gesamtsuite lokal: 120+ Tests grün, dazu `basedpyright`, `ruff`, `djlint`, JinjaX-Check.

## Bekannte Grenzen / offene Punkte

- Kein Netflix-artiges nummeriertes Top-10; „Diese Woche im Trend“ ist eine unnummerierte Rail aus Audible-Trending, „Beliebt“ basiert auf lokalen Wünschen.
- Audible-Kategorienamen werden in der Sprache der Audible-Region übernommen (z. B. „Coming of Age“), nicht nachübersetzt.
- Die Upstream-Release-Pipeline (`release-please`) ist im Fork durch die Tag-basierte Multi-Arch-Pipeline ersetzt.
- Gearbeitet wird auf `apple-ui-refresh`; `main` wird beim Releasen nachgezogen.

## Fork-Funktionen (Dezember 2026)

- **Wishlist:** Nutzerfilter (Admin), Sortierung über die Spaltenköpfe (Titel, Autor, Sprecher, Release, Länge, Anfragedatum, Anzahl) und neue Spalte mit dem frühesten Anfragedatum; Sortierung/Filter bleiben bei HTMX-Aktionen erhalten.
- **Startseite:** Kategorien erweitert (Sci-Fi/Fantasy, Krimi/Thriller, Romance, Kinder) und Trending/Neuerscheinungen über `products_sort_by` (`BestSellers`/`ReleaseDate`) statt reiner Keyword-Suche. Auswahl und Reihenfolge über `ABR_APP__HOME_CATEGORIES`, eigene Kategorien über `ABR_APP__HOME_CUSTOM_CATEGORIES`.
- **Sprachfilter Auto-Download:** Audible-Sprache wird am Buch gespeichert; unter Einstellungen > Download lässt sich eine Liste erlaubter Sprachen setzen. Leer lassen erlaubt alle Sprachen.
- **Prowlarr Download-Client:** Optionaler Download-Client für Grabs (`downloadClientId` im Prowlarr-Grab), damit getrennte Prowlarr-Clients für Hörbuch/Hörspiel ihre eigenen Kategorien und Ordner nutzen.
- **Audiobookshelf:** Mehrere Bibliotheken auswählbar; Suche, Existenzprüfung, Scan und Bibliotheksauflistung laufen über alle ausgewählten IDs, alte Einzel-Library-Konfiguration bleibt kompatibel.
- **Jellyfin:** Eigene Einstellungen (URL, API-Schlüssel, Bibliotheken, Abgleich aktiv), API unter `/api/settings/jellyfin` inklusive Test-Connection. Bei aktiviertem Abgleich werden Suchergebnisse und Buch-Sheet-Empfehlungen zusätzlich gegen Jellyfin geprüft (Provider-IDs/ASIN, sonst normalisierter Titel und Autor) und Treffer als geladen markiert; nach Downloads/Erfüllungen wird `POST /Library/Refresh` ausgelöst.
- **Buch erschienen:** Neues Event `onBookReleased` für Benachrichtigungen. Ein Hintergrund-Task im App-Lifespan prüft stündlich (konfigurierbar über `ABR_APP__RELEASE_CHECK_INTERVAL_MINUTES`) angefragte Bücher mit überschrittenem `release_date` und sendet die Benachrichtigung genau einmal (`release_notified`). Bereits erschienene Bücher werden beim Request direkt als benachrichtigt markiert; die Migration setzt den Merker für vorhandene alte Bücher.
