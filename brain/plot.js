// Graphs for the chat and live talk: a formula read by its own little parser (never eval)
// and drawn as SVG paths on a 320 x 220 board.
// y = f(x): + - * / ^, brackets, sin cos tan asin acos atan sinh cosh tanh exp ln log sqrt abs, pi, e,
// and "2x" / "3(x+1)" / "sin x" the way people write them
const FN = { sin: Math.sin, cos: Math.cos, tan: Math.tan, asin: Math.asin, acos: Math.acos, atan: Math.atan, arcsin: Math.asin,
  arccos: Math.acos, arctan: Math.atan, sinh: Math.sinh, cosh: Math.cosh, tanh: Math.tanh, exp: Math.exp, ln: Math.log,
  log: Math.log10, sqrt: Math.sqrt, abs: Math.abs };
const WORDS = Object.keys(FN).concat(['pi', 'x', 'e']).sort((a, b) => b.length - a.length);
function formula(src) {
  const s = src.toLowerCase().replace(/\*\*/g, '^').replace(/\u03c0/g, 'pi').replace(/math\./g, '').replace(/\s+/g, '');
  const t = []; let i = 0;
  while (i < s.length) {
    const num = /^\d*\.?\d+/.exec(s.slice(i));
    if (num) { t.push(['n', +num[0]]); i += num[0].length; continue; }
    const name = WORDS.find(n => s.startsWith(n, i));
    if (name) { t.push([FN[name] ? 'f' : 'v', name]); i += name.length; continue; }
    if ('+-*/^(),'.includes(s[i])) { t.push(['o', s[i] === ',' ? '' : s[i]]); i++; continue; }
    if ('[{'.includes(s[i])) { t.push(['o', '(']); i++; continue; }
    if (']}'.includes(s[i])) { t.push(['o', ')']); i++; continue; }
    throw new Error('cannot read ' + s.slice(i));
  }
  let p = 0;
  const peek = () => t[p] || ['end'], is = (o) => peek()[0] === 'o' && peek()[1] === o;
  const starts = () => { const [k, v] = peek(); return k === 'n' || k === 'v' || k === 'f' || (k === 'o' && v === '('); };
  function expr() { let a = term(); while (is('+') || is('-')) { const o = t[p++][1], l = a, r = term(); a = o === '+' ? x => l(x) + r(x) : x => l(x) - r(x); } return a; }
  function term() {
    let a = unary();
    while (true) {
      if (is('*') || is('/')) { const o = t[p++][1], l = a, r = unary(); a = o === '*' ? x => l(x) * r(x) : x => l(x) / r(x); }
      else if (starts()) { const l = a, r = power(); a = x => l(x) * r(x); }           // 2x, 3(x+1), x sin x
      else return a;
    }
  }
  function unary() { if (is('-')) { p++; const a = unary(); return x => -a(x); } if (is('+')) { p++; return unary(); } return power(); }
  function power() { const b = call(); if (is('^')) { p++; const e = unary(); return x => Math.pow(b(x), e(x)); } return b; }
  function call() {
    const [k, v] = peek();
    if (k === 'f') { p++; const f = FN[v];
      if (is('^')) { p++; const e = unary(), a = call(); return x => Math.pow(f(a(x)), e(x)); }     // sin^2 x
      const a = is('(') ? atom() : power(); return x => f(a(x)); }
    return atom();
  }
  function atom() {
    const [k, v] = t[p++] || ['end'];
    if (k === 'n') return () => v;
    if (k === 'v') return v === 'x' ? x => x : v === 'pi' ? () => Math.PI : () => Math.E;
    if (k === 'o' && v === '(') { const a = expr(); if (is(')')) p++; return a; }
    throw new Error('unexpected ' + (v || k));
  }
  const f = expr(); if (p < t.length) throw new Error('left over: ' + t.slice(p).map(k => k[1]).join(''));
  return f;
}
const nice = span => { const r = Math.pow(10, Math.floor(Math.log10(span / 5))), m = span / 5 / r; return r * (m < 1.5 ? 1 : m < 3.5 ? 2 : m < 7.5 ? 5 : 10); };
const fmt = v => Math.abs(v) < 1e-9 ? '0' : Math.abs(v) >= 1000 || Math.abs(v) < .01 ? v.toExponential(0) : +v.toPrecision(3) + '';
const PLOTC = ['#8ecbff', '#ffb454', '#b48cff'];
const PLOTBOX = { W: 320, H: 220, L: 30, R: 10, T: 10, B: 22 };
// {error} or {grid (SVG), curves: [{d, color, tex, f, a, b}], x0, x1, y0, y1}
function plotShape(items) {
  const { W, H, L, R, T, B: Bm } = PLOTBOX, curves = [];
  for (const it of items) {
    try {
      const f = formula(it.expr), a = formula(it.from)(0), b = formula(it.to)(0);
      if (!isFinite(a) || !isFinite(b) || a === b) throw new Error('range');
      curves.push({ f, a: Math.min(a, b), b: Math.max(a, b), expr: it.expr });
    } catch (e) { console.warn('cannot plot', it, e.message); }
  }
  if (!curves.length) return { error: "couldn't read the formula" };
  const x0 = Math.min(...curves.map(c => c.a)), x1 = Math.max(...curves.map(c => c.b));
  const pts = curves.map(c => { const out = []; for (let i = 0; i <= 400; i++) { const x = c.a + (c.b - c.a) * i / 400; out.push([x, c.f(x)]); } return out; });
  const ys = pts.flat().map(p => p[1]).filter(isFinite).sort((p, q) => p - q);
  if (!ys.length) return { error: 'nothing to plot there' };
  let y0 = ys[Math.floor(ys.length * .02)], y1 = ys[Math.ceil(ys.length * .98) - 1];     // asymptotes don't flatten the rest
  if (y0 > 0 && y0 < (y1 - y0) * .5) y0 = 0; if (y1 < 0 && -y1 < (y1 - y0) * .5) y1 = 0;
  if (y1 - y0 < 1e-9) { y0 -= 1; y1 += 1; }
  const padY = (y1 - y0) * .08; y0 -= padY; y1 += padY;
  const sx = x => L + (x - x0) / (x1 - x0) * (W - L - R), sy = y => H - Bm - (y - y0) / (y1 - y0) * (H - T - Bm);
  let g = '<g class="ax">';
  const dx = nice(x1 - x0), dy = nice(y1 - y0);
  for (let v = Math.ceil(x0 / dx) * dx; v <= x1 + 1e-9; v += dx) g += `<line x1="${sx(v)}" y1="${T}" x2="${sx(v)}" y2="${H - Bm}" style="stroke:rgba(142,203,255,.07)"/><text x="${sx(v)}" y="${H - Bm + 12}" text-anchor="middle">${fmt(v)}</text>`;
  for (let v = Math.ceil(y0 / dy) * dy; v <= y1 + 1e-9; v += dy) g += `<line x1="${L}" y1="${sy(v)}" x2="${W - R}" y2="${sy(v)}" style="stroke:rgba(142,203,255,.07)"/><text x="${L - 4}" y="${sy(v) + 3}" text-anchor="end">${fmt(v)}</text>`;
  const ax = Math.min(Math.max(0, y0), y1), ay = Math.min(Math.max(0, x0), x1);
  g += `<line x1="${L}" y1="${sy(ax)}" x2="${W - R}" y2="${sy(ax)}"/><line x1="${sx(ay)}" y1="${T}" x2="${sx(ay)}" y2="${H - Bm}"/></g>`;
  return { grid: g, x0, x1, y0, y1, curves: pts.map((ps, k) => {
    let d = '', pen = false, last = null;
    for (const [x, y] of ps) {
      const ok = isFinite(y) && y > y0 - (y1 - y0) * 3 && y < y1 + (y1 - y0) * 3 && !(last !== null && Math.abs(y - last) > (y1 - y0) * 1.5);
      if (ok) { d += (pen ? 'L' : 'M') + sx(x).toFixed(1) + ' ' + Math.min(H + 40, Math.max(-40, sy(y))).toFixed(1); }
      pen = ok; last = isFinite(y) ? y : null;
    }
    const shown = curves[k].expr.replace(/\*/g, ' \\cdot ').replace(/sqrt\(([^()]*)\)/g, '\\sqrt{$1}').replace(/\^\(([^()]*)\)/g, '^{$1}')
      .replace(/\b(sin|cos|tan|sinh|cosh|tanh|exp|ln|log|arcsin|arccos|arctan)\b/g, '\\$1 ').replace(/\bpi\b/g, '\\pi ');
    return { d, color: PLOTC[k], tex: 'y = ' + shown, f: curves[k].f, a: curves[k].a, b: curves[k].b };
  }) };
}
