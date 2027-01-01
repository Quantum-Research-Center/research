/* The research map (scripts/research_map.py): little dots, their lineage when one is selected, and its details beside the map. */
(() => {
  'use strict';
  const svg = document.getElementById('rmap'), panel = document.getElementById('rmap-panel');
  if (!svg || !panel) return;
  const script = document.currentScript, inline = document.getElementById('rmap-data');
  const NS = 'http://www.w3.org/2000/svg', R = 460, FULL = [-500, -500, 1000, 1000];
  const make = (tag, attributes, parent) => {
    const e = document.createElementNS(NS, tag);
    for (const k in attributes) e.setAttribute(k, attributes[k]);
    parent.append(e);
    return e;
  };
  const el = (tag, text, cls) => { const e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; };
  const plain = text => text.replace(/\\[()[\]]/g, '');

  function start({ fields, sectors, rings, rim, nodes, links, updated }) {
    const down = nodes.map(() => []), up = nodes.map(() => []);     // down: what it rests on; up: what grew from it
    for (const [a, b, main] of links) { down[a].push([b, main]); up[b].push([a, main]); }
    const px = n => n.x * R, py = n => n.y * R;
    const small = svg.clientWidth < 480 ? 1.6 : svg.clientWidth < 800 ? 1.25 : 1;   // dots stay visible when the map is drawn small
    const size = n => small * (n.k === 'p' ? 3.5 : 1.5 + Math.sqrt(n.n) * .85);
    let view = [...FULL], chosen = -1, shown = null;     // shown: the dots of the lineage on display, if any
    // On a phone the map stays below the site's bar, which is itself fixed to the top of the window.
    const bar = [...document.querySelectorAll('body > *')].filter(e => !e.contains(svg) && /sticky|fixed/.test(getComputedStyle(e).position) && e.offsetHeight < 200)
      .sort((a, b) => b.offsetHeight - a.offsetHeight)[0];   // the tallest: the link that skips to the text is fixed too
    const below = () => svg.parentNode.parentNode.style.setProperty('--rmap-top', `${bar ? bar.offsetHeight : 0}px`);
    below(); window.addEventListener('resize', below);

    // The band that holds the papers analysed on this website.
    const inner = Math.min(...nodes.filter(n => n.k === 'p').map(n => Math.hypot(n.x, n.y))) - .012, outer = rim[1] + .015;
    make('circle', { r: (inner + outer) / 2 * R, class: 'band', 'stroke-width': (outer - inner) * R }, svg);
    for (const [year, r] of rings) {
      make('circle', { r: r * R, class: 'ring' }, svg);
      make('text', { x: 0, y: -r * R - 2, class: 'year' }, svg).textContent = year;
    }
    for (const [f] of sectors) {
      const span = el('span'), dot = el('i'); dot.style.background = `var(${fields[f][1]})`;
      span.append(dot, fields[f][0]); document.querySelector('.rmap-fields').append(span);
    }
    const defs = make('defs', {}, svg);
    for (const [f, a, b] of sectors) {     // the field names, along the outside; the lower half reads left to right
      const r = R * 1.055, mid = (a + b) / 2, low = Math.cos(mid) < 0, rr = low ? r + 9 : r, pad = Math.max(0, .5 - (b - a) / 2);
      const p = t => `${rr * Math.sin(t)} ${-rr * Math.cos(t)}`, from = a - pad, to = b + pad;
      const big = to - from > Math.PI ? 1 : 0;
      make('path', { id: 'rmap-arc' + f, d: low ? `M${p(to)}A${rr} ${rr} 0 ${big} 0 ${p(from)}` : `M${p(from)}A${rr} ${rr} 0 ${big} 1 ${p(to)}` }, defs);
      const text = make('textPath', { href: '#rmap-arc' + f, startOffset: '50%' }, make('text', { class: 'field', style: `fill:var(${fields[f][1]})` }, svg));
      text.textContent = fields[f][0];
    }
    const line = (a, b) => {               // bend each line a little toward the centre
      const x = (px(nodes[a]) + px(nodes[b])) / 2 * .9, y = (py(nodes[a]) + py(nodes[b])) / 2 * .9;
      return `M${px(nodes[a]).toFixed(1)} ${py(nodes[a]).toFixed(1)}Q${x.toFixed(1)} ${y.toFixed(1)} ${px(nodes[b]).toFixed(1)} ${py(nodes[b]).toFixed(1)}`;
    };
    make('path', { class: 'web', d: links.filter(l => l[2]).map(l => line(l[0], l[1])).join('') }, svg);
    const far = make('path', { class: 'far' }, svg), near = make('path', { class: 'near' }, svg);
    const dots = nodes.map(n => make('circle', { cx: px(n), cy: py(n), r: size(n), class: 'dot-' + n.k, style: n.f < 0 ? '' : `fill:var(${fields[n.f][1]})` }, svg));
    const ticks = nodes.map(n => {
      if (n.k !== 'p' || !n.o.length) return null;
      const t = Math.atan2(n.x, -n.y), r = R * (rim[1] + .03);
      return make('circle', { cx: r * Math.sin(t), cy: -r * Math.cos(t), r: 1.7, class: 'open' }, svg);
    });
    for (const n of nodes) if (n.new) make('circle', { cx: px(n), cy: py(n), r: size(n) + 5 * small, class: 'new', style: `stroke:var(${fields[n.f][1]})` }, svg);   // the latest update
    const halo = make('circle', { class: 'halo', r: 0 }, svg), names = make('g', { class: 'names' }, svg);

    /* The names of the works cited most, as many as fit: the same size on screen at every zoom, so that zooming in makes
       room for more. While a lineage is shown, only its own works are named. */
    const works = nodes.map((n, i) => i).filter(i => nodes[i].k === 'w').sort((a, b) => nodes[b].n - nodes[a].n);
    function label() {
      const scale = Math.min(svg.clientWidth, svg.clientHeight) / view[2];
      if (!scale) return;
      const font = 12.5 / scale, high = font * 1.15, most = svg.clientWidth < 480 ? 6 : view[2] < FULL[2] ? 24 : 14;
      const inside = ([x, y, w, h]) => x >= view[0] && y >= view[1] && x + w <= view[0] + view[2] && y + h <= view[1] + view[3];
      const wanted = works.filter(i => nodes[i].l && (!shown || shown.has(i)) && inside([px(nodes[i]), py(nodes[i]), 0, 0])).sort((a, b) => (b === chosen) - (a === chosen));
      const taken = rings.map(([, r]) => [-18, -r * R - 15, 36, 15]);
      wanted.slice(0, most).forEach((i, rank) => { const s = size(nodes[i]); taken.push([px(nodes[i]) - s, py(nodes[i]) - s, 2 * s, 2 * s, rank]); });
      const text = [];
      for (const [rank, i] of wanted.entries()) {
        if (text.length >= most) break;
        const n = nodes[i], x = px(n), y = py(n), s = size(n) + 3 / scale, w = n.l.length * font * .56;
        const spots = [[x + s, y - high / 2], [x - s - w, y - high / 2], [x - w / 2, y - s - high], [x - w / 2, y + s],
          [x + s * .7, y - s * .7 - high], [x + s * .7, y + s * .7], [x - s * .7 - w, y - s * .7 - high], [x - s * .7 - w, y + s * .7]].map(([a, b]) => [a, b, w, high]).filter(inside);
        const clear = (b, over) => taken.every(t => t[4] > over || b[0] >= t[0] + t[2] || t[0] >= b[0] + b[2] || b[1] >= t[1] + t[3] || t[1] >= b[1] + b[3]);
        const box = spots.find(b => clear(b, Infinity)) || spots.find(b => clear(b, rank));     // in a crowd, over the dot of a work cited less
        if (!box) continue;
        taken.push(box);
        const t = document.createElementNS(NS, 'text');
        for (const [k, v] of [['x', box[0] + w / 2], ['y', box[1] + high * .78], ['font-size', font], ['stroke-width', 3 / scale], ['data-dot', i]]) t.setAttribute(k, v);
        t.textContent = n.l; text.push(t);
      }
      names.replaceChildren(...text);
    }
    window.addEventListener('resize', label);

    /* The lineage: from `i` along its main links to the start (down), or outward (up) to every paper and work that
       cites it and on along their main links. */
    function trace(i, next) {
      const seen = new Map([[i, 0]]), lines = [], queue = [i];
      while (queue.length) {
        const a = queue.shift();
        for (const [b, main] of next[a]) {
          if (!main && !(next === up && a === i)) continue;
          lines.push([a, b, seen.get(a)]);
          if (!seen.has(b)) { seen.set(b, seen.get(a) + 1); queue.push(b); }
        }
      }
      return [seen, lines];
    }

    const typeset = box => { if (/\\[([]/.test(box.textContent)) return window.MathJax?.typesetPromise?.([box]).catch(() => {}); };
    const cites = n => `cited by ${n.n} of our papers`;
    const day = d => new Date(d + 'T12:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });

    function list(title, items, more, note) {
      const box = el('div'); box.append(el('h3', title));
      const ul = el('ul'); box.append(ul);
      const row = i => {
        const li = el('li'), b = el('button');
        b.type = 'button'; b.addEventListener('click', () => select(i, true));
        b.append(el('span', nodes[i].d.slice(0, 4), 'rmap-year'), el('span', nodes[i].t)); if (note) b.lastChild.append(el('small', note(nodes[i]))); if (nodes[i].k === 'p') { b.className = 'rmap-ours'; b.title = 'Analysed on this website'; b.style.setProperty('--dot', `var(${fields[nodes[i].f][1]})`); } li.append(b); return li;
      };
      items.forEach(i => ul.append(row(i)));
      if (more.length) {
        const d = el('details'), rest = el('ul'); d.append(el('summary', `${more.length} more`), rest);
        d.addEventListener('toggle', () => { if (!rest.children.length) { more.forEach(i => rest.append(row(i))); typeset(rest); } });
        box.append(d);
      }
      return box;
    }

    /* What the panel shows when no dot is selected: where to begin. */
    function overview() {
      chosen = -1; shown = null;
      svg.classList.remove('traced');
      [...dots, ...ticks].forEach(d => d?.classList.remove('lit'));
      near.setAttribute('d', ''); far.setAttribute('d', ''); halo.setAttribute('r', 0);
      label();
      window.MathJax?.typesetClear?.([panel]);
      const papers = nodes.map((n, i) => i).filter(i => nodes[i].k === 'p'), latest = papers.filter(i => nodes[i].new);
      const top = works.slice(0, 6), wide = works.filter(i => !top.includes(i)).sort((a, b) => nodes[b].s - nodes[a].s || nodes[b].n - nodes[a].n).slice(0, 5);
      const head = el('header');
      head.append(el('h2', 'Where to begin'), el('p', `${papers.length} papers analysed on this website, and ${works.length} earlier works that they share. Select a dot or a title to see what it rests on.`));
      panel.replaceChildren(head,
        list(`Added in the latest update, ${day(updated)}`, latest.slice(0, 8), latest.slice(8), n => fields[n.f][0]),
        list('Earlier works cited most', top, [], n => `${n.w ? n.w + ' · ' : ''}${cites(n)}`),
        list('Others cited across many fields', wide, [], n => `${n.w ? n.w + ' · ' : ''}${cites(n)}, from ${n.s} ${n.s === 1 ? 'field' : 'fields'}`));
      panel.scrollTop = 0;
      typeset(panel);
    }

    function select(i, scroll) {
      hide();
      chosen = i;
      const n = nodes[i], own = n.k === 'p';
      const [seen, lines] = trace(i, down), [after, later] = own ? [new Map(), []] : trace(i, up);
      const lit = shown = new Set([...seen.keys(), ...after.keys()]);
      dots.forEach((d, j) => d.classList.toggle('lit', lit.has(j)));
      ticks.forEach((t, j) => t?.classList.toggle('lit', lit.has(j)));
      svg.classList.add('traced');
      near.setAttribute('d', [...lines, ...later].filter(l => l[2] === 0).map(l => line(l[0], l[1])).join(''));
      far.setAttribute('d', [...lines, ...later].filter(l => l[2] > 0).map(l => line(l[0], l[1])).join(''));
      halo.setAttribute('cx', px(n)); halo.setAttribute('cy', py(n)); halo.setAttribute('r', size(n) + 4);
      label();

      window.MathJax?.typesetClear?.([panel]);
      panel.replaceChildren();
      const back = el('button', '← Overview', 'rmap-back');
      back.type = 'button'; back.onclick = () => { overview(); panel.focus({ preventScroll: true }); };
      const head = el('header'), kind = el('p', '', 'rmap-kind'), spot = el('i');
      spot.style.background = n.f < 0 ? 'var(--muted)' : `var(${fields[n.f][1]})`;
      kind.append(spot, own ? `Analysed on this website · ${fields[n.f][0]}` : 'Earlier work');
      const when = own ? day(n.d) : n.d;
      const h = el('h2');
      if (n.h) { const a = el('a', own ? n.t : plain(n.t)); a.href = n.h; h.append(a); } else h.textContent = n.t;
      head.append(kind, h, el('p', n.w, 'rmap-who'), el('p', own ? `arXiv ${n.id} · ${when}` : when, 'rmap-when'));
      panel.append(back, head);
      if (own) {
        for (const [name, text] of [['Question', n.q], ['Result', n.a]]) { panel.append(el('h3', name), el('p', text)); }
        if (n.o.length) { const box = el('div', '', 'rmap-open'); box.append(el('h3', 'Still open')); n.o.forEach(s => box.append(el('p', s))); panel.append(box); }
        const read = el('a', 'Read the full analysis'), p = el('p', '', 'rmap-read'); read.href = n.h; p.append(read); panel.append(p);
      } else {
        const papers = [...after.keys()].filter(j => j !== i && nodes[j].k === 'p').length;
        panel.append(el('p', `${n.n} of our papers cite it directly, from ${n.s} ${n.s === 1 ? 'field' : 'fields'}. Through the works between, it leads to ${papers} of our papers in all.`));
      }
      const columns = el('div', '', 'rmap-columns'), split = (all) => [all.filter(x => x[1]).map(x => x[0]), all.filter(x => !x[1]).map(x => x[0])];
      const newest = (a, b) => nodes[b].d.localeCompare(nodes[a].d);
      const [main, other] = split(down[i]);
      if (main.length) columns.append(list('Closest forerunners', main.sort(newest), other.sort((a, b) => nodes[b].n - nodes[a].n)));
      else if (own) columns.append(el('p', n.z ? 'No reference list is available for this paper yet, so its lineage is not drawn.' : 'It shares no earlier work with enough of our papers to draw a lineage.'));
      const roots = [...seen.keys()].filter(j => j !== i && !main.includes(j)).sort((a, b) => nodes[a].d.localeCompare(nodes[b].d)).slice(0, 5);
      if (roots.length) columns.append(list('Where the trail starts', roots, []));
      if (up[i].length) { const all = up[i].map(x => x[0]).sort(newest); columns.append(list('Built on it', all.slice(0, 5), all.slice(5))); }
      panel.append(columns);
      panel.scrollTop = 0;
      if (/\\[([]/.test(panel.textContent)) window.MathJax?.typesetPromise?.([panel]).then(() => {
        // A formula wider than the panel scrolls by itself.
        for (const m of panel.querySelectorAll('mjx-container')) if (m.scrollWidth > m.parentNode.clientWidth || m.getBoundingClientRect().width > m.parentNode.clientWidth) m.classList.add('rmap-wide');
      }).catch(() => {});
      if (scroll) svg.scrollIntoView({ block: 'nearest' });
    }

    /* Selecting takes the nearest dot, so that small dots are easy to hit. Dragging moves a zoomed map. */
    const point = e => { const m = svg.getScreenCTM().inverse(); return new DOMPoint(e.clientX, e.clientY).matrixTransform(m); };
    function nearest(e) {
      const p = point(e), name = e.target.dataset?.dot;
      let best = name ? +name : -1, least = name ? 0 : 16 / svg.getScreenCTM().a;     // on a name, only a dot right under the pointer comes first
      nodes.forEach((n, i) => { const d = Math.hypot(px(n) - p.x, py(n) - p.y) - size(n) * .5; if (d < least) { least = d; best = i; } });
      return best;
    }
    const show = () => { svg.setAttribute('viewBox', view.join(' ')); svg.classList.toggle('zoomed', view[2] < FULL[2]); label(); };
    function zoom(by, x = view[0] + view[2] / 2, y = view[1] + view[3] / 2) {
      const w = Math.min(FULL[2], Math.max(140, view[2] * by)), k = w / view[2];
      view = w === FULL[2] ? [...FULL] : [x - (x - view[0]) * k, y - (y - view[1]) * k, w, w];
      show();
    }

    /* A small card beside the dot under the mouse. A finger selects at once and gets the panel. */
    const card = el('div', '', 'rmap-card');
    card.hidden = true; card.setAttribute('aria-hidden', 'true'); svg.closest('.rmap').append(card);
    let under = -1, wait = 0;
    function hide() { clearTimeout(wait); under = -1; card.hidden = true; }
    async function preview(i, x, y) {
      const n = nodes[i], own = n.k === 'p';
      window.MathJax?.typesetClear?.([card]);
      card.replaceChildren(el('b', n.t), el('span', `${n.w ? n.w + ' · ' : ''}${own ? day(n.d) : n.d}`), el('p', own ? n.a : cites(n)));
      card.style.visibility = 'hidden'; card.hidden = false;
      await typeset(card);
      if (under !== i) return;
      const { offsetWidth: w, offsetHeight: h } = card;
      card.style.left = `${Math.max(8, x + 16 + w > document.documentElement.clientWidth - 8 ? x - w - 16 : x + 16)}px`;
      card.style.top = `${Math.max(8, Math.min(y + 14, window.innerHeight - h - 8))}px`;
      card.style.visibility = '';
    }
    function hover(e, i) {
      if (e.pointerType !== 'mouse' || i === under) return;
      hide();
      if (i >= 0) { under = i; wait = setTimeout(() => preview(i, e.clientX, e.clientY), 90); }
    }
    for (const type of ['pointerdown', 'pointerleave', 'wheel']) svg.addEventListener(type, hide, { passive: true });
    window.addEventListener('scroll', hide, { passive: true });

    let drag = null, moved = false;
    svg.addEventListener('pointerdown', e => { drag = [e.clientX, e.clientY, ...view]; moved = false; });
    svg.addEventListener('pointermove', e => {
      if (!drag) { const i = nearest(e); svg.style.cursor = i < 0 ? '' : 'pointer'; hover(e, i); return; }
      const dx = e.clientX - drag[0], dy = e.clientY - drag[1];
      if (Math.hypot(dx, dy) > 5) moved = true;
      if (moved && view[2] < FULL[2]) { const k = 1 / svg.getScreenCTM().a; view[0] = drag[2] - dx * k; view[1] = drag[3] - dy * k; show(); }
    });
    for (const type of ['pointerup', 'pointercancel', 'pointerleave']) svg.addEventListener(type, () => { drag = null; });
    svg.addEventListener('click', e => { if (moved) return; const i = nearest(e); if (i >= 0) select(i); });
    svg.addEventListener('wheel', e => { if (!e.ctrlKey) return; e.preventDefault(); const p = point(e); zoom(e.deltaY > 0 ? 1.2 : .83, p.x, p.y); }, { passive: false });
    const centre = () => chosen < 0 || view[2] < FULL[2] ? [] : [px(nodes[chosen]), py(nodes[chosen])];
    document.getElementById('rmap-in').onclick = () => zoom(.62, ...centre());
    document.getElementById('rmap-out').onclick = () => zoom(1.6);
    document.getElementById('rmap-all').onclick = () => { view = [...FULL]; show(); };

    const find = document.getElementById('rmap-find'), hits = document.getElementById('rmap-hits');
    find.addEventListener('input', () => {
      const words = find.value.toLowerCase().split(/\s+/).filter(Boolean);
      const found = words.length ? nodes.map((n, i) => [n, i]).filter(([n]) => { const t = `${n.t} ${n.u || ''} ${n.w} ${n.id}`.toLowerCase(); return words.every(w => t.includes(w)); }).slice(0, 8) : [];
      hits.replaceChildren(...found.map(([n, i]) => { const li = el('li'), b = el('button', `${n.u || plain(n.t)} (${n.d.slice(0, 4)})`); b.type = 'button'; b.onclick = () => { hits.hidden = true; find.value = ''; select(i, true); }; li.append(b); return li; }));
      if (words.length && !found.length) hits.append(el('li', 'Nothing on the map matches.'));
      hits.hidden = !words.length;
    });
    show();
    overview();
  }

  if (inline) start(JSON.parse(inline.textContent));
  else fetch(new URL(script.dataset.map, location.href)).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }).then(start)
    .catch(() => { panel.textContent = 'The map could not be loaded. Reload the page to try again.'; });
})();
