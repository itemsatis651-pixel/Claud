const $ = i => document.getElementById(i), cv = $('cv'), g = cv.getContext('2d'), KEY = 'atlaspark-yuruyus';
let nav, pos = null, route = null, prog = 0, offN = 0, follow = true, picking = false, heading = null, lastTurn = -1, vibr = -1, ready = false, watch = null, wake = null;
let S = { mode: 'idle', start: null, trail: [] }; // mode: idle | go | there | back | home
try { S = { ...S, ...JSON.parse(localStorage.getItem(KEY)) }; } catch { }
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch { msg('Telefon başlangıç noktasını kaydedemedi. Uygulamayı kapatma.'); } };
const msg = t => { $('msg').textContent = t || ''; };
const m = d => d < 1000 ? Math.max(0, Math.round(d / 10) * 10) + ' m' : (d / 1000).toFixed(1).replace('.', ',') + ' km';
const walking = () => S.mode === 'go' || S.mode === 'back';
const dest = () => S.mode === 'back' ? S.start : nav.target;
const V = { x: 0, y: 0, z: .12 }; // merkez (metre), piksel/metre
let W = 0, H = 0, queued = false;
const draw = () => { if (!queued) { queued = true; requestAnimationFrame(paint); } };
const sx = x => W / 2 + (x - V.x) * V.z, sy = y => H / 2 - (y - V.y) * V.z;
function line(p, from = 0) { g.moveTo(sx(p[from]), sy(p[from + 1])); for (let i = from + 2; i < p.length; i += 2) g.lineTo(sx(p[i]), sy(p[i + 1])); }
function poly(ps, c) { g.fillStyle = c; g.beginPath(); for (const p of ps) { line(p); g.closePath(); } g.fill(); }
const ST = { motorway: ['#e39a7c', 14], trunk: ['#e9ab84', 13], primary: ['#f6cf7d', 12], secondary: ['#f9e3a4', 10], tertiary: ['#fff', 8], footway: ['#c9a58d', 2], path: ['#c9a58d', 2], steps: ['#b5563a', 2.5], cycleway: ['#c9a58d', 2], track: ['#cdb79c', 2.5], service: ['#fff', 4] };
const MAJOR = new Set(['motorway', 'trunk', 'primary', 'secondary', 'tertiary']);
function paint() {
  queued = false; if (!nav) return; const r = devicePixelRatio || 1; g.setTransform(r, 0, 0, r, 0, 0);
  g.fillStyle = '#eeebe2'; g.fillRect(0, 0, W, H); poly(nav.green, '#cfe3bf'); poly(nav.water, '#a9d3e8'); poly([nav.mall], '#e2572b');
  const hw = W / 2 / V.z, hh = H / 2 / V.z, by = new Map(), named = new Map();
  for (const e of nav.near(V.x - hw, V.y - hh, V.x + hw, V.y + hh)) { if (V.z < .09 && !MAJOR.has(e.c)) continue;
    by.has(e.c) ? by.get(e.c).push(e) : by.set(e.c, [e]);
    if (e.n && (V.z > .45 || (V.z > .13 && MAJOR.has(e.c)))) { const o = named.get(e.n); if (!o || e.len > o.len) named.set(e.n, e); } }
  g.lineJoin = g.lineCap = 'round';
  const order = Object.keys(ST).reverse(), rest = [...by.keys()].filter(c => !ST[c]);
  for (const casing of [1, 0]) for (const c of [...rest, ...order]) { const es = by.get(c); if (!es) continue; const [col, w] = ST[c] || ['#fff', 6]; if (casing && w < 4) continue;
    g.beginPath(); es.forEach(e => line(e.p)); g.strokeStyle = casing ? '#c6c1b4' : col; g.lineWidth = Math.max(w > 7 ? 2 : 1, w * V.z) + (casing ? 1.5 : 0); g.stroke(); }
  if (S.trail.length > 1) { g.beginPath(); S.trail.forEach((p, i) => i ? g.lineTo(sx(p[0]), sy(p[1])) : g.moveTo(sx(p[0]), sy(p[1]))); g.strokeStyle = '#7a5bb5'; g.lineWidth = 4; g.setLineDash([2, 8]); g.stroke(); g.setLineDash([]); }
  if (route) for (const [c, w] of [['#fff', 10], ['#1769d2', 6]]) { g.beginPath(); line(route.p); g.strokeStyle = c; g.lineWidth = w; g.stroke(); }
  g.font = '600 13px system-ui,sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; const used = [];
  for (const [n, e] of [...named].sort((a, b) => MAJOR.has(b[1].c) - MAJOR.has(a[1].c) || b[1].len - a[1].len)) {
    const k = Math.floor(e.p.length / 4) * 2, x = sx((e.p[k] + e.p[k - 2] || 2 * e.p[k]) / 2), y = sy((e.p[k + 1] + e.p[k - 1] || 2 * e.p[k + 1]) / 2), w = g.measureText(n).width;
    if (x < 0 || y < 0 || x > W || y > H || used.some(u => Math.abs(u[0] - x) < (u[2] + w) / 2 + 8 && Math.abs(u[1] - y) < 20)) continue;
    used.push([x, y, w]); if (used.length > 28) break; g.strokeStyle = '#fffd'; g.lineWidth = 4; g.strokeText(n, x, y); g.fillStyle = '#4a463c'; g.fillText(n, x, y); }
  const pin = (p, c, t) => { const x = sx(p[0]), y = sy(p[1]); g.fillStyle = c; g.strokeStyle = '#fff'; g.lineWidth = 3; g.beginPath(); g.arc(x, y, 9, 0, 7); g.fill(); g.stroke(); g.font = '700 14px system-ui,sans-serif'; g.strokeStyle = '#fff'; g.lineWidth = 5; g.strokeText(t, x, y - 20); g.fillText(t, x, y - 20); };
  pin(nav.target, '#b83a12', 'Atlaspark AVM'); if (S.start) pin(S.start, '#0f5c4d', 'Başlangıç');
  if (pos) { const x = sx(pos.x), y = sy(pos.y); g.fillStyle = '#1769d226'; g.beginPath(); g.arc(x, y, Math.max(12, pos.acc * V.z), 0, 7); g.fill();
    if (heading !== null) { g.save(); g.translate(x, y); g.rotate(heading * Math.PI / 180); g.fillStyle = '#1769d2'; g.beginPath(); g.moveTo(0, -22); g.lineTo(9, -7); g.lineTo(-9, -7); g.fill(); g.restore(); }
    g.fillStyle = '#1769d2'; g.strokeStyle = '#fff'; g.lineWidth = 3; g.beginPath(); g.arc(x, y, 9, 0, 7); g.fill(); g.stroke(); }
}
function size() { const b = $('mapbox').getBoundingClientRect(), r = devicePixelRatio || 1; W = b.width; H = b.height; cv.width = W * r; cv.height = H * r; draw(); }
function fit(ps) { let a = 1e9, b = 1e9, c = -1e9, d = -1e9; for (let i = 0; i < ps.length; i += 2) { a = Math.min(a, ps[i]); c = Math.max(c, ps[i]); b = Math.min(b, ps[i + 1]); d = Math.max(d, ps[i + 1]); }
  V.x = (a + c) / 2; V.y = (b + d) / 2; V.z = Math.min(1.2, (W - 70) / (c - a + 1), (H - 110) / (d - b + 1)); draw(); }
function setFollow(v) { follow = v; $('me').classList.toggle('on', v); if (v && pos) { V.x = pos.x; V.y = pos.y; draw(); } }

function reroute(show) { lastTurn = vibr = -1; offN = 0; prog = 0; route = walking() && pos ? nav.route([pos.x, pos.y], dest()) : null;
  if (walking() && pos && !route) msg('Buradan yol bulunamadı. Oku takip et; harita yalnızca Sultanbeyli ve yakın çevresini kapsıyor.'); else msg(poor());
  if (route && show) { fit(route.p); follow = false; $('me').classList.remove('on'); } ui(); }
const poor = () => pos && pos.acc > 60 ? `GPS zayıf (±${Math.round(pos.acc)} m). Açık alana çık.` : '';
function locate(p) {
  const c = p.coords, [x, y] = nav.xy(c.longitude, c.latitude); const first = !pos;
  pos = { x, y, acc: c.accuracy, t: Date.now() }; if (c.heading != null && !isNaN(c.heading) && c.speed > .6) heading = c.heading;
  $('go').disabled = false; $('pick').hidden = true; step(first); }
function step(first) {
  const { x, y, acc } = pos; let m1 = poor();
  if (S.mode === 'idle' && nav.snap(x, y) === null) m1 = 'Bu uygulamanın haritası Sultanbeyli ve yakın çevresi için. Şu an haritanın dışındasın.';
  if (walking()) {
    const l = S.trail[S.trail.length - 1]; if (acc < 40 && (!l || Math.hypot(l[0] - x, l[1] - y) > 12)) { S.trail.push([Math.round(x), Math.round(y)]); save(); }
    const near = S.mode === 'go' ? Math.min(nav.mallDist(x, y), Math.hypot(x - nav.target[0], y - nav.target[1])) : Math.hypot(x - S.start[0], y - S.start[1]);
    if (acc <= 60 && near < 30) { S.mode = S.mode === 'go' ? 'there' : 'home'; route = null; save(); navigator.vibrate?.([200, 100, 200]); }
    else if (!route) return reroute(first);
    else { const s = Nav.proj(route.p, x, y); prog = s.at; if (s.d > Math.max(40, acc) && acc < 60) { if (++offN >= 3) return reroute(false); } else offN = 0; } }
  msg(m1); if (follow) { V.x = x; V.y = y; if (first) V.z = .7; } ui(); }
function ui() {
  const M = S.mode, w = walking(); $('go').hidden = M !== 'idle'; $('back').hidden = !(M === 'go' || M === 'there'); $('fwd').hidden = M !== 'back' && M !== 'home'; $('end').hidden = M === 'idle'; $('stat').hidden = !(w && route);
  $('back').textContent = 'Başladığımız yere geri dön'; $('arrow').toggleAttribute('hidden', !(w && pos));
  let a = "Atlaspark AVM'ye yürü, sonra geri dön", b = 'Başlayınca bulunduğun yer kaydedilir.';
  if (M === 'there') { a = "Atlaspark AVM'ye geldin"; b = 'Dönüş için aşağıdaki düğmeye bas.'; }
  if (M === 'home') { a = 'Başladığın yere döndün'; b = 'Yürüyüş tamamlandı.'; }
  if (M === 'idle' && pos) b = `AVM kuş uçuşu ${m(Math.hypot(pos.x - nav.target[0], pos.y - nav.target[1]))} uzakta.`;
  if (w) { const to = M === 'go' ? 'Atlaspark AVM' : 'başlangıç noktası'; a = 'Konum bekleniyor…'; b = 'Hedef: ' + to;
    if (pos) { const D = dest(); let tx = D;
      if (route) { const i = route.turns.findIndex(t => t.s > prog + 6), t = route.turns[i], rem = route.len - prog;
        const st = Nav.proj(route.p, pos.x, pos.y); let acc = 0; tx = D; const goal = prog + 25;
        for (let k = 2; k < route.p.length; k += 2) { const L = Math.hypot(route.p[k] - route.p[k - 2], route.p[k + 1] - route.p[k - 1]); if (acc + L >= goal) { const f = (goal - acc) / L; tx = [route.p[k - 2] + f * (route.p[k] - route.p[k - 2]), route.p[k - 1] + f * (route.p[k + 1] - route.p[k - 1])]; break; } acc += L; }
        if (st.d > 40) { a = 'Mavi çizgiye yönel'; tx = [st.x, st.y]; b = `Yol ${m(st.d)} uzakta`; }
        else if (t) { const d = t.s - prog, dir = Math.abs(t.a) > 150 ? 'geri dön' : (t.a > 0 ? 'sağa' : 'sola') + ' dön'; a = d < 20 ? 'Şimdi ' + dir : `${m(d)} sonra ${dir}`; b = (t.steps ? 'Merdiven' : t.name) || 'Hedef: ' + to; if (d < 25 && vibr !== i) { vibr = i; navigator.vibrate?.(150); } }
        else { a = 'Düz devam et'; b = `${m(rem)} sonra ${to}`; }
        $('dist').textContent = m(rem) + ' kaldı'; const min = Math.max(1, Math.round(rem / 75)), at = new Date(Date.now() + min * 6e4); $('eta').textContent = `${min} dk, varış ${at.getHours()}:${String(at.getMinutes()).padStart(2, '0')}`; }
      else { a = `Hedef ${m(Math.hypot(pos.x - D[0], pos.y - D[1]))} uzakta`; b = 'Oku takip et (kuş uçuşu yön)'; }
      const br = Math.atan2(tx[0] - pos.x, tx[1] - pos.y) * 180 / Math.PI; $('needle').setAttribute('transform', `rotate(${br - (heading ?? 0)} 26 26)`); } }
  $('main').textContent = a; $('sub').textContent = b; draw(); }

function fail(e) { if (pos) return;
  msg(e.code === 1 ? 'Konum izni kapalı. Telefon ayarlarından tarayıcıya konum izni ver ya da başlangıcı haritadan seç.' : 'GPS henüz konum bulamadı. Açık alana çık, birkaç dakika sürebilir.'); if (S.mode === 'idle') $('pick').hidden = false; }
function gps() { if (!navigator.geolocation) return fail({ code: 1 }); if (watch !== null) navigator.geolocation.clearWatch(watch); watch = navigator.geolocation.watchPosition(locate, fail, { enableHighAccuracy: true, maximumAge: 2000, timeout: 30000 }); }
async function awake() { try { if (walking() && document.visibilityState === 'visible') wake = await navigator.wakeLock?.request('screen'); } catch { } }
function compass() { const on = e => { let h = e.webkitCompassHeading; if (h == null && e.absolute && e.alpha != null) h = 360 - e.alpha; if (h == null) return; h += screen.orientation?.angle || 0;
    if (heading === null || Math.abs(((h - heading + 540) % 360) - 180) > 4) { heading = h % 360; if (nav) ui(); } };
  const add = () => { addEventListener('deviceorientationabsolute', on); addEventListener('deviceorientation', on); };
  if (window.DeviceOrientationEvent?.requestPermission) DeviceOrientationEvent.requestPermission().then(r => r === 'granted' && add()).catch(() => { }); else add(); }
let comp = false;
function begin(mode) { if (!comp) { comp = true; compass(); } S.mode = mode; save(); awake(); reroute(true); if (pos) step(false); }
$('go').onclick = () => { if (!pos) return; if (Date.now() - pos.t > 60000 && !pos.manual) { msg('Konum eski, yenileniyor. Birazdan tekrar bas.'); return gps(); }
  if (pos.acc > 100) return msg(`GPS henüz net değil (±${Math.round(pos.acc)} m). Açık alanda birkaç saniye bekleyip tekrar bas.`);
  S.start = [pos.x, pos.y]; S.trail = []; begin('go'); };
$('back').onclick = () => begin('back'); $('fwd').onclick = () => begin('go');
let sure = 0; $('end').onclick = () => { if (S.mode !== 'home' && Date.now() - sure > 4000) { sure = Date.now(); $('end').textContent = 'Silinsin mi? Tekrar bas'; setTimeout(() => $('end').textContent = 'Bitir', 4000); return; }
  $('end').textContent = 'Bitir'; S = { mode: 'idle', start: null, trail: [] }; route = null; save(); wake?.release?.(); msg(''); setFollow(true); pos ? step(false) : ui(); };
$('me').onclick = () => { setFollow(true); if (V.z < .5) V.z = .7; if (!pos) gps(); draw(); };
$('pick').onclick = () => { picking = true; msg('Haritada bulunduğun yere dokun.'); };
// Kaydırma ve yakınlaştırma
const pt = new Map(); let moved = 0;
cv.onpointerdown = e => { cv.setPointerCapture(e.pointerId); pt.set(e.pointerId, [e.offsetX, e.offsetY]); if (pt.size === 1) moved = 0; };
cv.onpointermove = e => { const o = pt.get(e.pointerId); if (!o) return; const n = [e.offsetX, e.offsetY], q = [...pt].find(([i]) => i !== e.pointerId)?.[1];
  moved += Math.hypot(n[0] - o[0], n[1] - o[1]); if (moved < 6) return; if (follow) setFollow(false);
  if (q) { zoom(Math.hypot(n[0] - q[0], n[1] - q[1]) / Math.max(1, Math.hypot(o[0] - q[0], o[1] - q[1])), (n[0] + q[0]) / 2, (n[1] + q[1]) / 2); V.x -= (n[0] - o[0]) / 2 / V.z; V.y += (n[1] - o[1]) / 2 / V.z; } else { V.x -= (n[0] - o[0]) / V.z; V.y += (n[1] - o[1]) / V.z; }
  pt.set(e.pointerId, n); draw(); };
cv.onpointerup = cv.onpointercancel = e => { pt.delete(e.pointerId); if (picking && moved < 6 && e.type === 'pointerup') { picking = false; pos = { x: V.x + (e.offsetX - W / 2) / V.z, y: V.y - (e.offsetY - H / 2) / V.z, acc: 10, t: Date.now(), manual: true }; $('go').disabled = false; msg('Yer seçildi. "Buradan başla"ya basabilirsin.'); ui(); } };
function zoom(f, x, y) { const z = Math.max(.03, Math.min(4, V.z * f)); V.x += (x - W / 2) * (1 / V.z - 1 / z); V.y -= (y - H / 2) * (1 / V.z - 1 / z); V.z = z; }
cv.onwheel = e => { e.preventDefault(); zoom(Math.exp(-e.deltaY / 400), e.offsetX, e.offsetY); draw(); };
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') { awake(); if (nav) gps(); } });
new ResizeObserver(size).observe($('mapbox'));

async function offline() { const o = $('off'); if (!('serviceWorker' in navigator)) { o.textContent = 'İnternetsiz kayıt desteklenmiyor'; return; }
  o.textContent = 'İnternetsiz kullanım hazırlanıyor…';
  try { await navigator.serviceWorker.register('sw.js'); await navigator.serviceWorker.ready; navigator.storage?.persist?.(); o.textContent = 'İnternetsiz kullanıma hazır'; o.classList.add('ok'); } catch { o.textContent = 'İnternetsiz kayıt başarısız, sayfayı yenile'; } }
(async () => { try { const r = await fetch('map.json'); if (!r.ok) throw 0; nav = new Nav(await r.json()); } catch { $('off').textContent = 'Harita yüklenemedi'; return msg('İlk açılışta internet gerekir. Bağlanıp sayfayı yenile.'); }
  size(); V.x = nav.target[0]; V.y = nav.target[1]; V.z = .5; ui(); gps(); awake(); offline(); })();
