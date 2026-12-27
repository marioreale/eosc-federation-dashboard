# EOSC Federation Dashboard

Live dashboard: **https://marioreale.github.io/eosc-federation-dashboard/**

All 28 EOSC Nodes on one page, in four views:

- **Map** (opens first): one vertical slice per Node type, from left to right
  e-Infrastructure (EC) with the EU Node, e-Infrastructure, Thematic and
  National, with the Nodes in alphabetical order inside each slice. The EU Node
  counts as an e-Infrastructure Node in the type filter and the List
  (maintainer determination, 2026-12-21);
- **Circles**: the EU Node at the centre, then rings for the e-Infrastructure,
  Thematic and National Nodes;
- **Geomap**: a map of Europe, with the national Nodes at the centre of their
  country and the others at the headquarters of their lead organisation;
- **List**: one row per Node.

Each Node is coloured by the status of its catalogues. Clicking a
Node opens a pop-up with:

- its catalogues and what each one returned;
- the number of services listed;
- its data providers and hosting repositories.

The boxes above the views give the Federation totals, and each opens the list
behind it. The first one, on the left, also gives the Nodes in production and those
in enrolment: two buttons that show only those Nodes in the views, the same as the
"Production status" filter (a second click shows them all again). The other totals come from the Nodes in production only. The last one,
on the right, is the total number of records: the sum
of the records of all the unique data providers found by eosc-catalogues-test,
each added once. Its pop-up lists the providers by number of records with their
share, says when one provider outweighs all the others and names the Research
Product Catalogues that gave no count in that run. For Zenodo, only the European
DTO Node's own community is counted, not the whole repository. A second link in
that box, "Records per Node", opens the same records by Node, counted again at
every build: a data provider found by two Nodes counts for both there and once
in the total, and the pop-up gives the difference.

The title in the header is a link to the home page of the dashboard: the Map, without
search or filters.

Two buttons in the header, "Node Landing Page results" and "Catalogue
results", each open a pop-up with a link to the results page of a test suite:
[eosc-basic-compliance](https://eosc-basic-compliance-36c8e8.pages.eudat.eu/)
and [eosc-catalogues-test](https://marioreale.github.io/eosc-catalogues-test/),
with the run the dashboard shows. Under them, one line per suite gives the
date and time (Rome time) of the run shown, with links to its CI run and report;
a line turns amber, with a ⚠, when that run is more than 26 hours old
(`STALE_HOURS` in `web/app.js`), so a dashboard showing old results is told
apart from a current one.

The Node Information Explorer is in the Map view, as the lower part of the
e-Infrastructure (EC) slice, and in the bottom left corner of the Circles and Geomap views (on the
Geomap in the Atlantic, clear of Portugal and Spain): drag a
Node onto it to open everything the dashboard
knows about that Node (its Landing Page compliance and its catalogues); the
Node then goes back where it was.

In the Map, Circles and Geomap views you can drag a Node to move it, or move the
selected Node with the arrow keys. Your browser keeps the layout of each view
until you press its "Reset layout".

The Geomap can be zoomed with the mouse wheel (towards the pointer), a double click or
the buttons at its top right corner, up to 8 times; drag the map to move around. The
Node boxes grow more slowly than the map, so crowded Nodes come apart. "Whole map" goes
back to the start; with the whole map in view, turning the wheel back scrolls the page.
On touch screens two fingers zoom the page, as in the other views.

On the Geomap, where each Node goes is in `config/nodes.yaml`: `country` for the national Nodes,
`headquarters` (lead organisation, city, coordinates and the page they come from)
for the others. The lead organisation is the first Coordinating organisation on
the Node's eosc.eu page, except for Life Sciences Connect, which is placed at the
ELIXIR Hub (maintainer choice). Several Nodes share a city or do not fit side by side:
`geomap_shift` sets the box of such a Node aside, a white line joins it to its
place, and the page pushes apart any boxes that still overlap. The map itself,
`config/europe_map.json`, is made once by `scripts/europe_map.py` from the
public-domain borders of Natural Earth; countries with a national Node are light
green, the others dark green; the page loads nothing from other sites.

On the Map, in the Circles and on the Geomap, each Node box shows the Node's logo without the
part common to all of them ("EOSC Node |"): the images in `web/logos-short/`,
made from those in `web/logos/` by `scripts/crop_logos.py` (run it with
`uv run --with pillow python scripts/crop_logos.py` after adding or changing a
logo). The script cuts at the logo's vertical separator, keeps only the Node's
name (not the subtitle under it, e.g. "Health & Food") and scales each crop
so that all names come out in the same type size. Long names (e.g. "Scholarly
Commons", "North Macedonia") are set on two lines, in a slightly smaller type
(for Scholarly Commons and European DTO the two lines are set a little closer
together, `LEADING_BY_ID` in the script).
The common part comes back as a small "EOSC Node |" prefix in the top left
corner of every box. On the Map and Circles all the Node boxes but the European
Commission's have the same width and one of two heights, one for names on one
line and one for names on two: a name wider than the box (e.g. METROFOOD-RI, a
single word) is drawn smaller.

On the Map and in the Circles the names are drawn slightly heavier than in the
logos, to be easier to read, above all those in pink: the images in
`web/names-bold/` set each `map_name` of `config/nodes.yaml` in Roboto at weight
450 (the logos are in Roboto Regular, 400; Medium is 500), in the size and on
the lines of the cropped logos. A Node without one shows its cropped logo.
After adding or renaming a Node, make them again with
`uv run --with pillow python scripts/bold_names.py "<path to Roboto[wdth,wght].ttf>"`
(the variable Roboto font of Google Fonts; the weight is `WEIGHT` in the script).

In every view, the names of Nodes in production are written in black and those
still in enrolment in EOSC pink (on the Map and in the Circles, the name is
drawn in pink). This comes from the "Node Status" column of the
Overview tab of the Production Checklist for EOSC Nodes spreadsheet, copied
into `production_status` in `config/nodes.yaml`.

Version 0.1 uses two sources: the results of
[eosc-catalogues-test](https://github.com/marioreale/eosc-catalogues-test), for
the catalogues, and those of
[eosc-basic-compliance](https://gitlab.eudat.eu/EOSC-A/eosc-basic-compliance), for
the Landing Page compliance shown in the Node Information Explorer, read from
its GitLab Pages like the GitLab copy of this dashboard: the scheduled runs are
published there, while the GitHub workflow of eosc-basic-compliance is manual
only and publishes no results. Both dashboards so show the same run. The
structure allows further suites (e.g. AAI proxy) to be added as more sources and
more sections of the pop-ups.

## Data sources

| Source | Where | Used for |
|---|---|---|
| `config/nodes.yaml` | this repository | the 28 Nodes: id, name, family (ring), place on the Geomap, eosc.eu page, Landing Page (row 20 of each Node tab of the Production tracking spreadsheet) |
| `config/untested_catalogues.yaml` | this repository | catalogues a Node has registered that eosc-catalogues-test does not test yet (none at the moment) |
| `config/catalogue_reviews.yaml` | this repository | maintainer determinations on catalogue outcomes: the status shown for a catalogue on which the suite only made observations (the observations stay listed, the suite's own status is shown beside it) |
| eosc-catalogues-test `results/results.json` | `config/sources.yaml` | catalogues per Node, endpoint answers, checks, services, data providers, hosting repositories |
| eosc-basic-compliance `results.json`, as published on its GitLab Pages | `config/sources.yaml` | Node Landing Page compliance: one verdict per Production Checklist point and per Node, with its evidence and any maintainer determination. Optional: without it the dashboard is built without that section |

Each build stores a copy of every source under `dist/data/sources/`, with its
SHA-256, so any figure on the page can be traced back to the suite run it came from.
The page also shows the run date, the commit and a link to the CI run.

Node ids match the catalogue suite's node ids. If a catalogue's node is missing
from `config/nodes.yaml`, the build lists it under `unmatched_nodes` in
`dashboard.json` and does not drop it silently.

## Catalogue history

Each build reads the `data/history.json` published by the previous build
(`history.published_url` in `config/sources.yaml`; `--history <URL or path>` to
use another), adds the catalogue run it is built from (once per run, by its
`generated` time), keeps the last 30 days and publishes it again. Each
catalogue card then shows the share of runs in those days without FAIL, the
time of the last FAIL and one square per run (up to the last 30, oldest
first). If no history is published yet (HTTP 404), a new one starts; any other
error stops the build, so a history is never published with its earlier runs
lost.

Runs from before the history was published are in `config/history-seed.json`,
rebuilt from the suite's earlier `results.json` files with
`uv run python scripts/history_seed.py <results.json ...>`, and classified with
the current configuration (`--exclude <generated>` leaves out a run where the
runner's network, not the catalogues, failed). The build adds the seed's runs that the published
history does not have; the 30-day window drops them in time.

## Accessibility

The page aims at WCAG 2.1 AA and is checked with axe-core on the Map, Circles,
Geomap and List views and on the pop-ups:

- text contrast at least 4.5:1: where EOSC Lively Green carries white text it is
  deepened to `#007c86`. One exception is kept on purpose: the names of Nodes in
  enrolment, and their count in the first box, stay in EOSC Mild Pink `#ff5b7f` on white (2.98:1), the brand colour
  (maintainer determination, 2026-12-20); this is the only contrast finding axe-core
  reports;
- everything works from the keyboard: a "Skip to the Nodes" link, Tab to each
  Node and Enter or Space to open it, arrow keys to move it, buttons to zoom the Geomap, which
  follows the selected Node; a pop-up keeps the
  focus inside, closes with Escape and gives the focus back to what opened it;
- the 30-day strip of each catalogue has a text equivalent for screen readers;
- animations and transitions are off when the system asks for reduced motion.

## Phones

On screens up to 700 px wide (smartphones) the page switches to a phone layout:

- the Map is arranged in two vertical blocks, e-Infrastructure (EC), e-Infrastructure and
  Thematic on top and National below, so the Node boxes are about twice as large;
  Nodes moved on a phone are saved apart from the desktop layout;
- in the Circles and Geomap views the EOSC Federation logo sits above the drawing
  instead of over it;
- the List shows each Node as a card, with its logo across the full width and the
  figures, labelled, in two columns below;
- in a Node's pop-up and in the Node Information Explorer the logo stands alone on top and
  the text about the Node follows below it;
- a finger never moves a Node: tap a Node to open its catalogue status, spread two
  fingers to zoom the page in; the Nodes stay in place while zooming.
- a pop-up opened while the page is zoomed in is shown at normal size in the
  visible area, so it stays readable.

Computer browsers keep the existing layout (hover, click and drag).

## Status rules

A catalogue is classified as follows, worst first:

| Status | Meaning |
|---|---|
| fail | the endpoint did not answer as expected (timeout, HTTP error, wrong content) |
| warn | it answered, but a configuration check failed or the probe made an observation (e.g. the OAI-PMH baseURL differs from the endpoint queried) |
| pass | it answered, all checks passed, nothing observed |
| none | (Node only) no catalogue of the Node is in the suite |

Registered catalogues that the suite does not test are listed per Node under
"Registered, not tested", with the reason and what the production sheet says.
They do not change the Node status. The "Untested catalogues" chip shows the
Nodes that have any (it combines with the other status chips with OR). On the
map, a dashed outer ring marks them, and the list has an "Untested" column.

A Node takes the worst status among its catalogues. The pop-up shows the reasons
for each catalogue's status, so the evidence stays visible next to the judgement.

## Install and run locally (Ubuntu 24.04 LTS, macOS)

Anyone can download the code, run the test suite and look at the dashboard on
their own computer. No account and no credentials are needed: the build reads
the suites' published results, the same ones the live dashboard shows.

The project is managed with [`uv`](https://docs.astral.sh/uv/), as
eosc-basic-compliance is: no virtualenv to create and no `pip install` to run.
`uv` installs the dependencies from `uv.lock` into `.venv`, so everyone gets
the same versions, and it downloads a suitable Python itself (3.11 or later) if
the system has none.

### Prerequisites

| | Ubuntu 24.04 LTS | macOS (13 Ventura or later) |
|---|---|---|
| git, curl | `sudo apt update && sudo apt install -y git curl` | `xcode-select --install` |
| uv | `curl -LsSf https://astral.sh/uv/install.sh \| sh` | the same, or `brew install uv` |
| Check | `uv --version` | `uv --version` |

After installing `uv`, open a new terminal (or run `source $HOME/.local/bin/env`)
so that `uv` is on the `PATH`.

### Quick start

`Linux-macOS-installer-runner.sh` does everything in one go. It:

1. checks for git and uv;
2. clones this repository into `./eosc-federation-dashboard`, unless it is run
   inside a clone already;
3. installs the dependencies (`uv sync --locked --extra dev`);
4. runs the test suite (`uv run pytest -q`);
5. builds the dashboard into `dist/` (`uv run federation-dashboard build`);
6. serves it at http://localhost:8000/ until you press Ctrl+C.

```bash
curl -fsSLO https://raw.githubusercontent.com/marioreale/eosc-federation-dashboard/main/Linux-macOS-installer-runner.sh
bash Linux-macOS-installer-runner.sh              # install, test, build, serve
bash Linux-macOS-installer-runner.sh --no-serve   # stop after the build
```

Inside a clone, run `./Linux-macOS-installer-runner.sh` from its root folder.
Running it again is safe: it reuses the clone and `.venv`.

### Step by step, without the script

```bash
git clone https://github.com/marioreale/eosc-federation-dashboard.git
cd eosc-federation-dashboard
uv sync --locked --extra dev                       # dependencies, from uv.lock
uv run pytest -q                                   # the test suite, offline
uv run federation-dashboard build --out dist       # the dashboard, into dist/
uv run python -m http.server 8000 --bind 127.0.0.1 -d dist
```

Then open http://localhost:8000/. `dist/dashboard-standalone.html` is the same
dashboard in one file; it opens straight from disk, without the server.

### Configuration

The script reads these environment variables, e.g. `PORT=8080 bash Linux-macOS-installer-runner.sh`:

| Variable | Default | Meaning |
|---|---|---|
| `PORT` | `8000` | port of the local web server (it listens on 127.0.0.1 only) |
| `OUT` | `dist` | build folder |
| `REPO_URL` | this repository | repository to clone |
| `CATALOGUES` | from `config/sources.yaml` | `results.json` of eosc-catalogues-test, as a URL or a local path |
| `COMPLIANCE` | from `config/sources.yaml` | `results.json` of eosc-basic-compliance, as a URL or a local path |

What the dashboard shows is set by the files in `config/` (see
[Data sources](#data-sources)):

- `config/sources.yaml`: where the suites' published results are read. Point
  it, or `CATALOGUES` and `COMPLIANCE` (`--catalogues` and `--compliance` of
  `build`), at a local `results.json` to build from your own run of a suite.
- `config/nodes.yaml`: the Nodes, their type, status and pages.
- `config/untested_catalogues.yaml` and `config/catalogue_reviews.yaml`:
  registered catalogues not tested yet, and maintainer determinations.

The test suite needs no network access. The build needs it, unless both
results files are local paths. To pin another Python, run
`uv python pin 3.12` (or pass `--python 3.12` to `uv sync`).

### Troubleshooting

- "uv not found": install it as shown above, then open a new terminal.
- "The lockfile needs to be updated" (`uv sync --locked` fails after you
  changed `pyproject.toml`): run `uv lock`, then sync again.
- "Address already in use": another program uses the port; try `PORT=8080`.
- The compliance section is missing from the Node Information Explorer: the
  eosc-basic-compliance results could not be read. The build still completes
  without them.

## Usage

```bash
uv sync --locked --extra dev
uv run federation-dashboard build                         # latest public results
uv run federation-dashboard build --catalogues path/to/results.json --out dist
uv run federation-dashboard build --expect-commit <sha>    # wait until the results come from that suite commit
uv run federation-dashboard build --suite compliance --since <ISO time>   # wait for results produced after that time
uv run federation-dashboard check --published <dashboard URL>/data/dashboard.json   # have the results changed?
uv run federation-dashboard plan --published <dashboard URL>/data/dashboard.json    # run the suites now? (scheduler)
uv run pytest -q
```

`uv run python -m federation_dashboard ...` is the same command. The CI jobs
install the package with `pip` instead (`pip install -e .`), which also works.

Outputs in `dist/`:

- `index.html`, `app.js`, `style.css`, `logos/`: the site, which reads `data/dashboard.json`. Serve it with e.g. `uv run python -m http.server -d dist`.
- `data/dashboard.json`: everything the page shows.
- `data/history.json`: the status of each catalogue in every suite run of the last 30 days (UTC times).
- `dashboard-standalone.html`: one self-contained file, with data, styles, script and logos inlined. It opens straight from disk.

The pop-up of a Node can be linked directly with `#node=<id>`, e.g.
`index.html#node=eudat`; its full information pop-up with `#explore=<id>`, and
the pop-up of a suite's results page with `#suite=compliance` or
`#suite=catalogues`.

## CI and publication

`.github/workflows/dashboard.yml` does this:

- It runs the tests on every push and pull request.
- It builds the dashboard on push to `main`, daily at 07:30 CET (08:30 CEST in summer; the cron line is 06:30 UTC), on manual dispatch and after every run of eosc-catalogues-test, then uploads `dist/` as the artifact `eosc-federation-dashboard`. The suite's workflow cannot start this one without a personal access token, so every 15 minutes a `check` job compares the suite's published results with those of the published dashboard (`python -m federation_dashboard check`) and the dashboard is rebuilt only when they differ.
- When a suite run has failed catalogues, eosc-catalogues-test tests them again 1, 2, 6 and 12 hours later. `.github/workflows/follow-retests.yml` looks at its results shortly after each attempt and starts a rebuild only if they have changed. The waits are the wait timers of the environments `follow-retest-1h`, `-2h`, `-6h` and `-12h` (65, 125, 365 and 725 minutes).
- It publishes the same `dist/` to GitHub Pages at
  https://marioreale.github.io/eosc-federation-dashboard/.

The GitLab copy also has an hourly "Suite scheduler" that runs both suites
again about one hour after the previous run while the dashboard shows a failure
(a catalogue FAIL or a landing page ERROR), and otherwise once every 24 hours
(`plan`, `src/federation_dashboard/schedule.py`), and a "CRONMAN" schedule
that runs both suites every day at 08:00 Rome time, eosc-catalogues-test first
(`plan --force`). This copy has no such schedule in its workflows: the suites'
GitHub workflows run on push and on dispatch (workflow_dispatch), which an
external daily job can use in the same order.

## Layout

```
Linux-macOS-installer-runner.sh   install (uv), test, build and serve locally (Ubuntu 24.04, macOS)
pyproject.toml, uv.lock           package, dependencies, locked versions
config/nodes.yaml, sources.yaml   Nodes and sources
config/europe_map.json            the map of the Geomap view
src/federation_dashboard/         config, sources (fetch + SHA-256), catalogues (status rules), build, geomap,
                                  schedule (when the GitLab scheduler runs the suites)
web/                              index.html, app.js, style.css, logos
tests/                            unit tests with a small fixture results.json
```
