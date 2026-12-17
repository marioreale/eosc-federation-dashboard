# EOSC Federation Dashboard

Live dashboard: **https://marioreale.github.io/eosc-federation-dashboard/**

All 28 EOSC Nodes on one page, in three views:

- **Map** (opens first): one vertical slice per Node type, from left to right
  Infrastructure (the EU Node), e-Infrastructure, Thematic and National, with
  the Nodes in alphabetical order inside each slice;
- **Circles**: the EU Node at the centre, then rings for the e-Infrastructure,
  Thematic and National Nodes;
- **List**: one row per Node.

Each Node is coloured by the status of its catalogues. Clicking a
Node opens a pop-up with:

- its catalogues and what each one returned;
- the number of services listed;
- its data providers and hosting repositories.

Two buttons in the header, "Node Landing Page results" and "Catalogue
results", each open a pop-up with a link to the results page of a test suite:
[eosc-basic-compliance](https://marioreale.github.io/eosc-basic-compliance/)
and [eosc-catalogues-test](https://marioreale.github.io/eosc-catalogues-test/),
with the run the dashboard shows.

The Node information pop-up box is in the Map view, as the lower part of the
Infrastructure slice, and in the bottom left corner of the Circles view: drag a
Node onto it to open everything the dashboard
knows about that Node (its Landing Page compliance and its catalogues); the
Node then goes back where it was.

In the Map and Circles views you can drag a Node to move it, or move the
selected Node with the arrow keys. Your browser keeps the layout of each view
until you press its "Reset layout".

On the Map and in the Circles, each Node box shows the Node's logo without the
part common to all of them ("EOSC Node |"): the images in `web/logos-short/`,
made from those in `web/logos/` by `scripts/crop_logos.py` (run it with
`uv run --with pillow python scripts/crop_logos.py` after adding or changing a
logo). The script cuts at the logo's vertical separator, keeps only the Node's
name (not the subtitle under it, e.g. "Health & Food") and scales each crop
so that all names come out in the same type size. Long names (e.g. "Scholarly
Commons", "North Macedonia") are set on two lines. On the Map and Circles all
the Node boxes but the European Commission's have the same size: a name wider
than the box (e.g. METROFOOD-RI, a single word) is drawn smaller.

In every view, the names of Nodes in production are written in black and those
still in enrolment in EOSC pink (on the Map and in the Circles, the logo is
drawn in pink). This comes from the "Node Status" column of the
Overview tab of the Production Checklist for EOSC Nodes spreadsheet, copied
into `production_status` in `config/nodes.yaml`.

Version 0.1 uses one source, the results of
[eosc-catalogues-test](https://github.com/marioreale/eosc-catalogues-test). The
structure allows further suites (landing-page compliance, AAI proxy) to be added
as more sources and more sections of the pop-up.

## Data sources

| Source | Where | Used for |
|---|---|---|
| `config/nodes.yaml` | this repository | the 28 Nodes: id, name, family (ring), eosc.eu page, Landing Page (row 20 of each Node tab of the Production tracking spreadsheet) |
| `config/untested_catalogues.yaml` | this repository | catalogues a Node has registered that eosc-catalogues-test does not test yet (none at the moment) |
| `config/catalogue_reviews.yaml` | this repository | maintainer determinations on catalogue outcomes: the status shown for a catalogue on which the suite only made observations (the observations stay listed, the suite's own status is shown beside it) |
| eosc-catalogues-test `results/results.json` | `config/sources.yaml` | catalogues per Node, endpoint answers, checks, services, data providers, hosting repositories |

Each build stores a copy of every source under `dist/data/sources/`, with its
SHA-256, so any figure on the page can be traced back to the suite run it came from.
The page also shows the run date, the commit and a link to the CI run.

Node ids match the catalogue suite's node ids. If a catalogue's node is missing
from `config/nodes.yaml`, the build lists it under `unmatched_nodes` in
`dashboard.json` and does not drop it silently.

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

## Usage

```bash
pip install -e ".[dev]"
python -m federation_dashboard build                         # latest public results
python -m federation_dashboard build --catalogues path/to/results.json --out dist
python -m federation_dashboard build --expect-commit <sha>    # wait until the results come from that suite commit
python -m federation_dashboard check --published <dashboard URL>/data/dashboard.json   # have the results changed?
pytest -q
```

Outputs in `dist/`:

- `index.html`, `app.js`, `style.css`, `logos/`: the site, which reads `data/dashboard.json`. Serve it with e.g. `python -m http.server -d dist`.
- `data/dashboard.json`: everything the page shows.
- `dashboard-standalone.html`: one self-contained file, with data, styles, script and logos inlined. It opens straight from disk.

The pop-up of a Node can be linked directly with `#node=<id>`, e.g.
`index.html#node=eudat`; its full information pop-up with `#explore=<id>`, and
the pop-up of a suite's results page with `#suite=compliance` or
`#suite=catalogues`.

## CI and publication

`.github/workflows/dashboard.yml` does three things:

- It runs the tests on every push and pull request.
- It builds the dashboard on push to `main`, daily at 07:30 CET (08:30 CEST in summer; the cron line is 06:30 UTC), on manual dispatch and after every run of eosc-catalogues-test, then uploads `dist/` as the artifact `eosc-federation-dashboard`. The suite's workflow cannot start this one without a personal access token, so every 15 minutes a `check` job compares the suite's published results with those of the published dashboard (`python -m federation_dashboard check`) and the dashboard is rebuilt only when they differ.
- It publishes the same `dist/` to GitHub Pages at
  https://marioreale.github.io/eosc-federation-dashboard/.

## Layout

```
config/nodes.yaml, sources.yaml   Nodes and sources
src/federation_dashboard/         config, sources (fetch + SHA-256), catalogues (status rules), build
web/                              index.html, app.js, style.css, logos
tests/                            unit tests with a small fixture results.json
```
