# Entwicklung

## Voraussetzungen

- Python 3.14 (via `uv`, `.python-version` beachten)
- [uv](https://docs.astral.sh/uv/)
- Tailwind CSS CLI 4.1.18 und die daisyUI-Bundles (oder `mise install` für alle Tools aus `mise.toml`)
- optional Docker für den lokalen Test-Stack

## Setup

```bash
uv sync --all-extras

# daisyUI-Bundles und Tailwind CLI (gleiche Version wie im Dockerfile)
curl -sLo static/daisyui.mjs https://github.com/saadeghi/daisyui/releases/latest/download/daisyui.mjs
curl -sLo static/daisyui-theme.mjs https://github.com/saadeghi/daisyui/releases/latest/download/daisyui-theme.mjs
curl -sLo /tmp/tailwindcss https://github.com/tailwindlabs/tailwindcss/releases/download/v4.1.18/tailwindcss-linux-x64
chmod +x /tmp/tailwindcss

# Frontend-Abhängigkeiten und CSS
/tmp/tailwindcss -i static/tw.css -o static/globals.css -m
uv run app/util/fetch_js.py

# Datenbank
uv run alembic upgrade heads
uv run fastapi dev
```

`static/globals.css` ist ein Build-Artefakt und nicht eingecheckt. Nach jeder Änderung an `static/tw.css` oder an Tailwind-Klassen in Templates neu bauen:

```bash
/tmp/tailwindcss -i static/tw.css -o static/globals.css -m
```

Mit `mise install` stehen `tailwindcss`, `just`, `uv`, `node` und `sqlite` in passender Version bereit; das `justfile` bündelt die üblichen Befehle (`just dev`, `just tw`, `just format_html`, `just test`, `just install_daisy`).

## Konfiguration in der Entwicklung

`.env.local` (gitignored) wird automatisch gelesen. Nützliche Werte:

```dotenv
ABR_APP__CONFIG_DIR=./config
ABR_APP__DEBUG=true
ABR_APP__DEFAULT_REGION=de
ABR_APP__INIT_ROOT_USERNAME=admin
ABR_APP__INIT_ROOT_PASSWORD=admin
```

Alternativ Variablen direkt vor den Start schreiben: `ABR_APP__CONFIG_DIR=/tmp/abr-dev ABR_DB__SQLITE_PATH=dev.sqlite uv run fastapi dev`.

## Tests und Checks

```bash
uv run basedpyright
uv run djlint templates --extension=jinja --check
uv run ruff format --check app
uv run ruff check app
uv run app/util/test_jinjax.py templates/ -g content base_url json_regexp audible_regions version changelog getattr t get_locale asset_version -f toJSstring
uv run pytest tests
```

- **JinjaX-Check:** Die Liste der Global-Variablen (`-g ...`) muss bei jedem neuen Jinja-Global erweitert werden (im `justfile` und in der CI). Aktuell: `content`, `base_url`, `json_regexp`, `audible_regions`, `version`, `changelog`, `getattr`, `t`, `get_locale`, `asset_version`; Filter `toJSstring`.
- **djlint:** `uv run djlint templates --extension=jinja --reformat` formatiert Jinja-Templates, danach `--check` prüfen.
- **ruff:** Formatierung und Lint für `app/`; Tests liegen außerhalb und werden nicht von `ruff format app` erfasst.
- **Tests:** `tests/conftest.py` setzt eine SQLite-DB und Mock-Services; einzelne Dateien lassen sich mit `uv run pytest tests/test_book_sheet.py -q` laufen.

## Lokaler Test-Stack (Prowlarr, Chaptarr, qBittorrent)

`docker compose --profile local up` startet ABR, Prowlarr, Chaptarr und qBittorrent. Konfiguration liegt unter `./data/<service>`, Downloads/Hörbücher unter `./tmp/...`. Mit `python3 scripts/setup_local_stack.py` wird der Stack einmalig konfiguriert (siehe Upstream-README-Kapitel „Local test stack“).

## Migrationen

```bash
uv run alembic revision --autogenerate -m "kurze beschreibung"
uv run alembic upgrade heads
```

Neue Tabellen als SQLModel in `app/internal/models.py` definieren, dann Migration erzeugen. Beim Containerstart läuft `alembic upgrade heads`. Die SQLite-Variante nutzt `batch_alter_table`-Muster für Spaltenänderungen (siehe `alembic/versions/b8f3a1c9d2e4_add_user_language.py`).

## Übersetzungen erweitern

1. Text im Template mit `t("English source")` umschließen (Python: `translate("...")`) oder neue Keys für dynamische Texte ergänzen.
2. Deutsche Übersetzung in `app/util/locales/de.json` unter exakt demselben Schlüssel eintragen. Platzhalter (`{name}`) müssen identisch sein.
3. Audit gegen fehlende Keys:

```bash
python3 - <<'PY'
import json, re, pathlib
de = json.load(open('app/util/locales/de.json'))
pat = re.compile(r'\b(?:t|translate)\(\s*(["\'])((?:\\.|(?!\1).)*)\1', re.S)
used = {m.group(2) for p in list(pathlib.Path('templates').rglob('*.jinja')) + list(pathlib.Path('app').rglob('*.py')) if '__pycache__' not in str(p) and '/locales/' not in str(p) for m in pat.finditer(p.read_text(errors='ignore'))}
missing = [k for k in used if k not in de and k.replace('\\"', '"').replace("\\'", "'") not in de]
print(len(used), "keys, missing:", missing)
PY
```

4. Neue UI-Sprache: `app/util/locales/<code>.json`, Eintrag in `SUPPORTED_LOCALES` und bei Bedarf `LANGUAGE_TO_LOCALE` in `app/util/i18n.py`.

## UI prüfen

- Mit laufendem Dev-Server `http://127.0.0.1:8000/` öffnen; die Demo-Daten kommen aus Suche/Empfehlungen oder einer lokalen Seed-DB.
- Mobile Ansicht mit 393×852 simulieren (DevTools oder `chromium --headless --remote-debugging-port=9222` + CDP `Emulation.setDeviceMetricsOverride`).
- Nach CSS-/Template-Änderungen daran denken: `globals.css` neu bauen, sonst zeigt der Browser alte Styles; im Dev-Betrieb ggf. hart neu laden.

## Buch-Sheet und HTMX-Fragmente

- `templates/components/BookSheet.jinja` wird aus `BookCard.jinja` eingebunden und enthält die Container `[data-sheet-detail]`/`[data-sheet-similar]`.
- Beim Öffnen triggert `openBookSheet(asin)` in `BaseLayout.jinja` das Event `loadsheet`; die Container rufen dann `/book/{asin}/detail?region=...` bzw. `/book/{asin}/similar?region=...` ab.
- Detaildaten werden in `bookdetail` gecacht (TTL 7 Tage, `app/internal/audible/detail.py`). Für lokale Tests ohne Audible-Zugriff einen `BookDetail`-Datensatz anlegen oder `fetch_book_detail` monkeypatchen (siehe `tests/test_book_sheet.py`).

## CSS-Architektur

- Eigene Komponenten in `static/tw.css` innerhalb von `@layer components`; Tailwind-Utilities müssen sie überschreiben können.
- daisyUI emittiert Regeln außerhalb des Layers. Wenn ein daisyUI-Stil eine Komponente stört (z. B. `.modal`-Padding, `.table`-Zellborders), am Dateiende einen kurzen unlayered Override mit Kommentar ergänzen.
- Neue Settings-Bausteine nutzen die vorhandenen Klassen `.settings-header`, `.settings-card-title`, `.settings-card-desc`, `.settings-subsection`, `.settings-form-grid`, `.settings-field`, `.settings-actions`, `.settings-note`, `.settings-details`, `.backend-option`.

## Commits und Releases

- Konventionelle Commits (`feat:`, `fix:`, `docs:` …), keine Agent-/Tool-Trailer in Commits.
- Die CI baut bei Pushes auf `main` und `apple-ui-refresh` sowie bei `v*`-Tags. Details in [build-and-release.md](build-and-release.md).
