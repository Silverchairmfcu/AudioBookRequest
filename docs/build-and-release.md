# Build und Release

Die Pipeline liegt in `.github/workflows/build.yaml` und baut Multi-Arch-Container-Images für GitHub Container Registry (GHCR).

## Ablauf

```
push main / apple-ui-refresh / tag v*   workflow_dispatch   pull_request
             │                                 │                  │
             ▼                                 ▼                  ▼
        Job "test"  (uv, Tailwind, basedpyright, djlint, ruff, JinjaX, pytest, Alembic)
             │
             ▼
        Job "build" (QEMU + Buildx, linux/amd64 + linux/arm64, Push nach GHCR)
```

### Test-Job

Läuft auf `ubuntu-latest` und macht:

1. `uv sync --all-extras` (Python 3.14)
2. daisyUI-Bundles laden, Tailwind CLI 4.1.18 (linux-x64) herunterladen und `static/globals.css` bauen
3. `uv run app/util/fetch_js.py` (HTMX, Alpine, Toastify)
4. `basedpyright`, `djlint --check`, `ruff format --check`, `ruff check`
5. JinjaX-Check mit Globals-Liste (`content base_url json_regexp audible_regions version changelog getattr t get_locale asset_version`, Filter `toJSstring`)
6. `pytest tests -q`
7. Alembic-Check gegen eine frische SQLite-DB (`alembic upgrade heads && alembic check`)

### Build-Job

- Braucht den Test-Job.
- Läuft bei Pushes auf `main`, `apple-ui-refresh`, Tags `v*`, bei `workflow_dispatch` und bei Pull Requests.
- Verwendet `docker/setup-qemu-action` + `docker/setup-buildx-action`, Login für GHCR nur außerhalb von PRs (`GITHUB_TOKEN`), Cache über `type=gha`.
- Plattformen: `linux/amd64,linux/arm64` (PRs werden nur für `linux/amd64` gebaut, kein Push).
- Labels: `org.opencontainers.image.source`, `revision`, `version`, `licenses=GPL-3.0`.
- Build-Argument `VERSION` setzt `ABR_APP__VERSION` im Image (sichtbar im Versions-Badge der UI).

### Tags

| Trigger | Image-Tags | VERSION |
| --- | --- | --- |
| Push `main` | `nightly`, `main`, `sha-<7>` | `nightly-<7>` |
| Push `apple-ui-refresh` | `edge`, `apple-ui-refresh`, `sha-<7>` | `edge-<7>` |
| Tag `vX.Y.Z` | `X.Y.Z`, `X.Y`, `X`, `latest`, `sha-<7>` | `X.Y.Z` |
| `workflow_dispatch` | Branch-Tag wie oben (z. B. `nightly`/`edge`) + `sha-<7>` | `<branch>-<7>` |
| Pull Request | kein Push, nur Build-Validierung | `pr-<7>` |

Image-Name: `ghcr.io/<owner>/<repo>` in Kleinbuchstaben, hier `ghcr.io/silverchairmfcu/audiobookrequest`.

## Pull und Sichtbarkeit des Pakets

```bash
docker pull ghcr.io/silverchairmfcu/audiobookrequest:nightly
docker pull ghcr.io/silverchairmfcu/audiobookrequest:edge
```

GitHub legt GHCR-Pakete standardmäßig privat an. Damit andere das Image ohne Login ziehen können, ist das Paket einmalig auf öffentlich zu stellen:

- Weboberfläche: Repository → **Packages** → `audiobookrequest` → **Package settings** → **Change visibility** → Public.
- API (mit eigenem Token mit `write:packages`):

```bash
curl -X PATCH \
  -H "Authorization: Bearer $GITHUB_TOKEN" \
  -H "Accept: application/vnd.github+json" \
  https://api.github.com/user/packages/container/audiobookrequest \
  -d '{"visibility":"public"}'
```

Nach dem ersten erfolgreichen Push prüft die Pipeline zusätzlich nichts zur Sichtbarkeit; das Image ist technisch vorhanden, aber ggf. nur mit GitHub-Login ziehbar (`docker login ghcr.io`). Nach dem Umstellen auf public ist ein anonymer `docker pull` möglich.

## Eigenes Release

```bash
git checkout main
git pull
git tag v2.1.0
git push fork v2.1.0
```

Die Pipeline baut `2.1.0`, `2.1`, `2`, `latest`, `sha-<short>`. `latest` zeigt danach auf dieses Release, `nightly` bleibt der jeweils letzte `main`-Stand.

Für einen Fork in einem anderen Account/Repo sind keine Änderungen nötig: Image-, Tag- und Badge-Namen leiten sich aus `github.repository` ab.

## Lokaler Build

Amd64:

```bash
docker build --build-arg VERSION=dev -t audiobookrequest:dev .
```

Multi-Arch (benötigt Buildx + QEMU):

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --build-arg VERSION=dev \
  -t "$USER/audiobookrequest:dev" \
  --push .
```

Arm64-Image lokal auf arm64-Hardware testen:

```bash
docker run --rm -p 8000:8000 audiobookrequest:arm64
```

## Pipeline-Debugging

- Läuft nur der Test-Job und der Build-Job nicht: Trigger/Branch prüfen (Build nur auf `main`, `apple-ui-refresh`, `v*`, `workflow_dispatch`).
- `denied: permission_denied` beim GHCR-Push: im Repository unter **Settings → Actions → General → Workflow permissions** „Read and write permissions“ setzen; die Workflow-Datei deklariert `packages: write` selbst.
- Arm64-Builds langsam: normal durch QEMU; Caches (`type=gha`, Scope pro Branch/Tag) beschleunigen Folge-Builds.
- Test-Job rot: lokal dieselben Befehle aus `docs/development.md` laufen lassen; JinjaX-Check benötigt die aktuelle Globals-Liste, `globals.css` muss vor Tests gebaut sein.
- Actions in einem Fork deaktiviert: **Settings → Actions → General → Allow all actions** aktivieren (oder per API `PUT /repos/<owner>/<repo>/actions/permissions` mit `{"enabled":true,"allowed_actions":"all"}`).

## Release-please

Die Upstream-Workflow-Datei `release-please.yaml` wurde in diesem Fork entfernt, weil sie ein `RELEASE_PLEASE_TOKEN`-Secret erwartet und sonst bei jedem `main`-Push rot läuft. Releases werden über Git-Tags `vX.Y.Z` gesteuert; `CHANGELOG.md` bleibt als Upstream-Datei bestehen und wird im Versions-Dialog angezeigt.
