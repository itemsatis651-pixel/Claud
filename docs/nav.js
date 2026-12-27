// Yol ağı, rota ve yön tarifi. Arayüzden bağımsızdır.
class Nav {
  constructor(d) {
    this.d = d; const [x0, y0, q] = d.o;
    const kx = 111320 * Math.cos(40.969 * Math.PI / 180), ky = 110950;
    this.xy = (lon, lat) => [(lon - x0) * kx, (lat - y0) * ky]; // metre
    this.ll = (x, y) => [x / kx + x0, y / ky + y0];
    const dec = a => { const o = new Float32Array(a.length); let X = 0, Y = 0;
      for (let i = 0; i < a.length; i += 2) { X += a[i]; Y += a[i + 1]; o[i] = X / q * kx; o[i + 1] = Y / q * ky; } return o; };
    this.green = d.g.map(dec); this.water = d.w.map(dec); this.mall = dec(d.mall); this.target = this.xy(...d.t);
    this.adj = Array.from({ length: d.N }, () => []); this.C = 250; this.grid = new Map();
    // Yürürken büyük caddeler ve kısıtlı yollar biraz daha az tercih edilir.
    const pen = { primary: 1.2, secondary: 1.08, track: 1.3, steps: 1.15, cycleway: 1.1 };
    this.edges = d.e.map(([c, n, f, a, b, g], i) => {
      const p = dec(g); let len = 0, bx = [1e9, 1e9, -1e9, -1e9];
      for (let k = 0; k < p.length; k += 2) { if (k) len += Math.hypot(p[k] - p[k - 2], p[k + 1] - p[k - 1]);
        bx = [Math.min(bx[0], p[k]), Math.min(bx[1], p[k + 1]), Math.max(bx[2], p[k]), Math.max(bx[3], p[k + 1])]; }
      const e = { i, c: d.c[c], n: d.n[n], f, a, b, p, len, w: (pen[d.c[c]] || 1) * (f === 2 ? 4 : 1) };
      if (f) { this.adj[a].push(e); this.adj[b].push(e); }
      for (let gx = Math.floor(bx[0] / this.C); gx <= bx[2] / this.C; gx++) for (let gy = Math.floor(bx[1] / this.C); gy <= bx[3] / this.C; gy++) {
        const k = gx + ',' + gy; this.grid.has(k) ? this.grid.get(k).push(e) : this.grid.set(k, [e]); }
      return e;
    });
  }
  near(x0, y0, x1, y1) { const s = new Set(), C = this.C;
    for (let i = Math.floor(x0 / C); i <= x1 / C; i++) for (let j = Math.floor(y0 / C); j <= y1 / C; j++) for (const e of this.grid.get(i + ',' + j) || []) s.add(e);
    return s; }
  static proj(p, x, y) { // çizgi üzerindeki en yakın nokta
    let best = { d: 1e9 }, acc = 0;
    for (let k = 2; k < p.length; k += 2) { const ax = p[k - 2], ay = p[k - 1], dx = p[k] - ax, dy = p[k + 1] - ay, L = Math.hypot(dx, dy);
      const t = L ? Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (L * L))) : 0, X = ax + t * dx, Y = ay + t * dy, d = Math.hypot(x - X, y - Y);
      if (d < best.d) best = { d, x: X, y: Y, k, at: acc + t * L }; acc += L; }
    return best; }
  snap(x, y) { for (const r of [150, 500, 1500]) { let b = null;
      for (const e of this.near(x - r, y - r, x + r, y + r)) { if (!e.f) continue; const s = Nav.proj(e.p, x, y); s.s = s.d + (e.f === 2 ? 25 : 0); if (!b || s.s < b.s) b = { ...s, e }; }
      if (b && b.d <= r) return b; } return null; }
  static cut(p, s, t) { // s konumundan t konumuna parça
    if (s.at > t.at) { const r = Nav.cut(p, t, s), o = []; for (let i = r.length - 2; i >= 0; i -= 2) o.push(r[i], r[i + 1]); return o; }
    const o = [s.x, s.y]; for (let k = s.k; k < t.k; k += 2) o.push(p[k], p[k + 1]); o.push(t.x, t.y); return o; }
  route(from, to) {
    const S = this.snap(...from), T = this.snap(...to); if (!S || !T) return null;
    const ends = e => [{ x: e.p[0], y: e.p[1], k: 2, at: 0 }, { x: e.p[e.p.length - 2], y: e.p[e.p.length - 1], k: e.p.length - 2, at: e.len }];
    const dist = new Map(), prev = new Map(), H = [];
    const push = (c, n) => { let i = H.push([c, n]) - 1; while (i) { const j = (i - 1) >> 1; if (H[j][0] <= H[i][0]) break; [H[i], H[j]] = [H[j], H[i]]; i = j; } };
    const pop = () => { const r = H[0], l = H.pop(); if (H.length) { H[0] = l; let i = 0; for (;;) { let m = i; for (const j of [2 * i + 1, 2 * i + 2]) if (j < H.length && H[j][0] < H[m][0]) m = j; if (m === i) break; [H[i], H[m]] = [H[m], H[i]]; i = m; } } return r; };
    const relax = (n, c, pr) => { if (c < (dist.get(n) ?? Infinity)) { dist.set(n, c); prev.set(n, pr); push(c, n); } };
    relax(S.e.a, S.at * S.e.w, null); relax(S.e.b, (S.e.len - S.at) * S.e.w, null);
    let best = S.e === T.e ? Math.abs(S.at - T.at) * S.e.w : Infinity, bn = null;
    while (H.length) { const [c, n] = pop(); if (c > dist.get(n)) continue; if (c >= best) break;
      if (n === T.e.a && c + T.at * T.e.w < best) { best = c + T.at * T.e.w; bn = n; }
      if (n === T.e.b && c + (T.e.len - T.at) * T.e.w < best) { best = c + (T.e.len - T.at) * T.e.w; bn = n; }
      for (const e of this.adj[n]) relax(e.a === n ? e.b : e.a, c + e.len * e.w, [n, e]); }
    if (best === Infinity) return null;
    const legs = [];
    if (bn === null) legs.push([T.e, Nav.cut(T.e.p, S, T)]);
    else { let n = bn; const [ta, tb] = ends(T.e); legs.push([T.e, Nav.cut(T.e.p, n === T.e.a ? ta : tb, T)]);
      for (let pr; (pr = prev.get(n)); n = pr[0]) { const [a, b] = ends(pr[1]); legs.push([pr[1], pr[1].b === n ? Nav.cut(pr[1].p, a, b) : Nav.cut(pr[1].p, b, a)]); }
      const [sa, sb] = ends(S.e); legs.push([S.e, Nav.cut(S.e.p, S, n === S.e.a ? sa : sb)]); legs.reverse(); }
    const p = [], turns = []; let L = 0, last = null;
    for (const [e, g] of legs) {
      const start = p.length;
      for (let i = 0; i < g.length; i += 2) { const m = p.length; if (m) { const s = Math.hypot(g[i] - p[m - 2], g[i + 1] - p[m - 1]); if (s < .05) continue; L += s; } p.push(g[i], g[i + 1]); }
      if (start && p.length > start) turns.push({ i: start - 2, name: e.n, c: e.c, from: last }); if (p.length > start) last = e.n; }
    const r = { p, len: L, turns: [] }, cum = [0]; for (let i = 2; i < p.length; i += 2) cum.push(cum[cum.length - 1] + Math.hypot(p[i] - p[i - 2], p[i + 1] - p[i - 1]));
    const at = s => { let k = 1; while (k < cum.length - 1 && cum[k] < s) k++; const u = cum[k] - cum[k - 1], t = u ? Math.max(0, Math.min(1, (s - cum[k - 1]) / u)) : 0, i = 2 * k; return [p[i - 2] + t * (p[i] - p[i - 2]), p[i - 1] + t * (p[i + 1] - p[i - 1])]; };
    for (const t of turns) { const s = cum[t.i / 2], A = at(s - 14), B = [p[t.i], p[t.i + 1]], C = at(s + 14);
      let a = (Math.atan2(C[0] - B[0], C[1] - B[1]) - Math.atan2(B[0] - A[0], B[1] - A[1])) * 180 / Math.PI; a = ((a + 540) % 360) - 180;
      if (Math.abs(a) < 38) continue; const pv = r.turns[r.turns.length - 1]; if (pv && s - pv.s < 10) continue;
      r.turns.push({ s, a, name: t.name, steps: t.c === 'steps' }); }
    return r; }
  mallDist(x, y) { const m = this.mall; let inside = false;
    for (let i = 0, j = m.length - 2; i < m.length; j = i, i += 2) if ((m[i + 1] > y) !== (m[j + 1] > y) && x < (m[j] - m[i]) * (y - m[i + 1]) / (m[j + 1] - m[i + 1]) + m[i]) inside = !inside;
    return inside ? 0 : Nav.proj(m, x, y).d; }
}
if (typeof module !== 'undefined') module.exports = Nav;
