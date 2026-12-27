// Renders data/dashboard.json (written by `python -m federation_dashboard build`).
// The standalone page sets window.DASHBOARD_DATA and window.EMBEDDED_LOGOS instead.
(function () {
  const STATUS = {
    pass: { label: 'All checks passed', color: '#1fb3bf' },
    warn: { label: 'Answers, with remarks', color: '#ff5b7f' },
    fail: { label: 'Endpoint failing', color: '#ee2a2a' },
    none: { label: 'No catalogue tested', color: '#6b5f66' },
  };
  const TYPE = {
    'service-catalogue': { cls: 'svc', label: 'Service Catalogue' },
    'research-product-catalogue': { cls: 'rpc', label: 'Research Product Catalogue' },
  };
  // Rings, as in the EOSC Node Explorer: Infrastructure at the centre, then
  // e-Infrastructure, Thematic and National.
  const RINGS = { infra: 0, einfra: 185, thematic: 330, national: 480 };
  const SIZE = 1100, C = SIZE / 2, R = 30, R_HUB = 42;
  const CIRCLES_LEFT = 280; // margin left of the circles, in the Circles view, holding the Node Information Explorer
  // The central Node (European Commission) has a blue outline, whatever its catalogue status.
  const HUB_BLUE = '#003399';

  const $ = (s, el = document) => el.querySelector(s);
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  // Every date and time is shown in Rome time: CET, or CEST in summer.
  // The data keeps UTC ISO 8601 timestamps; only the display is converted.
  const romeTime = (iso, style = 'medium') => {
    const d = new Date(iso);
    if (!iso || isNaN(d)) return iso || 'unknown';
    const txt = d.toLocaleString('en-GB', { dateStyle: style, timeStyle: 'short', timeZone: 'Europe/Rome' }).replace(' at ', ', ');
    const h = Number(d.toLocaleString('en-GB', { hour: '2-digit', hourCycle: 'h23', timeZone: 'Europe/Rome' }));
    return `${txt} ${(h - d.getUTCHours() + 24) % 24 === 2 ? 'CEST' : 'CET'}`;
  };
  // A calendar date (YYYY-MM-DD, no time) as written for people: 17 Dec 2026.
  const romeDate = (ymd) => {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(ymd || '');
    return m ? new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], 12)).toLocaleDateString('en-GB', { dateStyle: 'medium', timeZone: 'Europe/Rome' }) : (ymd || '');
  };
  const fmt = (n) => (n === null || n === undefined ? '–' : Number(n).toLocaleString('en-GB'));
  const initials = (name) => name.split(/[\s-]+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase();
  // Split a name into lines of about `max` characters, on spaces.
  const wrap = (s, max) => s.split(' ').reduce((out, word) => {
    const last = out[out.length - 1];
    if (last && `${last} ${word}`.length <= max) out[out.length - 1] = `${last} ${word}`;
    else out.push(word);
    return out;
  }, []);
  const logoSrc = (n) => (n.logo ? (window.EMBEDDED_LOGOS || {})[n.logo] || n.logo : null);
  // The picture of a Node's name in its box, on the Map and in the Circles:
  // slightly heavier than in its logo, to be easier to read (names-bold), or
  // the cropped logo when there is none (logos-short).
  const nameImage = (n) => n.name_bold || n.logo_short;
  const nameSrc = (n) => { const { src } = nameImage(n); return (window.EMBEDDED_LOGOS || {})[src] || src; };
  // Node logos on the Map and Circles: viewBox units per pixel of logos-short
  // (the word "Node" of the original logo would be 40 px, so 16 units). All the
  // Node boxes but the European Commission's have the same size: a logo wider
  // than LOGO_W is scaled down to fit (long names come on two lines, see
  // scripts/crop_logos.py), and the box height fits the tallest logo.
  const LOGO_SCALE = 0.4;
  const LOGO_SCALE_2 = 0.36; // names on two lines, slightly smaller so their boxes are less tall
  const LOGO_W = 100;
  const VIEW_SCALE = { map: 1, circles: 1.1, geomap: 0.82 }; // logos and boxes a little larger in the Circles view, smaller on the Geomap
  const LOGO_MAX_W_INFRA = { map: 166, circles: 200, geomap: 100 };
  const logoSize = (n, view) => {
    const L = nameImage(n);
    const k = Math.min((twoLines(n) ? LOGO_SCALE_2 : LOGO_SCALE) * VIEW_SCALE[view], (n.family === 'infra' ? LOGO_MAX_W_INFRA[view] : LOGO_W * VIEW_SCALE[view]) / L.w);
    return { lw: L.w * k, lh: L.h * k };
  };
  // The common "EOSC Node |" part of the names, cropped off the logos, comes
  // back as a small superscript prefix in the top left corner of every Node box:
  // PREFIX.fs is its type size; a box leaves PREFIX.top above its logo (room for
  // the prefix) and PREFIX.bottom below it, so its content sits PREFIX.dy below
  // the box centre. Boxes come in two heights, for names on one line and on two.
  const PREFIX = { text: 'EOSC Node |', fs: 7.5, top: 11, bottom: 4 };
  PREFIX.dy = (PREFIX.top - PREFIX.bottom) / 2;
  const boxHalfH = (lh) => Math.ceil((PREFIX.top + lh + PREFIX.bottom) / 2);
  const twoLines = (n) => n.logo_short.h > 70; // cropped logos: one line is about 40 px high, two about 100
  const SVGNS = 'http://www.w3.org/2000/svg';
  const STALE_HOURS = 26; // suite results older than this are shown in amber in the header

  const state = { q: '', families: new Set(), statuses: new Set(), untested: false, production: new Set(), view: 'map' }; // the Map view (one slice per Node type) opens first
  let DATA, NODES;

  function load() {
    if (window.DASHBOARD_DATA) return Promise.resolve(window.DASHBOARD_DATA);
    return fetch('data/dashboard.json', { cache: 'no-store' }).then((r) => r.json());
  }

  // The EEN (European Commission) has its own Map slice and Circles centre but
  // counts as an e-Infrastructure Node in the filters and wherever a Node type is
  // written (maintainer determination, 2026-12-21).
  const typeOf = (n) => (n.family === 'infra' ? 'einfra' : n.family);
  const typeLabel = (n) => DATA.families[typeOf(n)];

  function visible(n) {
    if (state.q && !n.name.toLowerCase().includes(state.q) && !n.label.toLowerCase().includes(state.q)) return false;
    if (state.families.size && !state.families.has(typeOf(n))) return false;
    if (state.production.size && !state.production.has(n.production_status || 'production')) return false;
    // Status chips combine with OR; "Untested catalogues" matches Nodes with a
    // registered catalogue the suite does not test, whatever their status.
    if (state.statuses.size || state.untested) {
      const byStatus = state.statuses.has(n.catalogues.status);
      const byUntested = state.untested && n.catalogues.untested.length > 0;
      if (!byStatus && !byUntested) return false;
    }
    return true;
  }

  // ---------- header, totals, filters ---------------------------------------
  function renderHeader() {
    // The title goes back to the start of this page, also in the one-file copy.
    $('.home-link').href = location.pathname;
    const s = DATA.suites.catalogues, t = s.totals, run = s.run;
    // How fresh the results are: one line per suite, in amber when its run is
    // older than STALE_HOURS (the suites normally run at least once a day).
    const fresh = (label, sr, id) => {
      if (!sr) return `<span class="fresh-line">${esc(label)}: results not read in this build</span>`;
      const hours = (Date.now() - new Date(sr.run.generated)) / 3.6e6;
      const old = !(hours <= STALE_HOURS);
      return `<span class="fresh-line${old ? ' stale' : ''}"${old ? ` title="Older than ${STALE_HOURS} hours"` : ''}>` +
        `${old ? '⚠ ' : ''}${esc(label)}: run ${id ? `${esc(id)} ` : ''}of ${esc(romeTime(sr.run.generated))}` +
        (sr.run.run_url ? ` · <a href="${esc(sr.run.run_url)}" target="_blank" rel="noopener">CI run</a>` : '') +
        ` · <a href="${esc(sr.report_url)}" target="_blank" rel="noopener">report</a></span>`;
    };
    const comp = DATA.suites.compliance;
    $('#provenance').innerHTML = fresh('Catalogues', s) + fresh('Landing pages', comp, comp && comp.run.run_id);
    const k = [
      [NODES.length, 'EOSC Nodes', 'nodes'],
      [t.nodes_with_catalogues, 'Nodes with catalogues tested', 'tested-nodes'],
      [t.catalogues, `catalogues tested (${t.service_catalogues} service, ${t.research_product_catalogues} research product)` +
        (t.untested_catalogues ? `; ${t.untested_catalogues} more registered, not tested` : ''), 'catalogues'],
      [t.services, 'services listed', 'services'],
      [t.unique_data_providers, 'unique data providers', 'data-providers'],
      [t.unique_hosting_repositories, 'hosting repositories', 'hosting-repositories'],
      [t.records, 'records in total, from all data providers', 'records'],
    ];
    // Each total opens a pop-up listing the elements it counts.
    // The records box has a second link, to the records of each Node: two buttons
    // cannot be nested, so the first one is stretched over the whole box instead.
    const more = '<span class="kpi-more">Show the list</span>';
    // The Nodes box also says how many are in production and how many in enrolment:
    // two buttons that filter the views, as the Production status chips do.
    const enrolling = NODES.filter((n) => n.production_status === 'acceptance').length;
    const statusBtn = (st, count, label) => `<button type="button" class="${st}" data-production="${st}" aria-pressed="false" title="Show only the Nodes ${label}">` +
      `<strong>${fmt(count)}</strong> ${label}</button>`;
    const nodesBox = ([v, l, key]) => '<div class="kpi kpi-two kpi-by-status"><div class="kpi-nodes">' +
      `<button type="button" class="kpi-main" data-kpi="${key}" title="List them" aria-label="${fmt(v)} ${esc(l)}: show the list"><b>${fmt(v)}</b></button>` +
      `<div class="kpi-status" role="group" aria-label="Show only the Nodes">${statusBtn('production', v - enrolling, 'in Production')}${statusBtn('acceptance', enrolling, 'in Enrolment')}</div></div>` +
      `<span>${esc(l)}</span>${more}</div>`;
    const box = ([v, l, key], cls, link) =>
      `<button type="button" class="${cls}" data-kpi="${key}" title="List them"><b>${fmt(v)}</b><span>${esc(l)}</span>${link}</button>`;
    const perNode = (s.lists && s.lists.records_per_node || []).length > 0;
    $('#kpis').innerHTML = k.map((x) => x[2] === 'nodes' ? nodesBox(x) : x[2] === 'records' && perNode
      ? `<div class="kpi kpi-two">${box(x, 'kpi-main', '')}<div class="kpi-links">${more}` +
        '<button type="button" class="kpi-more kpi-second" data-kpi="records-per-node" title="Records of each Node">Records per Node</button></div></div>'
      : box(x, 'kpi', more)).join('');
    document.querySelectorAll('[data-kpi]').forEach((b) => b.addEventListener('click', () => openList(b.dataset.kpi)));
    renderSuiteButtons();
    $('#foot').innerHTML = `Built ${esc(romeTime(DATA.built))} · dashboard v${esc(DATA.version)} · data from ` +
      `<a href="${esc(s.repository)}" target="_blank" rel="noopener">${esc(s.suite)}</a>` +
      (run.commit ? ` (commit <code>${esc(run.commit.slice(0, 7))}</code>, ${fmt(run.tests.passed)}/${fmt(run.tests.total)} suite tests passed)` : '') +
      ` · source SHA-256 <code>${esc(s.source.sha256.slice(0, 12))}…</code>`;
  }

  // Header buttons: each opens a pop-up with a link to a suite's results page.
  const SUITE_INFO = {
    compliance: {
      label: 'Node Landing Page results',
      title: 'Node Landing Page compliance results',
      what: 'eosc-basic-compliance checks the Landing Page of each EOSC Node against the Node Landing Page points of the Production Checklist for EOSC Nodes, one verdict per point and per Node, with the evidence behind it.',
      run: (s) => `Run ${esc(s.run.run_id)} of ${esc(romeTime(s.run.generated, 'long'))}` +
        (s.run.checklist_version ? `, checklist v${esc(s.run.checklist_version)}` : '') +
        (s.run.nodes ? `, ${fmt(s.run.nodes)} Nodes` : '') + '.',
    },
    catalogues: {
      label: 'Catalogue results',
      title: 'Catalogue test results',
      what: 'eosc-catalogues-test probes the Service Catalogues and Research Product Catalogues of the EOSC Nodes (OAI-PMH endpoints, APIs and B2FIND lookups) and reports what each one returned.',
      run: (s) => `Run of ${esc(romeTime(s.run.generated, 'long'))}` +
        (s.totals ? `: ${fmt(s.totals.catalogues)} catalogues of ${fmt(s.totals.nodes_with_catalogues)} Nodes` : '') +
        (s.run.run_url ? ` (<a href="${esc(s.run.run_url)}" target="_blank" rel="noopener">CI run</a>)` : '') + '.',
    },
  };
  function renderSuiteButtons() {
    const keys = ['compliance', 'catalogues'].filter((k) => DATA.suites[k] && DATA.suites[k].report_url);
    $('#suite-btns').innerHTML = keys.map((k) =>
      `<button type="button" class="suite-btn" data-suite="${k}" title="${esc(DATA.suites[k].suite)}: link to the results page">` +
      `${esc(SUITE_INFO[k].label)}<small>${esc(DATA.suites[k].suite)}</small></button>`).join('');
    document.querySelectorAll('[data-suite]').forEach((b) => b.addEventListener('click', () => openSuite(b.dataset.suite)));
  }
  function openSuite(key) {
    const s = DATA.suites[key], info = SUITE_INFO[key];
    if (!s || !info) return;
    $('#modal-body').innerHTML = `
      <h2 id="m-title">${esc(info.title)}</h2>
      <div class="m-meta">Test suite <b>${esc(s.suite)}</b></div>
      <div class="m-explain"><p>${esc(info.what)}</p><p>${info.run(s)}</p></div>
      <p class="suite-go"><a class="suite-link" href="${esc(s.report_url)}" target="_blank" rel="noopener">Open the ${esc(s.suite)} results page</a></p>
      <p class="suite-url"><code>${esc(s.report_url)}</code></p>
      ${s.repository ? `<p class="m-foot">Source code and documentation: <a href="${esc(s.repository)}" target="_blank" rel="noopener">${esc(s.repository)}</a>.</p>` : ''}`;
    showModal(false);
    $('.modal-box').classList.add('suite');
    history.replaceState(null, '', `#suite=${encodeURIComponent(key)}`);
  }

  function renderFilters() {
    const fam = DATA.families;
    $('#family-chips').innerHTML = Object.keys(fam).filter((f) => f !== 'infra').map((f) =>
      `<button type="button" class="chip" data-family="${f}">${esc(fam[f])} (${NODES.filter((n) => typeOf(n) === f).length})</button>`).join('');
    $('#status-chips').innerHTML = Object.keys(STATUS).map((s) =>
      `<button type="button" class="chip" data-status="${s}"><span class="dot" style="background:${STATUS[s].color}"></span>${esc(STATUS[s].label)} (${NODES.filter((n) => n.catalogues.status === s).length})</button>`).join('') +
      `<button type="button" class="chip" data-untested title="Nodes with a registered catalogue that eosc-catalogues-test does not test yet"><span class="ring"></span>Untested catalogues (${NODES.filter((n) => n.catalogues.untested.length).length})</button>`;
    $('#legend').innerHTML = Object.keys(STATUS).map((s) => `<li><span class="dot" style="background:${STATUS[s].color}"></span>${esc(STATUS[s].label)}</li>`).join('') +
      `<li><span class="outline-swatch" style="border-color:${HUB_BLUE}"></span>Blue outline: EU Node (European Commission)</li>` +
      '<li><span class="name-swatch production">Name</span>Black name: Node in production</li>' +
      '<li><span class="name-swatch acceptance">Name</span>Pink name: Node in enrolment</li>' +
      '<li><span class="ring"></span>Has registered catalogues not tested yet</li><li>Number on a Node: catalogues tested</li><li>Node types: Map slices from left to right: e-Infrastructure (EC), e-Infrastructure, Thematic, National; Circles rings from the centre: European Commission, e-Infrastructure, Thematic, National</li>';
    // Production status, from the Production Checklist for EOSC Nodes; the
    // swatch repeats the colour the Node name has on the map.
    const PROD = { production: 'In Production', acceptance: 'In Enrolment' };
    $('#production-chips').innerHTML = Object.keys(PROD).map((s) =>
      `<button type="button" class="chip" data-production="${s}" aria-pressed="false"><span class="name-swatch ${s}">Name</span>${PROD[s]} (${NODES.filter((n) => (n.production_status || 'production') === s).length})</button>`).join('');
    document.querySelectorAll('[data-production]').forEach((b) => b.addEventListener('click', () => {
      toggle(state.production, b.dataset.production, b);
      // The chip and the button in the Nodes box at the top are always alike.
      document.querySelectorAll('[data-production]').forEach((x) => {
        const on = state.production.has(x.dataset.production);
        x.classList.toggle('on', on);
        x.setAttribute('aria-pressed', on);
      });
    }));
    document.querySelectorAll('[data-family]').forEach((b) => b.addEventListener('click', () => toggle(state.families, b.dataset.family, b)));
    document.querySelectorAll('[data-status]').forEach((b) => b.addEventListener('click', () => toggle(state.statuses, b.dataset.status, b)));
    const u = $('[data-untested]');
    u.addEventListener('click', () => { state.untested = !state.untested; u.classList.toggle('on', state.untested); apply(); });
    $('#q').addEventListener('input', (e) => { state.q = e.target.value.trim().toLowerCase(); apply(); });
    document.querySelectorAll('[data-view]').forEach((b) => b.addEventListener('click', () => {
      state.view = b.dataset.view;
      document.querySelectorAll('[data-view]').forEach((x) => x.classList.toggle('on', x === b));
      ['map', 'circles', 'geomap', 'list'].forEach((v) => { $(`#${v}-view`).hidden = state.view !== v; });
    }));
  }

  function toggle(set, v, btn) {
    set.has(v) ? set.delete(v) : set.add(v);
    btn.classList.toggle('on', set.has(v));
    apply();
  }

  function apply() {
    let shown = 0;
    NODES.forEach((n) => {
      const v = visible(n);
      shown += v;
      document.querySelectorAll(`.node[data-node="${n.id}"], .geo-pin[data-node="${n.id}"]`).forEach((g) => g.classList.toggle('dim', !v));
      const tr = document.getElementById(`row-${n.id}`);
      if (tr) tr.hidden = !v;
    });
    $('#count').innerHTML = `<b>${shown}</b> of ${NODES.length} nodes`;
  }

  // ---------- the three graph views -------------------------------------------
  // Map: one vertical slice per Node type, Infrastructure on the left, then
  // e-Infrastructure, Thematic and National. Circles: concentric rings, as in
  // the EOSC Node Explorer. Geomap: a map of Europe. All draw the same Node
  // boxes, which viewers can drag; each view keeps its own layout.
  const FAMILIES = Object.keys(RINGS);
  // Columns of Nodes inside each slice, so that no slice grows much taller than the others.
  const SLICE_COLS = { infra: 1, einfra: 1, thematic: 2, national: 3 };
  // Relative slice widths: the one-column slices are a little wider, so their titles fit.
  const SLICE_W = { infra: 1.3, einfra: 1.3, thematic: 2, national: 3 };
  const FLAT = { W: 1200, TOP: 78, ROW: 96, GAP: 10, PAD: 10, BOX_GAP: 50 }; // BOX_GAP: EEN band to the Node Information Explorer, about 1 cm more than GAP on screen
  // Phones (narrow screens): the Map comes in two blocks, one above the other,
  // Infrastructure, e-Infrastructure and Thematic on top and National under
  // them, in a narrower drawing, so the Node boxes and logos come out about
  // twice as large. The Circles view drops its left margin (no Node Information Explorer) for
  // the same reason. Fingers do not move Nodes: a tap opens the Node, and two
  // fingers zoom the page as usual.
  const PHONE = window.matchMedia('(max-width: 700px)');
  const PHONE_MAP = { W: 700, BLOCKS: [['infra', 'einfra', 'thematic'], ['national']], SLICE_W: { infra: 1.4, einfra: 1.2, thematic: 2.1, national: 3 } };

  function circlePositions() {
    const pos = {};
    FAMILIES.forEach((fam) => {
      const ring = NODES.filter((n) => n.family === fam);
      const offset = Math.PI / ring.length; // half a step, so no Node sits under the ring label at the top
      ring.forEach((n, i) => {
        const a = -Math.PI / 2 + offset + (i / ring.length) * Math.PI * 2;
        pos[n.id] = RINGS[fam] === 0 ? { x: C, y: C } : { x: C + RINGS[fam] * Math.cos(a), y: C + RINGS[fam] * Math.sin(a) };
      });
    });
    return pos;
  }

  // Slice geometry: x, y, width, height and the column width inside it, for
  // each Node type. One block of slices side by side on computers; on phones
  // two blocks, one above the other (PHONE_MAP).
  const flatW = () => (PHONE.matches ? PHONE_MAP.W : FLAT.W);
  function flatRows(fams = FAMILIES) {
    return Math.max(...fams.map((f) => Math.ceil(NODES.filter((n) => n.family === f).length / SLICE_COLS[f])));
  }
  function slices() {
    const blocks = PHONE.matches ? PHONE_MAP.BLOCKS : [FAMILIES];
    const sw = PHONE.matches ? PHONE_MAP.SLICE_W : SLICE_W;
    const out = {};
    let y = 0;
    blocks.forEach((fams) => {
      const units = fams.reduce((t, f) => t + sw[f], 0);
      const unit = (flatW() - FLAT.GAP * (fams.length - 1)) / units;
      const h = FLAT.TOP + FLAT.ROW * flatRows(fams) + FLAT.PAD;
      let x = 0;
      fams.forEach((f) => {
        const w = unit * sw[f];
        out[f] = { x, y, w, h, colW: w / SLICE_COLS[f] };
        x += w + FLAT.GAP;
      });
      y += h + FLAT.GAP;
    });
    return out;
  }

  function flatPositions() {
    const pos = {}, sl = slices();
    FAMILIES.forEach((f) => {
      // Alphabetical, left to right and then down.
      const nodes = NODES.filter((n) => n.family === f).sort((a, b) => (a.map_name || a.name).localeCompare(b.map_name || b.name));
      const s = sl[f], k = SLICE_COLS[f];
      nodes.forEach((n, i) => {
        pos[n.id] = { x: s.x + s.colW * (i % k) + s.colW / 2, y: s.y + FLAT.TOP + FLAT.ROW * Math.floor(i / k) + FLAT.ROW / 2 };
      });
    });
    return pos;
  }

  // Geomap: every Node where its country, or the headquarters of its lead
  // organisation, is (n.geo, from the build). Where there is no room, its box is
  // set aside (n.geo.shift, from config/nodes.yaml), and boxes that still overlap
  // are pushed apart; a line then joins each box to its place.
  const GEO = { LEFT: 250, SEA: 122, GAP: 13, NATIONAL: 0.25, PULL: 0.03, STEPS: 400 };
  function geoPositions() {
    const size = boxSizes('geomap'), V = VIEWS.geomap.size();
    const B = NODES.map((n) => ({ n, x: n.geo.x + n.geo.shift[0], y: n.geo.y + n.geo.shift[1], ...size(n), m: n.family === 'national' ? GEO.NATIONAL : 1 }));
    for (let step = 0; step < GEO.STEPS; step += 1) {
      // The pull back to the right place fades out, so the last steps only separate.
      const pull = GEO.PULL * Math.max(0, 1 - step / (GEO.STEPS * 0.8));
      B.forEach(({ n, ...b }, i) => { B[i].x += (n.geo.x + n.geo.shift[0] - b.x) * pull; B[i].y += (n.geo.y + n.geo.shift[1] - b.y) * pull; });
      B.forEach((a, i) => B.slice(i + 1).forEach((b) => {
        const dx = b.x - a.x, dy = b.y - a.y;
        const ox = a.w + b.w + GEO.GAP - Math.abs(dx), oy = a.h + b.h + GEO.GAP - Math.abs(dy);
        if (ox <= 0 || oy <= 0) return;
        const t = a.m + b.m, alongX = ox < oy, o = (alongX ? ox : oy) * 0.5, s = (alongX ? dx : dy) < 0 ? -1 : 1, k = alongX ? 'x' : 'y';
        a[k] -= s * o * (a.m / t);
        b[k] += s * o * (b.m / t);
      }));
      B.forEach((b) => {
        b.x = Math.min(Math.max(b.x, V.x0 + b.w + 8), V.x0 + V.w - b.w - 14);
        b.y = Math.min(Math.max(b.y, b.h + 14), V.h - b.h - 8);
      });
    }
    return Object.fromEntries(B.map((b) => [b.n.id, { x: b.x, y: b.y }]));
  }

  const VIEWS = {
    map: {
      svg: '#map', key: 'eosc-federation-dashboard:flat-layout', pos: flatPositions,
      size: () => ({ w: flatW(), h: Math.max(...Object.values(slices()).map((s) => s.y + s.h)) }),
      background(svg, size) {
        const sl = slices();
        FAMILIES.forEach((f) => {
          const s = sl[f];
          // The Infrastructure slice holds one Node (the EEN): its band stops
          // under it, and the Node Information Explorer fills the rest (not
          // on phones, where fingers do not drag Nodes).
          const h = f === 'infra' && !PHONE.matches ? FLAT.TOP + FLAT.ROW + FLAT.PAD : s.h;
          el('rect', { x: s.x, y: s.y, width: s.w, height: h, class: `band band-${f}` }, svg);
          if (f === 'infra' && !PHONE.matches) explorerBox('map', svg, s.x, h + FLAT.BOX_GAP, s.w, size.h - h - FLAT.BOX_GAP);
          const n = NODES.filter((x) => x.family === f).length;
          const t = el('text', { x: s.x + s.w / 2, y: s.y + 34, class: 'ring-label slice-label', 'text-anchor': 'middle' }, svg);
          // The slice of the EEN: an e-Infrastructure Node of the European Commission.
          t.textContent = f === 'infra' ? 'E-Infrastructure (EC)' : DATA.families[f];
          // Shrink a title wider than its slice (the long one of the EEN), keeping
          // a margin on both sides; while the view is hidden, estimate the width.
          const room = s.w - 16, len = t.getComputedTextLength() || t.textContent.length * 15 * 0.78;
          if (len > room) t.style.fontSize = `${Math.floor(15 * room / len * 10) / 10}px`;
          const c = el('text', { x: s.x + s.w / 2, y: s.y + 56, class: 'slice-count', 'text-anchor': 'middle' }, svg);
          c.textContent = `${n} Node${n === 1 ? '' : 's'}`;
        });
      },
    },
    circles: {
      svg: '#circles', key: 'eosc-federation-dashboard:map-layout', pos: circlePositions, // the key of the former Map view, so saved layouts stay
      // A margin on the left for the Node Information Explorer (on phones only a narrow one on each side).
      size: () => (PHONE.matches ? { x0: -30, w: SIZE + 60, h: SIZE + 20 } : { x0: -CIRCLES_LEFT, w: SIZE + CIRCLES_LEFT, h: SIZE + 20 }),
      background(svg, size) {
        // Concentric bands behind the rings, from the outer National band to the
        // European Commission at the centre: Lively Green, darker towards the edge.
        // Each band edge sits halfway between two rings.
        const ringR = [RINGS.einfra, RINGS.thematic, RINGS.national];
        const edges = { national: C - 5, thematic: (ringR[1] + ringR[2]) / 2, einfra: (ringR[0] + ringR[1]) / 2, infra: 115 };
        Object.entries(edges).forEach(([fam, r]) => el('circle', { cx: C, cy: C, r, class: `band band-${fam}` }, svg));
        Object.entries(RINGS).forEach(([fam, r]) => {
          if (!r) return;
          el('circle', { cx: C, cy: C, r, class: 'ring-guide' }, svg);
          // Each title sits in its band, above the top Nodes of its ring.
          const dy = { einfra: 2, thematic: -28, national: -34 }[fam];
          const t = el('text', { x: C, y: C - r + dy, class: 'ring-label', 'text-anchor': 'middle' }, svg);
          t.textContent = DATA.families[fam];
        });
        // The Node Information Explorer in the bottom left corner, in the
        // margin left of the circles.
        const bw = CIRCLES_LEFT - 30, bh = 250;
        if (!PHONE.matches) explorerBox('circles', svg, size.x0 + 6, size.h - bh - 6, bw, bh);
      },
    },
  };

  VIEWS.geomap = {
    svg: '#geomap', key: 'eosc-federation-dashboard:geomap-layout', pos: geoPositions,
    // The Atlantic on the left, with some more sea (GEO.SEA) so that Portugal and
    // Spain stay in view, holds the Node Information Explorer; phones do without both.
    size: () => { const { w, h } = DATA.europe, x0 = PHONE.matches ? GEO.LEFT : -GEO.SEA; return { x0, w: w - x0, h }; },
    background(svg, size) {
      const home = new Set(NODES.map((n) => n.country).filter(Boolean));
      const clip = el('clipPath', { id: 'geomap-frame' }, $('defs', svg));
      el('rect', { x: size.x0, y: 0, width: size.w, height: size.h }, clip);
      const frame = el('g', { class: 'geo-frame', 'clip-path': 'url(#geomap-frame)' }, svg);
      const land = el('g', { class: 'geo-land' }, frame);
      DATA.europe.countries.forEach((c) => { el('title', {}, el('path', { d: c.d, class: home.has(c.id) ? 'geo-country with-node' : 'geo-country' }, land)).textContent = c.name; });
      // The Node Information Explorer stays in its corner, over the map, while the map is zoomed.
      if (!PHONE.matches) explorerBox('geomap', svg, size.x0 + 6, size.h - 256, GEO.LEFT, 250);
      Object.assign(ZOOM, { k: 1, x: 0, y: 0, place: {} });
      showZoom();
    },
    layer: (svg) => $('.geo-frame', svg),
    // A dot at the place of each Node and a line from there to its box.
    pins(svg, pos) {
      const g = el('g', { class: 'geo-pins' }, $('.geo-frame', svg));
      NODES.forEach((n) => {
        const p = el('g', { class: 'geo-pin', 'data-node': n.id }, g);
        el('line', { x1: n.geo.x, y1: n.geo.y, x2: pos[n.id].x, y2: pos[n.id].y }, p);
        el('circle', { cx: n.geo.x, cy: n.geo.y, r: 4.5 }, p);
      });
    },
    // The box of a Node keeps its distance from its place, in its own scale, so
    // the Nodes of a crowded area come apart as the map grows under them.
    scale: () => boxScale(),
    // How far beyond the edges of the whole map a Node may be moved, in its own
    // scale: when zoomed in, a Node in view can be a long way from the corner of
    // the Node Information Explorer. Back at the whole map every Node is inside.
    room: () => Math.min(ZOOM.k - 1, 1) * VIEWS.geomap.w,
    transform(n, p, dx, dy) {
      [dx, dy] = within('geomap', p, dx, dy);
      const s = boxScale(), at = onScreen(n.geo), c = { x: at.x + s * (p.x + dx - n.geo.x), y: at.y + s * (p.y + dy - n.geo.y) };
      const pin = $(`#geomap .geo-pin[data-node="${n.id}"]`);
      if (pin) {
        const l = $('line', pin), d = $('circle', pin);
        l.setAttribute('x1', at.x); l.setAttribute('y1', at.y); l.setAttribute('x2', c.x); l.setAttribute('y2', c.y);
        d.setAttribute('cx', at.x); d.setAttribute('cy', at.y);
      }
      return s === 1 ? `translate(${c.x - p.x} ${c.y - p.y})` : `translate(${c.x} ${c.y}) scale(${s}) translate(${-p.x} ${-p.y})`;
    },
  };

  // ---------- zooming the Geomap ---------------------------------------------
  // With the mouse wheel (towards the pointer), a double click or the buttons;
  // dragging the map moves it. The land is drawn k times larger; the Node boxes
  // grow more slowly. On touch screens two fingers zoom the page, as elsewhere.
  const ZOOM = { k: 1, x: 0, y: 0, MAX: 8, BOX: 0.35, place: {} };
  const boxScale = () => ZOOM.k ** ZOOM.BOX;
  const onScreen = (p) => ({ x: ZOOM.x + ZOOM.k * p.x, y: ZOOM.y + ZOOM.k * p.y });

  function showZoom() {
    const land = $('#geomap .geo-land');
    if (!land) return;
    land.setAttribute('transform', `translate(${ZOOM.x} ${ZOOM.y}) scale(${ZOOM.k})`);
    land.style.setProperty('--zoom', ZOOM.k);
    $('#geomap').classList.toggle('zoomed', ZOOM.k > 1);
    // Greyed out but still focusable, so the keyboard does not lose its place.
    const grey = { in: ZOOM.k >= ZOOM.MAX, out: ZOOM.k <= 1, all: ZOOM.k <= 1 };
    Object.entries(grey).forEach(([b, off]) => $(`[data-zoom="${b}"]`).setAttribute('aria-disabled', off));
    Object.values(ZOOM.place).forEach((f) => f());
  }

  // Zoom to k, keeping the point c of the drawing where it is, and never show
  // anything beyond the edges of the map.
  function zoomTo(k, c, dx = 0, dy = 0) {
    const V = VIEWS.geomap, k1 = Math.min(Math.max(k, 1), ZOOM.MAX), f = k1 / ZOOM.k;
    const x = c.x - (c.x - ZOOM.x) * f + dx, y = c.y - (c.y - ZOOM.y) * f + dy;
    ZOOM.k = k1;
    ZOOM.x = Math.min(Math.max(x, (V.x0 + V.w) * (1 - k1)), V.x0 * (1 - k1));
    ZOOM.y = Math.min(Math.max(y, V.h * (1 - k1)), 0);
    $('#tooltip').hidden = true;
    showZoom();
  }

  function setupZoom() {
    const svg = $('#geomap'), V = VIEWS.geomap;
    const point = (e) => new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.getScreenCTM().inverse());
    const middle = () => ({ x: V.x0 + V.w / 2, y: V.h / 2 });
    let last = 0, scrolled = -1000;
    window.addEventListener('scroll', (e) => { scrolled = e.timeStamp; }, { passive: true });
    svg.addEventListener('wheel', (e) => {
      const px = e.deltaY * (e.deltaMode === 1 ? 33 : e.deltaMode === 2 ? 400 : 1);
      const stuck = px < 0 ? ZOOM.k >= ZOOM.MAX : ZOOM.k <= 1;
      // With the whole map in view, turning the wheel back scrolls the page, but
      // not in the same movement that zoomed out.
      if (!px || (stuck && !e.ctrlKey && e.timeStamp - last > 300)) return;
      // A page scroll that brings the map under the pointer goes on as a scroll.
      if (!e.ctrlKey && e.timeStamp - scrolled < 200 && e.timeStamp - last > 300) return;
      e.preventDefault();
      last = e.timeStamp;
      if (!stuck && !svg.querySelector('.dragging')) zoomTo(ZOOM.k * Math.exp(-Math.min(Math.max(px, -200), 200) * (e.ctrlKey ? 0.01 : 0.002)), point(e));
    }, { passive: false });
    const onMap = (e) => !e.target.closest('.node, .info-box');
    svg.addEventListener('dblclick', (e) => { if (onMap(e)) zoomTo(ZOOM.k * 2, point(e)); });
    document.querySelectorAll('[data-zoom]').forEach((b) => b.addEventListener('click', () => {
      zoomTo({ in: ZOOM.k * 1.6, out: ZOOM.k / 1.6, all: 1 }[b.dataset.zoom], middle());
    }));
    svg.addEventListener('pointerdown', (e) => {
      if (e.pointerType === 'touch' || e.button !== 0 || ZOOM.k <= 1 || !onMap(e)) return;
      let at = point(e);
      const move = (m) => {
        if (m.pointerId !== e.pointerId) return;
        if (!(m.buttons & 1)) { end(); return; }
        const to = point(m);
        zoomTo(ZOOM.k, to, to.x - at.x, to.y - at.y);
        at = to;
      };
      const end = () => {
        svg.classList.remove('panning');
        window.removeEventListener('pointermove', move);
        ['pointerup', 'pointercancel', 'blur'].forEach((t) => window.removeEventListener(t, end));
      };
      svg.classList.add('panning');
      window.addEventListener('pointermove', move);
      ['pointerup', 'pointercancel', 'blur'].forEach((t) => window.addEventListener(t, end));
    });
    // The buttons stand right beside the map where the margin has room for them,
    // otherwise just inside its right edge.
    const buttons = $('.zoom-buttons');
    const beside = () => {
      const m = svg.getScreenCTM(), f = svg.getBoundingClientRect();
      if (!m || !f.width) return; // the view is hidden
      const margin = Math.max(0, f.right - (m.e + m.a * (V.x0 + V.w))), w = buttons.offsetWidth;
      buttons.style.right = `${margin >= w + 12 ? margin - w - 8 : margin + 10}px`;
    };
    new ResizeObserver(beside).observe(svg);
    // A Node reached with the keyboard is brought into view.
    svg.addEventListener('focusin', (e) => {
      const g = e.target.closest('.node');
      if (!g || ZOOM.k <= 1 || !g.matches(':focus-visible')) return;
      const r = $('.disc', g).getBoundingClientRect(), c = point({ clientX: r.x + r.width / 2, clientY: r.y + r.height / 2 });
      const m = 90, D = DROP.geomap;
      if (c.x > V.x0 + m && c.x < V.x0 + V.w - m && c.y > m && c.y < V.h - m && !(D && c.x < D.x + D.w + m && c.y > D.y - m)) return;
      zoomTo(ZOOM.k, c, middle().x - c.x, middle().y - c.y);
    });
  }

  // ---------- Node Information Explorer ---------------------------------
  // A drop target in the Map view (under the EEN) and in the Circles and Geomap
  // views (bottom left corner): dropping a Node there opens the Node Information Explorer
  // pop-up, and the Node goes back where it was.
  const DROP = {};
  function explorerBox(view, svg, x, y, w, h) {
    DROP[view] = { x, y, w, h };
    const g = el('g', { class: 'info-box', id: `${view}-info-box` }, svg);
    el('rect', { x, y, width: w, height: h, class: 'info-box-bg' }, g);
    el('rect', { x: x + 8, y: y + 8, width: w - 16, height: h - 16, class: 'info-box-target' }, g);
    const cx = x + w / 2;
    const t = el('text', { x: cx, y: y + 40, class: 'ring-label slice-label info-box-title', 'text-anchor': 'middle' }, g);
    const lineGap = view === 'map' ? 16 : 20; // the Map title is 20% smaller
    ['Node information', 'explorer'].forEach((s, k) => { el('tspan', { x: cx, dy: k ? lineGap : 0 }, t).textContent = s; });
    const cap = el('text', { x: cx, y: y + 92, class: 'info-box-caption', 'text-anchor': 'middle' }, g);
    wrap('drag and drop a node here to get more information', 22).forEach((s, k) => {
      el('tspan', { x: cx, dy: k ? 17 : 0 }, cap).textContent = s;
    });
    // A Node-shaped dashed outline with an arrow, in the middle of the free space.
    const my = y + 92 + (h - 92) / 2;
    el('rect', { x: cx - 52, y: my - 26, width: 104, height: 52, class: 'info-box-slot' }, g);
    el('path', { d: `M ${cx} ${my - 14} v 22 m -9 -9 l 9 9 l 9 -9`, class: 'info-box-arrow' }, g);
  }
  const inDrop = (view, at) => {
    const D = DROP[view];
    return !!(D && at.x >= D.x && at.x <= D.x + D.w && at.y >= D.y && at.y <= D.y + D.h);
  };

  function el(tag, attrs, parent) {
    const e = document.createElementNS(SVGNS, tag);
    Object.entries(attrs || {}).forEach(([k, v]) => e.setAttribute(k, v));
    if (parent) parent.appendChild(e);
    return e;
  }

  // The half-sizes of the Node boxes in a view: all but the European Commission's
  // have one width, and one height for the names on one line, one for those on two.
  function boxSizes(view) {
    const withLogo = NODES.filter((n) => n.family !== 'infra' && n.logo_short);
    const tallest = (two) => Math.max(0, ...withLogo.filter((n) => twoLines(n) === two).map((n) => logoSize(n, view).lh));
    const w = (LOGO_W * VIEW_SCALE[view]) / 2 + 8, h1 = boxHalfH(tallest(false)), h2 = boxHalfH(tallest(true));
    return (n) => {
      if (n.family !== 'infra' || !n.logo_short) return { w, h: n.logo_short && twoLines(n) ? h2 : h1 };
      const { lw, lh } = logoSize(n, view);
      return { w: Math.ceil(lw / 2) + 8, h: boxHalfH(lh) };
    };
  }

  function renderGraph(view) {
    const V = VIEWS[view], svg = $(V.svg), size = V.size();
    // Drawn again when the screen changes between computer and phone layout.
    svg.replaceChildren();
    delete DROP[view];
    offsets[view] = loadOffsets(view);
    V.x0 = size.x0 || 0; V.w = size.w; V.h = size.h;
    svg.setAttribute('viewBox', `${V.x0} 0 ${size.w} ${size.h}`);
    // Recolours a logo (dark ink on transparent) in EOSC pink: Nodes in enrolment.
    const defs = el('defs', {}, svg);
    const f = el('filter', { id: `${view}-pink`, 'color-interpolation-filters': 'sRGB' }, defs);
    el('feFlood', { 'flood-color': '#ff5b7f' }, f); // --rp-text: EOSC Mild Pink
    el('feComposite', { in2: 'SourceAlpha', operator: 'in' }, f);
    // With a left margin (Circles), the drawing starts at the left edge of the
    // view, so the Node Information Explorer sits in the bottom left corner, under the logo.
    if (V.x0 && view !== 'geomap') svg.setAttribute('preserveAspectRatio', 'xMinYMid meet');
    else svg.removeAttribute('preserveAspectRatio');
    V.background(svg, size);
    const pos = V.pos();
    if (V.pins) V.pins(svg, pos);
    const layer = V.layer ? V.layer(svg) : svg;
    const boxSize = boxSizes(view);
    NODES.forEach((n) => {
      const p = pos[n.id], r = n.family === 'infra' ? R_HUB : R, st = n.catalogues.status;
      const g = el('g', { class: 'node', id: `${view}-node-${n.id}`, 'data-node': n.id, tabindex: 0, role: 'button', 'aria-label': `${n.name}: ${STATUS[st].label}` }, layer);
      // A square-cornered rectangle per Node holding its logo without the
      // common "EOSC Node |" part (logos-short), or its name when there is no logo.
      // Names of Nodes still in enrolment are drawn in EOSC pink, those in production in black.
      const prod = n.production_status === 'acceptance' ? 'acceptance' : 'production';
      let txt, w, h;
      const L = n.logo_short;
      if (L) {
        // All the cropped logos share one type size (scripts/crop_logos.py), so one
        // scale keeps the names alike; a logo wider than the box is scaled down.
        const { lw, lh } = logoSize(n, view);
        txt = el('image', { href: nameSrc(n), x: p.x - lw / 2, y: p.y - lh / 2 + PREFIX.dy, width: lw, height: lh, class: `node-logo ${prod}`, ...(prod === 'acceptance' ? { filter: `url(#${view}-pink)` } : {}) }, g);
        ({ w, h } = boxSize(n));
      } else {
        const lines = wrap(n.map_name || n.name, 13);
        const fs = n.family === 'infra' ? 15 : 13;
        txt = el('text', { x: p.x, y: p.y, class: `initials ${prod}`, style: `font-size:${fs}px` }, g);
        lines.forEach((s, k) => {
          el('tspan', { x: p.x, y: p.y + PREFIX.dy + (k - (lines.length - 1) / 2) * (fs + 2) }, txt).textContent = s;
        });
        // Width from the rendered text, or from a bold-font estimate when the web
        // font is not loaded yet (getBBox would then measure the fallback font,
        // or nothing at all while the view is hidden).
        const est = Math.max(...lines.map((s) => s.length)) * fs * 0.68;
        w = Math.max(n.family === 'infra' ? 70 : 40, Math.ceil(Math.max(txt.getBBox().width, est) / 2) + 12);
        h = boxHalfH(lines.length * (fs + 2) + 4);
      }
      // Slightly rounded corners, with the outer frames following the inner one.
      const corner = (pad) => ({ rx: 2 + pad * 0.6, ry: 2 + pad * 0.6 });
      const box = (pad, cls, extra = {}) => g.insertBefore(el('rect', { x: p.x - w - pad, y: p.y - h - pad, width: 2 * (w + pad), height: 2 * (h + pad), class: cls, ...corner(pad), ...extra }, g), txt);
      if (n.catalogues.untested.length) box(12, 'untested-ring');
      box(5, 'halo', { stroke: n.family === 'infra' ? HUB_BLUE : STATUS[st].color });
      box(0, 'disc');
      el('text', { x: p.x - w + 3, y: p.y - h + 2.5, class: `node-prefix ${prod}`, 'font-size': PREFIX.fs }, g).textContent = PREFIX.text;
      const cats = n.catalogues.catalogues.length;
      if (cats) {
        el('circle', { cx: p.x + w, cy: p.y - h, r: 11, fill: STATUS[st].color }, g);
        el('text', { x: p.x + w, y: p.y - h, 'text-anchor': 'middle', 'dominant-baseline': 'central', 'font-size': 12, 'font-weight': 700, fill: '#040204' }, g).textContent = cats;
      }
      el('title', {}, g).textContent = n.name;
      draggable(view, svg, g, n, p);
      if (view === 'geomap') ZOOM.place[n.id] = () => { const o = offsets.geomap[n.id] || { x: 0, y: 0 }; g.setAttribute('transform', V.transform(n, p, o.x, o.y)); };
      g.addEventListener('click', () => { if (g.dataset.dragged) { delete g.dataset.dragged; return; } openNode(n.id); });
      g.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); openNode(n.id); return; }
        const step = e.shiftKey ? 40 : 10, d = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[e.key];
        if (!d) return;
        e.preventDefault();
        const o = offsets[view][n.id] || { x: 0, y: 0 };
        moveNode(view, g, n, p, o.x + d[0], o.y + d[1]);
        saveOffsets(view);
      });
      g.addEventListener('mousemove', (e) => { if (!g.classList.contains('dragging')) tip(e, n); });
      g.addEventListener('mouseleave', () => { $('#tooltip').hidden = true; });
    });
  }

  // ---------- moving Nodes ---------------------------------------------------
  // Viewers can drag a Node (box, name and logo) to rearrange a view, or move
  // the focused Node with the arrow keys. Each view keeps its layout in this
  // browser (localStorage) until its "Reset layout" is pressed.
  // The phone Map and Geomap have their own layout, so they keep it under their own key.
  const offsets = {};
  const layoutKey = (view) => VIEWS[view].key + (view !== 'circles' && PHONE.matches ? ':phone' : '');
  function loadOffsets(view) {
    try { return JSON.parse(localStorage.getItem(layoutKey(view))) || {}; } catch (e) { return {}; }
  }

  function saveOffsets(view) {
    try { localStorage.setItem(layoutKey(view), JSON.stringify(offsets[view])); } catch (e) { /* storage not available */ }
    // The link always stays in the hint; only outlined while nothing has moved.
    $(`.reset-layout[data-reset="${view}"]`).disabled = !Object.keys(offsets[view]).length;
  }

  // Keep the Node centre inside the view.
  function within(view, p, dx, dy) {
    const V = VIEWS[view], m = 20 - (V.room ? V.room() : 0);
    return [Math.min(Math.max(dx, V.x0 + m - p.x), V.x0 + V.w - m - p.x), Math.min(Math.max(dy, m - p.y), V.h - m - p.y)];
  }

  function moveNode(view, g, n, p, dx, dy) {
    const V = VIEWS[view];
    [dx, dy] = within(view, p, dx, dy);
    if (dx || dy) offsets[view][n.id] = { x: Math.round(dx), y: Math.round(dy) };
    else delete offsets[view][n.id];
    g.setAttribute('transform', V.transform ? V.transform(n, p, dx, dy) : `translate(${dx} ${dy})`);
  }

  // A Node moves only while the left mouse button (or a finger) is held down:
  // the drag starts after the pointer has moved a few pixels with the button
  // pressed, and stops the moment the button is released, wherever that is.
  function draggable(view, svg, g, n, p) {
    const o = offsets[view][n.id];
    if (o) moveNode(view, g, n, p, o.x, o.y);
    let start = null, last = null;
    const point = (e) => new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.getScreenCTM().inverse());
    const home = g.parentNode, scale = VIEWS[view].scale || (() => 1);
    const end = () => {
      if (!start) return;
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', end);
      window.removeEventListener('pointercancel', end);
      window.removeEventListener('blur', end);
      if (g.classList.contains('dragging')) {
        g.classList.remove('dragging');
        if (g.parentNode !== home) home.appendChild(g);
        g.dataset.dragged = '1'; // swallow the click that follows the release
        setTimeout(() => delete g.dataset.dragged, 0);
        const box = $(`#${view}-info-box`);
        if (box) box.classList.remove('armed', 'over');
        if (box && last && inDrop(view, last)) {
          // Dropped on the Node Information Explorer: back to where it was, and explore it.
          moveNode(view, g, n, p, start.from.x, start.from.y);
          saveOffsets(view);
          openExplorer(n.id);
        } else saveOffsets(view);
      }
      start = null;
    };
    const move = (e) => {
      if (!start || e.pointerId !== start.id) return;
      if (!(e.buttons & 1)) { end(); return; } // button no longer pressed
      if (!g.classList.contains('dragging')) {
        if (Math.hypot(e.clientX - start.cx, e.clientY - start.cy) < 5) return; // still a click
        g.classList.add('dragging');
        svg.appendChild(g); // bring the moved Node to the front
        $('#tooltip').hidden = true;
        const box = $(`#${view}-info-box`);
        if (box) box.classList.add('armed');
      }
      e.preventDefault();
      const at = point(e), V = VIEWS[view];
      last = { x: at.x, y: at.y };
      if (scale() !== 1) { // zoomed in: the Node stays inside the edges of the view
        at.x = Math.min(Math.max(at.x, V.x0 + 20), V.x0 + V.w - 20);
        at.y = Math.min(Math.max(at.y, 20), V.h - 20);
      }
      const box = $(`#${view}-info-box`);
      if (box) box.classList.toggle('over', inDrop(view, at));
      moveNode(view, g, n, p, start.from.x + (at.x - start.x) / scale(), start.from.y + (at.y - start.y) / scale());
    };
    g.addEventListener('pointerdown', (e) => {
      // Fingers do not drag: a tap opens the Node, and two fingers zoom the page.
      if (e.pointerType === 'touch') return;
      if (e.button !== 0 || !e.isPrimary) return;
      const at = point(e), cur = offsets[view][n.id] || { x: 0, y: 0 };
      start = { x: at.x, y: at.y, cx: e.clientX, cy: e.clientY, id: e.pointerId, from: { ...cur } };
      last = null;
      // Listen on the window so a release outside the Node still ends the drag.
      window.addEventListener('pointermove', move);
      window.addEventListener('pointerup', end);
      window.addEventListener('pointercancel', end);
      window.addEventListener('blur', end);
    });
  }

  function resetLayout(view) {
    offsets[view] = {};
    saveOffsets(view);
    if (view === 'geomap') { showZoom(); return; } // the lines go back too
    $(VIEWS[view].svg).querySelectorAll('.node').forEach((g) => g.removeAttribute('transform'));
  }

  function tip(e, n) {
    const t = $('#tooltip'), c = n.catalogues;
    t.innerHTML = `<b>${esc(n.name)}</b>${esc(typeLabel(n))} Node, ${n.production_status === 'acceptance' ? 'still in enrolment' : 'in production'}<br>` +
      (state.view === 'geomap' ? `${n.headquarters ? `${esc(n.headquarters.organisation)}, ${esc(n.headquarters.city)}` : esc(n.geo.country)}<br>` : '') +
      `<span class="status ${c.status}">${esc(c.status)}</span> ${esc(STATUS[c.status].label)}<br>` +
      (c.catalogues.length ? `${c.counts.service_catalogues} service · ${c.counts.research_product_catalogues} research product catalogue(s)` : n.resource_hub ? 'Not in the test suite: see the EEN Resource Hub' : 'No catalogue in eosc-catalogues-test') +
      (c.untested.length ? `<br>${c.untested.length} registered catalogue(s) not tested` : '');
    t.hidden = false;
    t.style.left = Math.min(e.clientX + 14, window.innerWidth - 300) + 'px';
    t.style.top = e.clientY + 14 + 'px';
  }

  // ---------- list -----------------------------------------------------------
  function renderList() {
    const rows = [...NODES].sort((a, b) => a.name.localeCompare(b.name));
    $('#node-rows').innerHTML = rows.map((n) => {
      const c = n.catalogues;
      // As on the map: names of Nodes still in enrolment are EOSC pink, those in production black.
      // Name and logo sit in two cells of the same column pair, so every logo
      // starts at the same x whatever the font makes of the longest name.
      const ps = n.production_status === 'acceptance' ? 'acceptance' : 'production';
      return `<tr id="row-${n.id}" tabindex="0" data-node="${n.id}"><td class="name-td"><span class="name-plate ${ps}">${esc(n.name)}</span></td><td class="logo-td">` +
        `${logoSrc(n) ? (n.eosc_page
          ? `<a class="row-logo-link" href="${esc(n.eosc_page)}" target="_blank" rel="noopener" title="${esc(n.name)}: Node page on eosc.eu"><img class="row-logo" src="${esc(logoSrc(n))}" alt="${esc(n.name)} Node page on eosc.eu" loading="lazy"></a>`
          : `<img class="row-logo" src="${esc(logoSrc(n))}" alt="" loading="lazy">`) : ''}</td><td data-label="Type">${esc(typeLabel(n))}</td>` +
        `<td data-label="Production status"><span class="prod ${ps}">${ps === 'acceptance' ? 'Enrolment' : 'Production'}</span></td>` +
        `<td data-label="Catalogues">${c.catalogues.length || '–'}</td><td data-label="Services">${c.counts.services || '–'}</td><td data-label="Data providers">${c.counts.data_providers || '–'}</td>` +
        `<td data-label="Untested">${c.untested.length ? `<span class="status untested">${c.untested.length}</span>` : '–'}</td>` +
        `<td data-label="Status"><span class="status ${c.status}">${esc(c.status)}</span></td></tr>`;
    }).join('');
    document.querySelectorAll('#node-rows tr').forEach((tr) => {
      tr.addEventListener('click', (e) => { if (!e.target.closest('a')) openNode(tr.dataset.node); });
      tr.addEventListener('keydown', (e) => { if ((e.key === 'Enter' || e.key === ' ') && e.target === tr) { e.preventDefault(); openNode(tr.dataset.node); } });
    });
  }

  // ---------- pop-up -----------------------------------------------------------
  function catalogueCard(c) {
    const t = TYPE[c.type] || { cls: '', label: c.type };
    const facts = [
      ['HTTP status', c.http_status ?? '–'],
      ['Response time', c.seconds != null ? `${c.seconds} s` : '–'],
      ['Configuration checks', `${c.checks_passed}/${c.checks_total} passed`],
      ['Endpoint answer', c.probe_summary || '–'],
    ];
    let list = '';
    if (c.services) {
      facts.push(['Services listed', `${fmt(c.services.listed)}${c.services.declared != null ? ` of ${fmt(c.services.declared)} declared` : ''}`]);
      if (c.services.items.length) {
        list = `<details><summary>List all ${c.services.items.length} services</summary><ul>` +
          c.services.items.map((s) => `<li>${s.webpage ? `<a href="${esc(s.webpage)}" target="_blank" rel="noopener">${esc(s.name)}</a>` : esc(s.name)}` +
            (s.domains && s.domains.length ? ` <span class="notes">– ${esc(s.domains.join(', '))}</span>` : '') + '</li>').join('') + '</ul></details>';
      }
    }
    if (c.research) {
      const r = c.research;
      facts.push(['Repository name', r.repository_name || '–'], ['Earliest datestamp', r.earliest_datestamp || '–'],
        ['Data providers', fmt(r.data_providers)], ['Hosting repositories', fmt(r.hosting_repositories)]);
      if (r.records_read) facts.push(['Records read', fmt(r.records_read)]);
      if (r.providers && r.providers.length) {
        list = `<details><summary>List all ${r.providers.length} data providers</summary><ul>` +
          r.providers.map((p) => `<li>${p.url ? `<a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.name)}</a>` : esc(p.name)}` +
            (p.records != null ? ` <span class="notes">– ${fmt(p.records)} records</span>` : '') + '</li>').join('') + '</ul></details>';
      }
    }
    const notes = (c.research && c.research.notes) || [];
    return `<section class="cat">
      <div class="cat-head"><h3>${esc(c.name)}</h3><span class="type ${t.cls}">${esc(t.label)}</span><span class="status ${c.status}">${esc(c.status)}</span>${c.review ? `<span class="rev-mark" title="Maintainer determination; automated status ${esc(c.review.automated_status)}">✎</span>` : ''}</div>
      <div class="endpoint">${esc(c.protocol)} · <a href="${esc(c.endpoint)}" target="_blank" rel="noopener">${esc(c.endpoint)}</a></div>
      <dl class="facts">${facts.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>
      ${c.retest ? `<p class="notes">Tested again ${esc(romeTime(c.retest.at))}. In the full run: ${esc(c.retest.full_run.summary)}.</p>` : ''}
      ${historyRow(c)}
      ${c.review ? `<div class="rev-box"><b>✎ Maintainer determination</b> of ${esc(romeDate(c.review.date))}: ${esc(c.status)} (automated: ${esc(c.review.automated_status)}).${c.review.note ? ` ${esc(c.review.note)}` : ''}</div>` : ''}
      ${c.reasons.length ? `<ul class="reasons ${c.status === 'fail' ? 'fail' : c.status === 'pass' ? 'obs' : ''}">${c.reasons.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}
      ${notes.length ? `<p class="notes">Notes: ${notes.map(esc).join(' · ')}</p>` : ''}
      ${list}
    </section>`;
  }

  // Catalogue history (data/history.json): share of the suite runs of the last
  // days in which the catalogue did not fail, and one square per recent run.
  function historyRow(c) {
    const h = c.history;
    if (!h || !h.runs) return '';
    const days = (DATA.suites.catalogues.history || {}).days || 30;
    const squares = h.recent.map((r) => `<i class="${esc(r.status)}" title="${esc(romeTime(r.generated))}: ${esc(r.status)}" aria-hidden="true"></i>`).join('');
    const tally = ['pass', 'warn', 'fail'].map((s) => [s, h.recent.filter((r) => r.status === s).length]).filter(([, k]) => k).map(([s, k]) => `${k} ${s}`).join(', ');
    return `<div class="hist"><span>Last ${days} days: <b>${h.pct}%</b> of ${h.runs} run${h.runs === 1 ? '' : 's'} without FAIL` +
      `${h.last_down ? ` · last FAIL ${esc(romeTime(h.last_down))}` : ' · no FAIL'}</span>` +
      `<span class="hist-strip" role="img" aria-label="Last ${h.recent.length} runs: ${esc(tally)}">${squares}</span></div>`;
  }

  function untestedCard(u) {
    const t = TYPE[u.type] || { cls: '', label: u.type };
    return `<section class="cat untested">
      <div class="cat-head"><h3>${esc(u.name)}</h3><span class="type ${t.cls}">${esc(t.label)}</span><span class="status untested">not tested</span></div>
      <div class="endpoint"><a href="${esc(u.endpoint)}" target="_blank" rel="noopener">${esc(u.endpoint)}</a></div>
      <p class="notes">Why not tested: ${esc(u.reason)}</p>
      ${u.source ? `<p class="notes">Source: ${esc(u.source)}</p>` : ''}
    </section>`;
  }

  function openNode(id) {
    const n = NODES.find((x) => x.id === id);
    if (!n) return;
    const c = n.catalogues, src = logoSrc(n), s = DATA.suites.catalogues;
    const counts = [
      [c.counts.service_catalogues, 'Service Catalogues'],
      [c.counts.research_product_catalogues, 'Research Product Catalogues'],
      [c.counts.services, 'services listed'],
      [c.counts.data_providers, 'data providers'],
      [c.counts.hosting_repositories, 'hosting repositories'],
    ];
    if (c.untested.length) counts.push([c.untested.length, 'registered, not tested']);
    const untested = c.untested.length
      ? `<h3 class="untested-head">Registered, not tested (${c.untested.length})</h3>${c.untested.map(untestedCard).join('')}` : '';
    $('#modal-body').innerHTML = `
      <div class="m-head">
        ${src ? `<img class="m-logo" src="${esc(src)}" alt="${esc(n.name)} logo">` : `<div class="m-initials">${esc(n.map_name || initials(n.name))}</div>`}
        <div>
          <h2 id="m-title">${esc(n.name)}</h2>
          <div class="m-meta">${esc(typeLabel(n))} Node · catalogues: <span class="status ${c.status}">${esc(c.status)}</span> ${esc(STATUS[c.status].label)}</div>
          <div class="m-links">
            ${n.eosc_page ? `<a href="${esc(n.eosc_page)}" target="_blank" rel="noopener">Node page on eosc.eu</a>` : ''}
            ${n.landing_page ? `<a href="${esc(n.landing_page)}" target="_blank" rel="noopener">Node Landing Page</a>` : '<span class="notes">No landing page in the tracking spreadsheet</span>'}
            ${n.resource_hub ? `<a href="${esc(n.resource_hub)}" target="_blank" rel="noopener">EEN Resource Hub</a>` : ''}
            <button type="button" class="link-btn" data-explore="${esc(n.id)}">Open in the Node Information Explorer</button>
          </div>
        </div>
      </div>
      ${c.catalogues.length ? `<div class="m-counts">${counts.map(([v, l]) => `<div><b>${fmt(v)}</b><span>${esc(l)}</span></div>`).join('')}</div>
        ${c.catalogues.map(catalogueCard).join('')}`
        : n.resource_hub
          ? `<p class="empty">This Node is not included in the eosc-catalogues-test suite, so this dashboard does not list its Service Catalogues or Research Product Catalogues. All its resources and services can be accessed via the <a href="${esc(n.resource_hub)}" target="_blank" rel="noopener">EEN Resource Hub</a>.</p>`
          : `<p class="empty">No Service or Research Product Catalogue of this Node is in eosc-catalogues-test yet.</p>`}
      ${untested}
      <p class="m-foot">Source: <a href="${esc(s.report_url)}" target="_blank" rel="noopener">eosc-catalogues-test results</a>, run of ${esc(romeTime(s.run.generated, 'long'))}.
        Status rules: fail = endpoint not answering as expected; warn = answered, with a failed check or an observation; pass = answered, all checks passed, nothing observed.</p>`;
    $('[data-explore]').addEventListener('click', () => openExplorer(id));
    showModal(false);
    history.replaceState(null, '', `#node=${encodeURIComponent(id)}`);
  }

  let lastFocus = null; // the control that opened the pop-up gets the focus back
  function showModal(wide) {
    if ($('#modal').hidden) lastFocus = document.activeElement;
    $('.modal-box').classList.toggle('explorer', wide);
    $('.modal-box').classList.remove('suite');
    $('#modal').hidden = false;
    fitModal();
    $('.modal-box').scrollTop = 0;
    $('.modal-box').focus();
  }

  // ---------- Node Information Explorer pop-up ---------------------------------------------
  // Everything the dashboard knows about one Node on one page: identity and
  // links, catalogue counts and records, every catalogue, and the Node's row of
  // eosc-basic-compliance (the 10 points of the Node Landing Page checklist).
  const VERDICT = {
    PASS: { cls: 'v-pass', label: 'Pass' },
    FAIL: { cls: 'v-fail', label: 'Fail' },
    MANUAL_REVIEW: { cls: 'v-review', label: 'Review' },
    FIREWALL: { cls: 'v-firewall', label: 'Firewall' },
    ERROR: { cls: 'v-error', label: 'Error' },
  };
  const verdict = (v) => `<span class="verdict ${(VERDICT[v] || {}).cls || ''}">${esc((VERDICT[v] || {}).label || v)}</span>`;

  const table = (rows) => `<table class="nlp-table">
        <thead><tr><th>Point</th><th>Requirement</th><th>Verdict</th><th>Finding</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>`;

  function complianceSection(n) {
    const suite = DATA.suites.compliance, k = n.compliance;
    if (!suite) return `<p class="empty">The eosc-basic-compliance results could not be read when this dashboard was built.</p>`;
    const run = suite.run;
    if (!k) {
      return `<p class="empty">This Node is not checked by eosc-basic-compliance${n.landing_page ? '' : ', and no landing page is recorded for it in the tracking spreadsheet'}.</p>`;
    }
    const t = k.tally;
    const anchor = `${suite.report_url}#${encodeURIComponent(n.id)}`;
    const rows = k.points.map((p) => `<tr>
        <td class="pt-id">${esc(p.point_id)}</td>
        <td>${esc(p.title)}</td>
        <td>${verdict(p.verdict)}${p.review ? `<span class="rev-mark" title="Maintainer determination; automated verdict ${esc((VERDICT[p.automated_verdict] || {}).label || p.automated_verdict)}">✎</span>` : ''}${p.verdict_depth_1 ? `<div class="notes">depth 1: ${esc((VERDICT[p.verdict_depth_1] || {}).label || p.verdict_depth_1)}</div>` : ''}</td>
        <td>${p.review ? `<div class="rev-box"><b>✎ Maintainer determination</b> of ${esc(romeDate(p.review.date))}: ${esc((VERDICT[p.verdict] || {}).label || p.verdict)} (automated: ${esc((VERDICT[p.automated_verdict] || {}).label || p.automated_verdict)}). ${esc(p.review.note || '')}${p.review.evidence.length ? `<ul>${p.review.evidence.map((e) => `<li>${esc(e)}</li>`).join('')}</ul>` : ''}</div><div class="notes">The checker's own finding:</div>` : ''}${esc(p.message)}${p.reviewer_action && !p.review ? `<div class="reviewer"><b>Reviewer:</b> ${esc(p.reviewer_action)}</div>` : ''}
          ${p.evidence.length ? `<details><summary>Evidence (${p.evidence.length + p.evidence_more})</summary><ul>${p.evidence.map((e) => `<li>${esc(e)}</li>`).join('')}${p.evidence_more ? `<li class="notes">… ${p.evidence_more} more in the report</li>` : ''}</ul></details>` : ''}</td>
      </tr>`).join('');
    return `
      <div class="nlp-meta">
        <div><span>Landing page tested</span><a href="${esc(k.url)}" target="_blank" rel="noopener">${esc(k.url)}</a>${k.final_url && k.final_url.replace(/\/$/, '') !== k.url.replace(/\/$/, '') ? ` <span class="notes">→ ${esc(k.final_url)}</span>` : ''}</div>
        <div><span>HTTP status</span>${esc(k.http_status ?? '–')}${k.error ? ` <span class="notes">${esc(k.error)}</span>` : ''}</div>
        <div><span>Fetched</span>${esc(romeTime(k.fetched_at))}</div>
        <div><span>Run</span>${esc(run.run_id)} · checklist v${esc(run.checklist_version)} · crawl depth ${esc(run.depth ?? '–')}</div>
      </div>
      <div class="tally">
        ${['PASS', 'FAIL', 'MANUAL_REVIEW', 'FIREWALL', 'ERROR'].filter((v) => t[v]).map((v) => `<span class="verdict ${VERDICT[v].cls}">${t[v]} ${esc(VERDICT[v].label)}</span>`).join('')}
        <span class="notes">of ${k.points.length} checklist points</span>
      </div>
      ${t.FIREWALL ? `<p class="notes">Firewall: the landing page answered the checker with a bot challenge, so its content could not be read; a person has to check these points.</p>` : ''}
      ${t.FIREWALL === k.points.length
        ? `<details><summary>Show the ${k.points.length} points (all Firewall)</summary>${table(rows)}</details>`
        : table(rows)}
      ${k.crawl_note ? `<p class="notes">Crawl: ${esc(k.crawl_note)}</p>` : ''}
      <p class="notes"><a href="${esc(anchor)}" target="_blank" rel="noopener">This Node in the eosc-basic-compliance report</a> · results of ${esc(romeTime(run.generated, 'long'))}.
        Pass and Fail are automatic verdicts${k.points.some((p) => p.review) ? ', except those marked ✎, which the maintainers decided (the automatic verdict is shown beside them)' : ''}; Review means the checker cannot decide and a person has to look.</p>`;
  }

  function openExplorer(id) {
    const n = NODES.find((x) => x.id === id);
    if (!n) return;
    $('#tooltip').hidden = true;
    const c = n.catalogues, src = logoSrc(n), s = DATA.suites.catalogues, k = n.compliance;
    const ps = n.production_status === 'acceptance' ? 'acceptance' : 'production';
    // Records: the per-provider counts the suite reports, else the records it read.
    const records = c.catalogues.reduce((t, x) => {
      const r = x.research;
      if (!r) return t;
      const per = (r.providers || []).map((p) => p.records).filter((v) => v != null);
      return t + (per.length ? per.reduce((a, b) => a + b, 0) : r.records_read || 0);
    }, 0);
    const tested = c.catalogues.length > 0;
    const kpis = [
      [c.catalogues.length, 'catalogues tested'],
      [c.counts.services, 'services listed'],
      [c.counts.data_providers, 'data providers'],
      [c.counts.hosting_repositories, 'hosting repositories'],
      [records || null, 'records counted'],
      [c.untested.length, 'registered, not tested'],
    ];
    const nlp = k ? `${k.tally.PASS}/${k.points.length}` : '–';
    $('#modal-body').innerHTML = `
      <div class="x-kicker">Node Information Explorer</div>
      <div class="m-head">
        ${src ? `<img class="m-logo" src="${esc(src)}" alt="${esc(n.name)} logo">` : `<div class="m-initials">${esc(n.map_name || initials(n.name))}</div>`}
        <div>
          <h2 id="m-title">${esc(n.name)}</h2>
          <div class="m-meta">${esc(typeLabel(n))} Node · <span class="prod ${ps}">${ps === 'acceptance' ? 'Enrolment' : 'Production'}</span>
            · catalogues <span class="status ${c.status}">${esc(c.status)}</span>
            · landing page ${k ? `<b>${esc(nlp)}</b> points pass` : 'not checked'}</div>
          <div class="m-links">
            ${n.eosc_page ? `<a href="${esc(n.eosc_page)}" target="_blank" rel="noopener">Node page on eosc.eu</a>` : ''}
            ${n.landing_page ? `<a href="${esc(n.landing_page)}" target="_blank" rel="noopener">Node Landing Page</a>` : ''}
            ${n.resource_hub ? `<a href="${esc(n.resource_hub)}" target="_blank" rel="noopener">EEN Resource Hub</a>` : ''}
          </div>
        </div>
      </div>
      <div class="m-counts x-kpis">${kpis.map(([v, l], i) => `<div><b>${tested || i === 5 ? fmt(v) : '–'}</b><span>${esc(l)}</span></div>`).join('')}</div>

      <h3 class="x-head">Node Landing Page compliance <span class="x-sub">eosc-basic-compliance</span></h3>
      ${complianceSection(n)}

      <h3 class="x-head">Catalogues <span class="x-sub">eosc-catalogues-test</span></h3>
      ${c.catalogues.length ? c.catalogues.map(catalogueCard).join('')
        : n.resource_hub
          ? `<p class="empty">Not in eosc-catalogues-test: all its resources and services are in the <a href="${esc(n.resource_hub)}" target="_blank" rel="noopener">EEN Resource Hub</a>.</p>`
          : `<p class="empty">No Service or Research Product Catalogue of this Node is in eosc-catalogues-test yet.</p>`}
      ${c.untested.length ? `<h3 class="untested-head">Registered, not tested (${c.untested.length})</h3>${c.untested.map(untestedCard).join('')}` : ''}

      <p class="m-foot">Sources: <a href="${esc(s.report_url)}" target="_blank" rel="noopener">eosc-catalogues-test</a>, run of ${esc(romeTime(s.run.generated, 'long'))}${DATA.suites.compliance ? `; <a href="${esc(DATA.suites.compliance.report_url)}" target="_blank" rel="noopener">eosc-basic-compliance</a>, run ${esc(DATA.suites.compliance.run.run_id)} of ${esc(romeTime(DATA.suites.compliance.run.generated, 'long'))}` : ''}.</p>`;
    showModal(true);
    history.replaceState(null, '', `#explore=${encodeURIComponent(id)}`);
  }

  // ---------- pop-ups behind the totals ---------------------------------------
  const TYPE_LABEL = { 'service-catalogue': 'Service', 'research-product-catalogue': 'Research product' };
  const ext = (url, label) => url ? `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(label)}</a>` : esc(label);
  const nodeLink = (id) => {
    const n = NODES.find((x) => x.id === id);
    return n ? `<button type="button" class="link-btn" data-open-node="${esc(id)}">${esc(n.name)}</button>` : esc(id);
  };
  // A file of the suite's repository, on GitLab (/-/blob/) or GitHub (/blob/).
  const docsUrl = (repo, path) => `${repo.replace(/\/$/, '')}${repo.includes('github.com') ? '/blob' : '/-/blob'}/main/${path}`;
  function listSpec(key) {
    const s = DATA.suites.catalogues, t = s.totals, L = s.lists || {};
    const byName = (a, b) => a.name.localeCompare(b.name);
    const nodeRows = (ns) => ns.sort(byName).map((n) => [nodeLink(n.id), esc(typeLabel(n)),
      n.production_status === 'acceptance' ? '<span class="enrolment">Enrolment</span>' : 'Production',
      fmt(n.catalogues.catalogues.length) || '–', `<span class="status ${n.catalogues.status}">${esc(n.catalogues.status)}</span>`]);
    const nodeHead = ['Node', 'Type', 'Production status', 'Catalogues tested', 'Catalogue status'];
    if (key === 'nodes') return { title: `EOSC Nodes (${NODES.length})`, head: nodeHead, rows: nodeRows([...NODES]) };
    if (key === 'tested-nodes') {
      const ns = NODES.filter((n) => n.catalogues.catalogues.length);
      return { title: `Nodes with catalogues tested (${ns.length})`, head: nodeHead, rows: nodeRows(ns) };
    }
    if (key === 'catalogues') {
      const rows = [];
      NODES.forEach((n) => {
        n.catalogues.catalogues.forEach((c) => rows.push([ext(c.website, c.name), nodeLink(n.id), TYPE_LABEL[c.type] || c.type,
          `<span class="endpoint">${esc(c.endpoint)}</span>`, `<span class="status ${c.status}">${esc(c.status)}</span>`, n.name, c.name]));
        n.catalogues.untested.forEach((u) => rows.push([esc(u.name), nodeLink(n.id), TYPE_LABEL[u.type] || u.type,
          `<span class="endpoint">${esc(u.endpoint)}</span>`, '<span class="status untested">not tested</span>', n.name, u.name]));
      });
      rows.sort((a, b) => a[5].localeCompare(b[5]) || a[6].localeCompare(b[6]));
      return { title: `Catalogues tested (${t.catalogues})`,
        intro: `${fmt(t.service_catalogues)} Service Catalogues and ${fmt(t.research_product_catalogues)} Research Product Catalogues tested` +
          (t.untested_catalogues ? `, plus ${fmt(t.untested_catalogues)} registered but not tested (shown last for their Node).` : '.'),
        head: ['Catalogue', 'Node', 'Type', 'Endpoint', 'Status'], rows: rows.map((r) => r.slice(0, 5)) };
    }
    if (key === 'services') {
      const rows = [];
      NODES.forEach((n) => n.catalogues.catalogues.forEach((c) => ((c.services && c.services.items) || []).forEach((v) =>
        rows.push({ name: v.name || '', cells: [ext(v.webpage, v.name || '(no name)'), nodeLink(n.id), esc(c.name), esc((v.domains || []).join(', ')) || '–'] }))));
      rows.sort(byName);
      return { title: `Services listed (${fmt(t.services)})`, intro: 'Services listed by the Service Catalogues of the Nodes.',
        head: ['Service', 'Node', 'Service Catalogue', 'Domains'], rows: rows.map((r) => r.cells) };
    }
    const repoRows = (list, withId) => (list || []).map((r) => [ext(r.url, r.name || '(no name)')]
      .concat(withId ? [r.id ? ext(r.id_url, r.id) : '–'] : [])
      .concat([r.records != null ? fmt(r.records) : '–', r.nodes.map(nodeLink).join(', ') || '–', esc(r.catalogues.join(', '))]));
    if (key === 'data-providers') return { title: `Unique data providers (${fmt(t.unique_data_providers)})`,
      intro: 'Data providers found by the Research Product Catalogues, each counted once across the Federation.',
      // What a data provider is here, and why it is not the same count as the hosting repositories.
      explain: [
        '<b>Data provider:</b> a distinct source of records behind a Research Product Catalogue tested by eosc-catalogues-test. ' +
          'It is the catalogue itself when it serves its own records, or each source an aggregator harvests ' +
          '(for B2FIND, each data-provider organisation).',
        '<b>Hosting repository:</b> the repository that actually holds the records, named by the identifier (re3data, FAIRsharing, OpenDOAR) the records declare.',
        '<b>Why the two numbers differ:</b> one data provider can gather records held by several repositories ' +
          '(in B2FIND, CESSDA is one data provider whose records are held by the UK Data Service, GESIS, SND and other archives), ' +
          'and records that declare no repository identifier add no hosting repository. ' +
          `<a href="${esc(docsUrl(s.repository, 'docs/README.md#5-repositories'))}" target="_blank" rel="noopener">How both are counted</a>.`,
      ],
      head: ['Data provider', 'Records', 'Found by Node', 'Catalogue'], rows: repoRows(L.data_providers, false) };
    if (key === 'records') {
      const list = [...(L.data_providers || [])].sort((a, b) => (b.records || 0) - (a.records || 0) || byName(a, b));
      const pct = (v) => { const p = 100 * v / t.records; return p < 0.1 ? '<0.1%' : `${p.toFixed(1)}%`; };
      const top = list[0], missing = L.records_missing || [];
      const explain = ['<b>How it is counted:</b> the sum of the records of all the unique data providers found by eosc-catalogues-test. ' +
        'A data provider found by several catalogues is added once. The same record held by two data providers is counted twice.'];
      // One provider can outweigh all the others: say so, with the suite's own note on its catalogue.
      if (top && top.records > t.records / 2) explain.push(`<b>${esc(top.name)}</b> alone gives ${fmt(top.records)} records (${pct(top.records)}); ` +
        `all the other data providers together give ${fmt(t.records - top.records)}.${L.records_note ? ` Note of the test suite on this catalogue: “${esc(L.records_note)}”` : ''}`);
      if (missing.length) explain.push(`<b>Not in this total:</b> ${missing.map(esc).join(', ')} gave no record count in this run.`);
      return { title: `Records in total (${fmt(t.records)})`, explain,
        head: ['Data provider', 'Records', 'Share', 'Found by Node', 'Catalogue'],
        rows: list.map((r) => { const c = repoRows([r], false)[0]; return [c[0], c[1], r.records != null ? pct(r.records) : '–', c[2], c[3]]; }) };
    }
    if (key === 'records-per-node') {
      // Counted by the build from the results of the suite, so new at every run.
      const list = L.records_per_node || [], shared = L.records_shared || [];
      if (!list.length) return null;
      const sum = list.reduce((a, r) => a + (r.records || 0), 0), none = list.filter((r) => r.records == null);
      const name = (id) => esc((NODES.find((n) => n.id === id) || { name: id }).name);
      const explain = ['<b>How it is counted:</b> the records of the data providers behind the Research Product Catalogues of each Node. ' +
        'A record is one entry of a catalogue, whatever its size: it can describe a single file or a whole collection, ' +
        'so these numbers do not measure the size or the value of what a Node offers.'];
      if (shared.length) explain.push(`<b>Sum and total:</b> the Nodes add up to ${fmt(sum)} records, ${fmt(sum - t.records)} more than the total of ${fmt(t.records)}, ` +
        `because a data provider found by several Nodes is added once to the total: ${shared.map((x) => `${esc(x.name)} (${x.nodes.map(name).join(', ')})`).join('; ')}.`);
      if (none.length) explain.push(`<b>No count in this run:</b> ${none.map((r) => name(r.node)).join(', ')}.`);
      const others = NODES.filter((n) => n.catalogues.catalogues.length && !list.some((r) => r.node === n.id)).length;
      if (others) explain.push(`<b>Not listed:</b> ${fmt(others)} other Nodes with catalogues tested have only a Service Catalogue, which holds services and no records.`);
      return { title: 'Records per Node', explain, short: true, head: ['Node', 'Records', 'Research Product Catalogues'],
        rows: list.map((r) => [nodeLink(r.node), `<span class="num">${r.records != null ? fmt(r.records) : '–'}</span>`, esc(r.catalogues.join(', '))]) };
    }
    if (key === 'hosting-repositories') return { title: `Hosting repositories (${fmt(t.unique_hosting_repositories)})`,
      intro: 'Repositories hosting the research products, each counted once across the Federation.',
      notes: L.hosting_notes || [],
      head: ['Hosting repository', 'Identifier', 'Records', 'Found by Node', 'Catalogue'], rows: repoRows(L.hosting_repositories, true) };
    return null;
  }

  function openList(key) {
    const spec = listSpec(key);
    if (!spec) return;
    const s = DATA.suites.catalogues;
    $('#modal-body').innerHTML = `
      <h2 id="m-title">${esc(spec.title)}</h2>
      ${spec.intro ? `<p class="m-meta">${esc(spec.intro)}</p>` : ''}
      ${spec.explain ? `<div class="m-explain">${spec.explain.map((x) => `<p>${x}</p>`).join('')}</div>` : ''}
      ${spec.short ? '' : `<label class="search list-search"><span>Filter</span><input id="list-q" type="search" placeholder="Type to filter the rows" autocomplete="off"></label>
      <p class="notes" id="list-count">${fmt(spec.rows.length)} rows</p>`}
      <div class="list-wrap"><table class="node-table list-table"><thead><tr>${spec.head.map((h) => `<th>${esc(h)}</th>`).join('')}</tr></thead>
        <tbody>${spec.rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
      ${(spec.notes || []).map((x) => `<p class="notes">Note: ${esc(x)}</p>`).join('')}
      <p class="m-foot">Source: <a href="${esc(s.report_url)}" target="_blank" rel="noopener">eosc-catalogues-test results</a>, run of ${esc(romeTime(s.run.generated, 'long'))}.</p>`;
    const rows = [...document.querySelectorAll('.list-table tbody tr')];
    if (!spec.short) $('#list-q').addEventListener('input', (e) => {
      const q = e.target.value.trim().toLowerCase();
      let shown = 0;
      rows.forEach((tr) => { const ok = !q || tr.textContent.toLowerCase().includes(q); tr.hidden = !ok; shown += ok; });
      $('#list-count').textContent = q ? `${fmt(shown)} of ${fmt(rows.length)} rows` : `${fmt(rows.length)} rows`;
    });
    document.querySelectorAll('[data-open-node]').forEach((b) => b.addEventListener('click', () => openNode(b.dataset.openNode)));
    showModal(false);
    history.replaceState(null, '', `#list=${encodeURIComponent(key)}`);
  }

  // A pop-up opened while the page is zoomed in with two fingers (as on a phone,
  // to tap a small Node in the Circles view) would be shown at that zoom, too
  // large to read. Fit it to the visible area and undo the zoom for it alone.
  function fitModal() {
    const m = $('#modal'); const vv = window.visualViewport;
    if (m.hidden || !vv || vv.scale <= 1.01) {
      ['left', 'top', 'width', 'height', 'right', 'bottom', 'transform', 'transformOrigin'].forEach((k) => { m.style[k] = ''; });
      return;
    }
    Object.assign(m.style, {
      left: `${vv.offsetLeft}px`, top: `${vv.offsetTop}px`, right: 'auto', bottom: 'auto',
      width: `${vv.width * vv.scale}px`, height: `${vv.height * vv.scale}px`,
      transform: `scale(${1 / vv.scale})`, transformOrigin: '0 0',
    });
  }
  if (window.visualViewport) {
    window.visualViewport.addEventListener('resize', fitModal);
    window.visualViewport.addEventListener('scroll', fitModal);
  }

  function closeModal() {
    $('#modal').hidden = true;
    fitModal();
    history.replaceState(null, '', location.pathname + location.search);
    if (lastFocus && document.contains(lastFocus)) lastFocus.focus();
    lastFocus = null;
  }

  // ---------- start ------------------------------------------------------------
  load().then((data) => {
    DATA = data;
    NODES = data.nodes;
    renderHeader();
    renderFilters();
    Object.keys(VIEWS).forEach((v) => {
      renderGraph(v);
      $(`.reset-layout[data-reset="${v}"]`).addEventListener('click', () => resetLayout(v));
      saveOffsets(v);
    });
    setupZoom();
    renderList();
    apply();
    // Computer and phone layouts: draw the graph views again when the screen
    // crosses the phone width (e.g. a tablet turned). Zooming does not change it.
    PHONE.addEventListener('change', () => {
      Object.keys(VIEWS).forEach((v) => { renderGraph(v); saveOffsets(v); });
      apply();
    });
    document.querySelectorAll('[data-close]').forEach((b) => b.addEventListener('click', closeModal));
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !$('#modal').hidden) closeModal(); });
    // Keep Tab inside the open pop-up (aria-modal).
    document.addEventListener('keydown', (e) => {
      if (e.key !== 'Tab' || $('#modal').hidden) return;
      const f = [...$('.modal-box').querySelectorAll('a[href], button:not([disabled]), summary, [tabindex="0"]')].filter((x) => x.offsetParent !== null);
      if (!f.length) return;
      const first = f[0], last = f[f.length - 1];
      if (e.shiftKey && (document.activeElement === first || document.activeElement === $('.modal-box'))) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    });
    const lm = location.hash.match(/list=([^&]+)/);
    if (lm) openList(decodeURIComponent(lm[1]));
    const m = location.hash.match(/node=([^&]+)/);
    if (m) openNode(decodeURIComponent(m[1]));
    const xm = location.hash.match(/explore=([^&]+)/);
    if (xm) openExplorer(decodeURIComponent(xm[1]));
    const sm = location.hash.match(/suite=([^&]+)/);
    if (sm) openSuite(decodeURIComponent(sm[1]));
  }).catch((e) => {
    document.querySelector('main').innerHTML = `<p class="empty">Could not load data/dashboard.json: ${esc(e)}</p>`;
  });
})();
