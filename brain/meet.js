/* Meeting Buddy: the first start, the flight through the app, and out of it onto the desktop.
   Loaded by settings.html, whose helpers it uses (S, O, $, esc, show, set, act, links).
   The orb is the desktop pet's own (pet.py Orb.render): the same shader, noise, clock and eyes,
   so at the end the real one can take its place without a jump. Nothing here runs, draws or
   makes a sound until meet() starts it, and it all stops with it. */
'use strict';
const Meet = (() => {
// ── What it says. meet/<name>.mp3 is the same line, spoken; one that's missing is only written. ──
const LINES = {
  hi: 'Oh. Hi.', me: 'I\u2019m Buddy. I live on your computer now.', promise: 'I run right here on your PC. No account, no subscription.',
  you: 'And you are?', nice: 'Nice to meet you.', offer: 'Want to see where everything is?', again: 'Oh. You\u2019re back!',
  look: 'First, let\u2019s see what we\u2019re working with.', hwbig: 'Ooh. That\u2019s a nice graphics card.', hwmid: 'That\u2019s a decent graphics card. I can work with that.',
  hw6: 'Looks like I\u2019ve got 6 gigabytes of graphics memory to play with.',
  hwcpu: 'No big graphics card in here. That\u2019s fine, I\u2019ll just think a little slower.', need: 'I need a brain, and I\u2019d like a proper voice. One button gets me both.',
  brain: 'I need a brain. That button gets me one.', wait: 'That takes a few minutes. Want to look around while we wait?', got: 'And there\u2019s already a brain in here. Nice.', closed: 'There\u2019s already a brain in here. It just needs LM Studio open.', voice: 'I\u2019d only like a proper voice.', offline: 'Hm. That didn\u2019t work. We can try again later, under Set up.',
  chat: 'Ask me things. Show me things. Occasionally, question my judgement.', live1: 'In Live talk, I can sometimes finish your\u2026', live2: '\u2026sentences.',
  people: 'Apparently, one of me wasn\u2019t enough.', memory: 'What I remember about you lands here. You can change it, or make me forget.',
  laptop: 'I can use your apps, too. You decide which ones.', images: 'I draw. You provide the questionable ideas.',
  desk1: 'And if you\u2019re good with a soldering iron\u2026', desk2: '\u2026I could get a body.', body: 'And that\u2019s my body. Best present ever.', unplugged: 'This page is for my body. It\u2019s unplugged right now, so I\u2019ll just float.',
  enough: 'Enough about me.', more: 'Oh, one more thing.', stay: 'I don\u2019t actually have to stay in here.', fair: 'Fair enough. One thing, though.',
  here: 'I\u2019ll be down here if you need me.', stays: 'So, what\u2019s up?', still: 'I still need a brain, though. That\u2019s this button.', cookie: 'Finally.'};
// The modes' colours (pet.py LOOKS), softened as it does (state(), hue).
const HUE = {normal: [.6,.35,1], sprocket: [1,.45,.05], winston: [.05,.5,1], coach: [1,.05,0], zen: [.15,1,.35], noir: [1,.55,.2]};
const soft = c => c.map(v => v + (1 - v) * .28);
const SHAPE = {normal: [24,22,0,0], focus: [26,11,0,2], happy: [26,20,0,-1], sleepy: [24,4,0,6], sad: [22,18,0,2], surprised: [28,26,0,0], squint: [26,8,0,1], curious: [24,22,0,-1], love: [24,22,0,0], drowsy: [24,10,0,4]};
const CARVE = {happy: 1, focus: 2, sad: 3, love: 4, drowsy: 6};
const W = 120, H = 142, R = 35, CY = 58, PAD = 26;             // the pet's window and orb, in its own pixels; PAD: room to stretch
const wide = () => innerWidth, tall = () => innerHeight;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), now = () => performance.now();
const store = (k, v) => { try{ if(v === undefined) return localStorage.getItem('meet.' + k); localStorage.setItem('meet.' + k, v) }catch(e){ return null } };

let run = 0, el = null, orb = null, raf = 0, beat = 0, mute = store('mute') === '1', calm = store('calm') === null ? matchMedia('(prefers-reduced-motion:reduce)').matches : store('calm') === '1';
let paused = false, skip = false, mouse = null, target = null, side = 'right', clock = 0, clockAt = 0, petOk = null, name = '';
// Where the orb is and how it feels.
const B = {x: 0, y: 0, r: R, body: 1, lid: 1, sq: 0, ang: 0, ex: 'normal', aim: null, level: 0, hue: soft(HUE.normal), to: null, show: true, glow: 0, think: 0};
const F = {w: 24, h: 22, dx: 0, dy: 0, talk: 0, sx: 1, sy: 1, look: [0,0], nextLook: 0, nextBlink: 0, blink: -1};

// ── The orb: pet.py's render(), as a shader. ──
const FS = `precision highp float;
uniform vec2 res; uniform float s, t, bob, energy, think, glow, carve, body; uniform vec3 hue; uniform vec4 eL, eR, mouth; uniform sampler2D noise;
float n1(vec2 p){ return texture2D(noise, (p + .5) / 128.).r; } float n2(vec2 p){ return texture2D(noise, (p + .5) / 128.).g; }
vec3 field(vec2 u){ float f1 = n1((u*1.1 + vec2(t*.03, -t*.02))*18.), f2 = n2((u*1.6 - vec2(t*.022, t*.031))*18. + vec2(9., 4.));
  vec3 tint = mix(vec3(.22,.46,.86), vec3(.50,.33,.92), f2)*.55 + hue*.45; return .012 + tint*pow(f1, 2.1)*.85 + hue*.1; }
float box(vec2 q, vec2 b, float r){ vec2 d = abs(q) - b + r; return length(max(d, 0.)) + min(max(d.x, d.y), 0.) - r; }
float cut(vec2 P, vec2 A, vec2 C, vec2 K){ vec2 n = normalize(vec2(A.y - C.y, C.x - A.x)); if(dot(K - A, n) < 0.) n = -n; return dot(P - A, n); }
float eye(vec2 P, vec4 e, float left){
  vec2 c = vec2(e.x, -e.y); float w = e.z, h = e.w, top = c.y + h*.5;
  if(carve > 3.5 && carve < 4.5){ float r = w/4.*(1. + .08*sin(t*12.)), y0 = c.y + r/2. + 1.; float d = min(length(P - vec2(c.x - r, y0)), length(P - vec2(c.x + r, y0))) - r;
    float low = y0 - 2.5*r - 2., rise = y0 - 1. - low; return min(d, max((abs(P.x - c.x)*rise - (P.y - low)*2.*r)/length(vec2(rise, 2.*r)), P.y - (y0 - 1.))); }
  float d = box(P - c, vec2(w, h)*.5, min(w, h)/3.);
  if(carve > .5 && carve < 1.5 && h > 8.) d = max(d, -(length(P - vec2(c.x, c.y - .75*h)) - .6667*w));
  else if(carve > 1.5 && carve < 2.5){ float ix = c.x + left*w*.5; d = max(d, cut(P, vec2(c.x, top), vec2(ix, c.y), vec2(ix, top))); }
  else if(carve > 2.5 && carve < 3.5){ float ox = c.x - left*w*.5; d = max(d, cut(P, vec2(c.x + left*w/6., top), vec2(ox, c.y), vec2(ox, top))); }
  else if(carve > 5.5) d = max(d, P.y - (top - h/3.));
  return d; }
void main(){
  vec2 q = vec2(gl_FragCoord.x, res.y - gl_FragCoord.y) - ${PAD}.*s; float r = ${R}.*s; vec2 c = vec2(${W/2}., ${CY}. + bob)*s, p = (q - c)/r; float d = length(p);
  float inside = clamp((1. - d)*r + .5, 0., 1.);
  float gl = exp(-max(d - 1., 0.)*r*.16)*(.22 + .35*energy + .12*think + glow)*step(.98, d);
  float edge = min(min(q.x, q.y) + ${PAD}.*s, min(res.x - gl_FragCoord.x, gl_FragCoord.y)); gl *= clamp(edge/(14.*s), 0., 1.);
  float sd = length(vec2(p.x, (q.y - (c.y + r*.95 - bob*s*.6))/(r*.33)));
  float sh = clamp(.28*exp(-max(sd - .55, 0.)*3.2), 0., .28)*(1. - inside)*body*clamp(edge/(14.*s), 0., 1.);
  float ao = clamp(gl + sh, 0., .85); vec3 co = hue*(gl/max(ao, 1e-4));
  vec4 o = vec4(co, ao);
  if(d < 1.02){
    float k0 = min(d, .999), h = sqrt(1. - k0*k0), k = .23*(1. - h) + .04;
    vec3 refr = vec3(field(p - p*(k + .018)*1.6).r, field(p - p*k*1.6).g, field(p - p*(k - .018)*1.6).b)*1.7;
    float sw = n2((p*2.4 + vec2(t*.22*(1. + 2.5*think), -t*.17))*14.);
    vec3 inner = hue*pow(sw, 2.2)*(.22 + .7*energy + .3*think);
    float fr = pow(1. - h, 2.4), ang = atan(-p.y, p.x);
    vec3 film = .5 + .5*cos(6.2831*(fr*1.2 + ang*.159 + t*.05) + vec3(0., 2.07, 4.15)), rim = (hue*.45 + film*.55)*fr*.95;
    vec2 P = vec2(p.x, -p.y)*50.; float px = 50./r, de = min(eye(P, eL, 1.), eye(P, eR, -1.));
    if(mouth.z > 0.) de = min(de, box(P - vec2(mouth.x, -mouth.y), mouth.zw*.5, min(mouth.z, mouth.w)*.5));
    float lit = clamp(.5 - de/(2.*px), 0., 1.);
    vec3 face = (vec3(.95,.97,1.)*.78 + hue*.22)*lit*1.05 + hue*exp(-max(de, 0.)*.3)*.42;
    vec3 L1 = normalize(vec3(-.45,.62,.64)), L2 = normalize(vec3(.5,-.45,.7)); vec3 nr = vec3(p.x, -p.y, h);
    float sp = pow(max(-L1.z + 2.*dot(L1, nr)*h, 0.), 22.)*.55 + pow(max(-L2.z + 2.*dot(L2, nr)*h, 0.), 16.)*.16;
    vec3 g = pow(clamp((refr*.5 + inner*(1. - lit) + rim + sp)*body + face, 0., 1.), vec3(.92));
    float ai = (.86 + .14*fr)*mix(clamp(max(lit, exp(-max(de, 0.)*.3)*.42), 0., 1.), 1., body), a = inside*ai + (1. - inside)*ao;
    o = vec4((g*inside*ai + co*(1. - inside)*ao)/max(a, 1e-4), a);
  }
  gl_FragColor = vec4(clamp(o.rgb, 0., 1.)*o.a, o.a);
}`;
// The size it's drawn at. While it grows or flies that only changes in steps, and the page scales the
// rest: a canvas that got a new size every frame was a good part of the stutter.
const sharp = () => B.still || !B.to ? B.r : Math.ceil(B.r/18)*18;
// No WebGL here: a plainer one, but the same face.
function plainOrb(cv){
  const g = cv.getContext('2d');
  return {cv, end(){}, draw(t, f, bob){
    const d = devicePixelRatio || 1, s = sharp()/R, w = Math.round((W + 2*PAD)*s*d), h = Math.round((H + 2*PAD)*s*d); cv.width = w; cv.height = h; cv.style.width = w/d + 'px'; cv.style.height = h/d + 'px';
    const c = a => `rgba(${B.hue.map(v => Math.round(v*255))},${a})`, at = (r0, x, y, r1, ...st) => { const q = g.createRadialGradient(x, y, r0, x, y, r1); st.forEach(([p, k]) => q.addColorStop(p, k)); return q };
    g.scale(s*d, s*d); g.translate(PAD + W/2, PAD + CY + bob);
    g.globalAlpha = clamp(.7 + B.glow*3, 0, 1); g.fillStyle = at(R*.9, 0, 0, R*1.6, [0, c(.4)], [1, c(0)]); g.fillRect(-W, -H, 2*W, 2*H);
    g.globalAlpha = B.body; g.beginPath(); g.arc(0, 0, R, 0, 7); g.fillStyle = at(0, -R*.35, -R*.5, R*1.7, [0, c(.75)], [.35, '#231a44'], [.8, '#0f0b1f'], [1, c(.6)]); g.fill(); g.lineWidth = 1; g.strokeStyle = 'rgba(255,255,255,.3)'; g.stroke();
    g.globalAlpha = 1; g.fillStyle = '#eef3ff'; g.shadowColor = c(1); g.shadowBlur = 8*d; const u = R/50;
    for(const [x, y, ew, eh] of [f.L, f.R]){ g.beginPath(); g.save(); g.translate(x*u, y*u);
      if(B.ex === 'happy'){ g.lineWidth = 4*u; g.lineCap = 'round'; g.strokeStyle = '#eef3ff'; g.arc(0, eh*u*.35, ew*u*.42, Math.PI*1.15, Math.PI*1.85); g.stroke() } else { g.roundRect(-ew*u/2, -eh*u/2, ew*u, eh*u, Math.min(ew, eh)*u/3); g.fill() } g.restore() }
    if(f.mouth[2]){ const [x, y, mw, mh] = f.mouth; g.beginPath(); g.roundRect((x - mw/2)*u, (y - mh/2)*u, mw*u, mh*u, Math.min(mw, mh)*u/2); g.fill() } }};
}
function makeOrb(){
  const cv = el.querySelector('#m-orb'), gl = cv.getContext('webgl', {premultipliedAlpha: true, antialias: false, powerPreference: 'low-power'});
  if(!gl) return plainOrb(cv);
  const sh = (k, src) => { const x = gl.createShader(k); gl.shaderSource(x, src); gl.compileShader(x); if(!gl.getShaderParameter(x, gl.COMPILE_STATUS)) console.error(gl.getShaderInfoLog(x)); return x };
  const pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, 'attribute vec2 v; void main(){ gl_Position = vec4(v, 0., 1.); }')); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(pr); gl.useProgram(pr);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1, 3,-1, -1,3]), gl.STATIC_DRAW);
  const at = gl.getAttribLocation(pr, 'v'); gl.enableVertexAttribArray(at); gl.vertexAttribPointer(at, 2, gl.FLOAT, false, 0, 0);
  const u = {}; ['res','s','t','bob','energy','think','glow','carve','body','hue','eL','eR','mouth'].forEach(k => u[k] = gl.getUniformLocation(pr, k));
  gl.bindTexture(gl.TEXTURE_2D, gl.createTexture()); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, 1, 1, 0, gl.RGB, gl.UNSIGNED_BYTE, new Uint8Array([110, 110, 0]));
  const im = new Image(); im.onload = () => { gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, im); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR) }; im.src = '/orb.png';
  return {cv, end(){ const x = gl.getExtension('WEBGL_lose_context'); if(x) x.loseContext() },
    draw(t, f, bob){
      const d = devicePixelRatio || 1, s = sharp() / R, w = Math.round((W + 2*PAD)*s*d), h = Math.round((H + 2*PAD)*s*d);
      if(cv.width !== w || cv.height !== h){ cv.width = w; cv.height = h; cv.style.width = w/d + 'px'; cv.style.height = h/d + 'px'; gl.viewport(0, 0, w, h) }
      gl.uniform2f(u.res, w, h); gl.uniform1f(u.s, s*d); gl.uniform1f(u.t, t); gl.uniform1f(u.bob, bob); gl.uniform1f(u.energy, B.energy || 0); gl.uniform1f(u.think, B.think); gl.uniform1f(u.glow, B.glow);
      gl.uniform1f(u.carve, CARVE[B.ex] || 0); gl.uniform1f(u.body, B.body); gl.uniform3fv(u.hue, B.hue); gl.uniform4fv(u.eL, f.L); gl.uniform4fv(u.eR, f.R); gl.uniform4fv(u.mouth, f.mouth);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }};
}
// ── The eyes: pet.py Face.step(). ──
function face(n, dt){
  const t = SHAPE[B.ex] || SHAPE.normal, k = 1 - Math.pow(.7, dt*30);
  let aim = B.aim;
  if(!aim && mouse){ const dx = mouse[0] - B.x, dy = mouse[1] - B.y; if(Math.hypot(dx, dy) < 420) aim = [clamp(dx/28, -7, 7), clamp(dy/40, -3.5, 3.5)] }
  if(!aim && n > F.nextLook){ F.nextLook = n + 1200 + Math.random()*3000; F.look = Math.random() < .45 ? [0,0] : [Math.random()*14 - 7, Math.random()*6 - 3] }
  const [lx, ly] = aim || F.look;
  F.w += (t[0] - F.w)*k; F.h += (t[1] - F.h)*k; F.dx += (t[2] + lx - F.dx)*k; F.dy += (t[3] + ly - F.dy)*k;
  F.talk += (Math.min(1, B.level*1.4) - F.talk)*.5; F.sx += (1 - .05*F.talk - F.sx)*.4; F.sy += (1 + .22*F.talk - F.sy)*.4;
  let b = 0;
  if(F.blink < 0 && n > F.nextBlink && !B.still) F.blink = n;
  if(F.blink >= 0){ const p = (n - F.blink)/(F.slow || 160); if(p >= 1){ F.blink = -1; F.slow = 0; F.nextBlink = n + 2200 + Math.random()*3800 } else b = Math.sin(Math.PI*p) }
  const w = F.w*F.sx, h = Math.max(1.5, F.h*F.sy*(1 - b)*B.lid), y = F.dy - 2*F.talk, c = B.ex === 'curious';
  return {L: [-22 + F.dx, y, w, c ? h*1.08 : h], R: [22 + F.dx, c ? y + 2 : y, w, c ? h*.62 : h], mouth: F.talk > .03 ? [F.dx, y + 6, 8 + 4*F.talk, 1 + 5*F.talk] : [0,0,0,0]};
}
const blinkSlow = ms => { F.blink = now(); F.slow = ms };

// ── The loop: only while someone's being met. ──
let last = 0, lx = 0, ly = 0;
function frame(n){
  raf = requestAnimationFrame(frame);
  const dt = Math.min(.1, (n - last)/1000 || .016); last = n;
  if(B.to) B.to(n);
  const vx = (B.x - lx)/dt, vy = (B.y - ly)/dt, v = Math.hypot(vx, vy); lx = B.x; ly = B.y;
  if(!calm && B.to && v > 60){ B.ang = Math.atan2(vy, vx); B.sq += (Math.min(.26, v/7000) - B.sq)*Math.min(1, dt*18) }
  else if(B.wob){ const p = (n - B.wob)/1000; B.sq = -.2*Math.exp(-p*7)*Math.cos(p*24); if(p > .7){ B.wob = 0; B.sq = 0 } }
  B.energy = (B.energy || 0) + (B.level - (B.energy || 0))*.35;
  const t = clock + (n - clockAt)/1000, bob = calm ? 0 : Math.sin(t*1.7)*1.6, s = B.r/R, q = B.r/sharp(), f = face(n, dt), d = devicePixelRatio || 1;
  orb.draw(t, f, bob);
  let x = B.x - (W/2 + PAD)*s/q, y = B.y - (CY + PAD)*s/q;
  if(B.still){ x = Math.round(x*d)/d; y = Math.round(y*d)/d }
  orb.cv.style.transformOrigin = `${(W/2 + PAD)*s/q}px ${(CY + PAD)*s/q}px`;
  orb.cv.style.transform = `translate(${x}px,${y}px)` + (Math.abs(B.sq) > .003 ? ` rotate(${B.ang}rad) scale(${1 + B.sq},${1 - .8*B.sq}) rotate(${-B.ang}rad)` : '') + (q !== 1 ? ` scale(${q})` : '');
  orb.cv.style.opacity = B.show ? 1 : 0;
  const hat = el.querySelector('#m-hat'), worn = !!(S && S.xmas && S.config.hat); hat.hidden = !worn;                    // xmas.py: its corner is 1.16 and 1.64 radii off
  if(worn){ hat.style.transform = `translate(${B.x}px,${B.y + bob*s}px)` + (Math.abs(B.sq) > .003 ? ` rotate(${B.ang}rad) scale(${1 + B.sq},${1 - .8*B.sq}) rotate(${-B.ang}rad)` : '') + ` scale(${B.r/100}) translate(-116px,-164px)`; hat.style.opacity = B.show ? clamp(B.body*2 - 1, 0, 1) : 0 }
  placeSay();
}
class Gone extends Error {}
const alive = id => { if(id !== run) throw new Gone() };
// Time that stops when you pause, and ends early when you press Next (o.skip).
async function wait(ms, o = {}){
  const id = run; let left = ms, at = now();
  while(left > 0){ await new Promise(r => setTimeout(r, Math.min(left, 40))); alive(id); const n = now(); if(!paused && !busyCookie) left -= n - at; at = n; if(o.skip && skip) return true }
  return false;
}
const wait_ = wait;
const ease = p => p*p*(3 - 2*p);
function look(x, y){ const dx = x - B.x, dy = y - B.y, n = Math.hypot(dx, dy) || 1; B.aim = [7*dx/n, 4*dy/n] }
// A look, a step back, an arc, a little too far, and a wobble.
async function fly(x, y, o = {}){
  const id = run, r0 = B.r, r1 = o.r || r0, ax = B.x, ay = B.y, dx = x - ax, dy = y - ay, far = Math.hypot(dx, dy);
  if(calm){ B.show = false; await wait(180); B.x = x; B.y = y; B.r = r1; B.show = true; await wait(180); B.aim = null; return }
  if(far > 30 && !o.quick){ look(x, y); await wait(240); B.ang = Math.atan2(dy, dx); const t0 = now(); B.to = n => { const p = Math.min(1, (n - t0)/130); B.sq = -.13*p; B.x = ax - dx/far*9*p; B.y = ay - dy/far*9*p }; await wait(140) }
  const sx = B.x, sy = B.y, ux = x - sx, uy = y - sy, ms = o.ms || clamp(420 + far*.75, 480, 1250), up = (o.arc === undefined ? Math.min(130, far*.24) : o.arc), t0 = now();
  await new Promise(done => { B.to = n => { const p = Math.min(1, (n - t0)/ms), e = ease(p) + (o.soft ? 0 : .045*Math.sin(Math.PI*Math.max(0, (p - .7)/.3)));
    B.x = sx + ux*e; B.y = sy + uy*e - up*Math.sin(Math.PI*Math.min(1, e)); B.r = r0 + (r1 - r0)*ease(p); if(p >= 1 || id !== run){ B.to = null; done() } } });
  alive(id); B.x = x; B.y = y; B.r = r1; B.wob = o.soft ? 0 : now(); if(o.soft) B.sq = 0; B.ang = o.land ? -Math.PI/2 : B.ang; B.aim = null;
}
// ── Its voice: spoken lines if they're there, and only after a click (browsers insist; so would we). ──
let ac = null, an = null, src = null; const clips = {};
const wake = () => { if(!ac && window.AudioContext){ ac = new AudioContext(); an = ac.createAnalyser(); an.fftSize = 512; an.connect(ac.destination) } if(ac && ac.state === 'suspended') ac.resume() };
async function clip(id){ if(!(id in clips)) clips[id] = fetch('/meet/' + id + '.mp3').then(r => r.ok ? r.arrayBuffer() : Promise.reject()).then(b => ac.decodeAudioData(b)).catch(() => null); return clips[id] }
const hush = () => { if(src){ try{ src.stop() }catch(e){} src = null } B.level = 0 };
async function speak(id){
  hush(); if(mute || !ac || ac.state !== 'running') return 0;
  const b = await clip(id); if(!b || mute) return 0;
  src = ac.createBufferSource(); src.buffer = b; src.connect(an); const mine = src, buf = new Float32Array(an.fftSize); src.start();
  (function mouth(){ if(src !== mine) return; an.getFloatTimeDomainData(buf); let e = 0; for(const v of buf) e += v*v; B.level = Math.min(1, Math.sqrt(e/buf.length)*6); requestAnimationFrame(mouth) })();
  mine.onended = () => { if(src === mine){ src = null; B.level = 0 } };
  return b.duration*1000;
}
// A bite: a snap, then crumbs.
function crunch(soft){
  if(mute || !ac || ac.state !== 'running') return;
  const n = Math.round(ac.sampleRate*.24), b = ac.createBuffer(1, n, ac.sampleRate), a = b.getChannelData(0);
  for(let k = 0; k < 34; k++){ const at = k < 3 ? k*.008 : .012 + .2*Math.pow(Math.random(), 1.7), i0 = Math.round(at*ac.sampleRate), g = (k < 3 ? 1.3 : .3 + Math.random()*.7)*Math.exp(-at*5), f = 900 + Math.random()*3300, tau = .0012 + Math.random()*.004;
    for(let i = 0; i < ac.sampleRate*.02 && i0 + i < n; i++){ const t = i/ac.sampleRate; a[i0 + i] += g*Math.exp(-t/tau)*(Math.sin(6.283*f*t)*.6 + (Math.random()*2 - 1)*.7) } }
  const s = ac.createBufferSource(), g = ac.createGain(); s.buffer = b; g.gain.value = soft ? .09 : .16; s.connect(g); g.connect(ac.destination); s.start();
}
// ── What it says, in a bubble that stays with it. ──
const say_ = () => el.querySelector('#m-say');
function placeSay(){
  const b = say_(); if(!b.classList.contains('on')) return;
  const w = b.offsetWidth, h = b.offsetHeight, g = B.r + 16, foot = 58;
  const spots = {right: [B.x + g, B.y - h/2], left: [B.x - g - w, B.y - h/2], below: [B.x - w/2, B.y + g + 6*B.r/R], above: [B.x - w/2, B.y - g - h]};
  const [x, y] = spots[side]; b.style.transform = `translate(${clamp(x, 10, Math.max(10, wide() - w - 10))}px,${clamp(y, 10, Math.max(10, tall() - h - foot))}px)`;
}
async function say(id, o = {}){
  const id_ = run, b = say_(), text = o.text || LINES[id]; skip = false;
  b.querySelector('p').textContent = ''; b.querySelector('.m-b').innerHTML = ''; b.classList.add('on'); el.querySelector('#m-live').textContent = text;
  if(o.ex) B.ex = o.ex;
  const len = await speak(id); alive(id_);
  const t0 = now(), per = len ? clamp(len*.8/text.length, 12, 60) : 24;
  const p = b.querySelector('p'), rest = document.createElement('span'); rest.style.visibility = 'hidden';       // there from the start, unseen: the bubble doesn't grow with every letter
  if(calm) p.textContent = text;
  else for(let i = 1; i <= text.length; i++){ rest.textContent = text.slice(i); p.replaceChildren(text.slice(0, i), rest); if(!len) B.level = i % 3 ? .35 : .1; if(await wait(per, {skip: 1})) break }
  b.querySelector('p').textContent = text; if(!len) B.level = 0;
  if(o.ask) return;                                   // buttons come next, or the page's own
  el.querySelector('#m-next').classList.add('on');
  if(calm && !o.go) while(!skip){ await wait(100, {skip: 1}) }                    // without motion nothing moves on by itself
  else await wait(Math.max(0, len, text.length*48) - (now() - t0) + (o.gap === undefined ? 900 : o.gap), {skip: 1});
  if(skip) hush();
  skip = false;
}
const quiet = () => { say_().classList.remove('on'); el.querySelector('#m-next').classList.remove('on') };
function choose(list){              // [value, label, main]
  const id = run, box = say_().querySelector('.m-b'); el.querySelector('#m-next').classList.remove('on');
  return new Promise((ok, no) => {
    box.innerHTML = list.map(([v, l, m]) => `<button${m ? ' class="go"' : ''}>${esc(l)}</button>`).join('');
    box.querySelectorAll('button').forEach((b, i) => b.onclick = () => { box.innerHTML = ''; ok(list[i][0]) });
    box.querySelector('.go').focus({preventScroll: true}); const t = setInterval(() => { if(id !== run){ clearInterval(t); no(new Gone()) } else if(!box.children.length) clearInterval(t) }, 100);
  });
}
// ── The light: the app dims, what it's about doesn't. ──
function rect(){
  if(!target) return null;
  const e = target(); if(!e) return null;
  let r = e.getBoundingClientRect(), x = r.left, y = r.top; const f = e.ownerDocument !== document && $('chatf').getBoundingClientRect();
  if(f){ x += f.left; y += f.top } if(!r.width) return null;
  const m = $('main').getBoundingClientRect(), t = f ? y : Math.max(y, e.closest('main') ? m.top : 0), b = Math.min(y + r.height, tall() - 8);
  return {l: Math.max(4, x), t, r: Math.min(wide() - 4, x + r.width), b: Math.max(b, t + 20)};
}
function light(on){
  const s = el.querySelector('#m-spot'), r = on && rect(); s.classList.toggle('on', !!on);
  if(r) Object.assign(s.style, {left: r.l - 6 + 'px', top: r.t - 6 + 'px', width: r.r - r.l + 12 + 'px', height: r.b - r.t + 12 + 'px'});
  else if(on) Object.assign(s.style, {left: wide()/2 + 'px', top: tall() + 60 + 'px', width: '0px', height: '0px'});
}
const cross = (a, b) => Math.max(0, Math.min(a.r, b.r) - Math.max(a.l, b.l))*Math.max(0, Math.min(a.b, b.b) - Math.max(a.t, b.t));
// A place near the thing where neither the orb nor its bubble covers it.
function spot(r, prefer){
  const g = 58, bw = Math.min(290, wide() - 20), bh = 118, foot = 58, cx = (r.l + r.r)/2, cy = (r.t + r.b)/2; let best = null;
  const at = [['right', r.r + g, cy], ['left', r.l - g, cy], ['below', cx, r.b + g], ['above', cx, r.t - g], ['below', r.r - 70, r.b + g], ['above', r.r - 70, r.t - g], ['inside', r.r - 60, r.b - 60]];
  for(const [k, x0, y0] of at){
    const x = clamp(x0, 54, wide() - 54), y = clamp(y0, 56, tall() - foot - 52), o = {l: x - 44, t: y - 44, r: x + 44, b: y + 50};
    const says = {right: [x + 51, y - bh/2], left: [x - 51 - bw, y - bh/2], below: [x - bw/2, y + 56], above: [x - bw/2, y - 51 - bh]};
    for(const [d, [sx, sy]] of Object.entries(says)){
      const qx = clamp(sx, 10, wide() - bw - 10), qy = clamp(sy, 10, tall() - bh - foot), q = {l: qx, t: qy, r: qx + bw, b: qy + bh};
      const cost = cross(o, r)*3 + cross(q, r)*2 + cross(o, q)*15 + (Math.abs(qx - sx) + Math.abs(qy - sy))*8 + Math.hypot(x - cx, y - cy)*2 + (k === prefer ? -900 : 0);
      if(!best || cost < best.cost) best = {cost, x, y, d};
    }
  }
  return best;
}
const settle = () => new Promise(r => setTimeout(r, 90));
async function go(pane, find, o = {}){
  quiet(); show(pane); target = find; await settle();
  const e = find(); if(e && e.scrollIntoView && !e.closest('nav')) e.scrollIntoView({block: 'nearest'}); await settle();
  let r = rect(); if(!r){ target = () => links.find(a => a.dataset.p === pane); r = rect() || {l: 20, t: 20, r: 60, b: 60} }
  light(true); const p = spot(r, o.prefer); side = p.d;
  if(o.land && !calm && r.t > 150){ p.x = clamp(r.r - 90, 60, wide() - 60); p.y = r.t - R - 5; side = p.x > 360 ? 'left' : r.t > 240 ? 'above' : 'below' }
  if(o.peek && !calm && wide() > 640){                // round the edge of the window first, to see if it's all right
    await fly(wide() + 60, p.y, {soft: 1}); B.x = wide() + 14; B.aim = [-7, 0]; B.ex = 'curious'; await wait(620); B.ex = 'normal';
  }
  if(o.bounce && !calm){ await fly((B.x + p.x)/2, R + 2, {soft: 1, arc: 0, ms: 420}); B.ang = Math.PI/2; B.wob = now(); B.ex = 'surprised'; await wait(130); await fly(p.x, p.y, {quick: 1, arc: 0}); B.ex = 'normal'; return }
  await fly(p.x, p.y, {land: o.land, r: R});
}
addEventListener('resize', () => { if(!el || !el.classList.contains('on')) return; if(target && el.classList.contains('tour')){ light(true); const r = rect(); if(r && !B.to){ const p = spot(r); B.x = p.x; B.y = p.y; side = p.d } } else if(!B.to){ const p = middle(); B.x = p[0]; B.y = p[1] } });

// ── The desktop side (pet.py). ──
async function pet(act, more){
  try{ const r = await fetch('/api/pet', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Token': TOKEN}, body: JSON.stringify({act, w: innerWidth, h: innerHeight, dpr: devicePixelRatio || 1, ...more})}); return await r.json() }catch(e){ return {ok: false} }
}
async function borrow(){ const a = now(), p = await pet('in'); petOk = p.ok ? p : null; if(p.ok && !clockAt){ clock = p.t; clockAt = (a + now())/2 } return petOk }

// ── The four scenes. ──
const middle = () => [wide()/2, el.classList.contains('brain') ? 84 : tall()*.34];
const stage = k => { document.body.classList.toggle('touring', k === 'tour'); el.classList.remove('dark', 'tour', 'brain'); if(k) el.classList.add(...k.split(' ')) };
// Browsers play nothing before a click, so the first words went by unheard. It sleeps until you wake it.
const FIRST = ['hi', 'again', 'me', 'promise', 'you', 'nice', 'look', 'need', 'offer'];
async function asleep(){
  stage('dark'); target = null; side = 'below'; B.x = wide()/2; B.y = tall()*.34; wake(); await wait(150);
  if(ac) (async () => { for(const k of [...FIRST, ...Object.keys(LINES)]) await clip(k) })();                     // there before they're needed
  if(mute || !ac || ac.state === 'running') return false;
  Object.assign(B, {r: 50, body: .5, lid: 0, glow: -.12, ex: 'normal', aim: [0, 3], still: false, show: true, hue: soft(HUE.normal)}); F.nextBlink = 1e12;
  const b = say_(), box = b.querySelector('.m-b'), t0 = now(); skip = false; b.querySelector('p').textContent = 'zzz\u2026';
  box.innerHTML = '<button class="go">Wake Buddy</button>'; const w = box.firstChild; w.onclick = () => skip = true; b.classList.add('on'); w.focus({preventScroll: true});
  while(!skip){ if(!calm) B.glow = -.12 + .06*Math.sin((now() - t0)/900); await wait(30, {skip: 1}) }
  wake(); quiet(); box.innerHTML = ''; skip = false;
  for(let i = 0; i < 20 && ac.state !== 'running'; i++) await wait(30);
  return true;
}
async function awake(){
  const slept = await asleep();
  stage('dark'); target = null; side = 'below'; Object.assign(B, {x: wide()/2, y: tall()*.34, r: slept ? 50 : 40, body: slept ? .5 : 0, lid: 0, glow: slept ? -.12 : -.22, ex: 'normal', aim: [0,0], still: false, show: true, hue: soft(HUE.normal)});
  if(calm){ B.body = 1; B.lid = 1; B.glow = 0; B.r = 64 }
  else {
    const wait = ms => skip ? 0 : wait_(ms, {skip: 1}); skip = false;             // a click hurries it along
    const grow = (k, to, ms) => { const a = B[k], t0 = now(), id = run; return new Promise(ok => { const f = () => { const p = Math.min(1, (now() - t0)/ms); if(skip) { B[k] = to; return ok() } B[k] = a + (to - a)*ease(p); p < 1 && id === run && !skip ? requestAnimationFrame(f) : ok() }; f() }) };
    F.nextBlink = 1e12; await wait(slept ? 150 : 500); grow('glow', -.05, 900); await wait(slept ? 250 : 700);
    await grow('lid', .35, 420); await wait(260); await grow('lid', 0, 160); await wait(260); await grow('lid', 1, 260); await wait(380);     // eyes, slowly, then both
    F.blink = now(); await wait(420); grow('glow', 0, 700); grow('body', 1, 1200); await wait(800);                                          // the glass around them
    B.aim = [-7, 0]; await wait(560); B.aim = [7, -2]; await wait(560); B.aim = [0, 0]; B.ex = 'surprised'; await wait(420);                 // and there's somebody
    F.nextBlink = now() + 900; await fly(wide()/2, tall()*.34, {r: 66, arc: 0, ms: 700, quick: 1});
  }
  B.aim = null;
}
function askName(){
  const box = say_().querySelector('.m-b'), id = run; el.querySelector('#m-next').classList.remove('on');
  return new Promise((ok, no) => {
    box.innerHTML = '<input type="text" id="m-name" maxlength="40" placeholder="Your name (optional)" aria-label="Your name, optional" autocomplete="off" spellcheck="false"><button class="go">That\u2019s me</button>';
    const done = () => { const v = box.querySelector('input').value.trim(); box.innerHTML = ''; ok(v) };
    box.querySelector('button').onclick = done; const inp = box.querySelector('input'); inp.onkeydown = e => { if(e.key === 'Enter') done(); if(e.key !== 'Escape') e.stopPropagation() };
    inp.focus({preventScroll: true}); const t = setInterval(() => { if(id !== run){ clearInterval(t); no(new Gone()) } else if(!box.children.length) clearInterval(t) }, 100);
  });
}
async function hello(){
  await say('hi', {gap: 600}); B.ex = 'normal'; await say('me'); await say('promise');
  if(!(S.config.memory)) return;
  await say('you', {ask: 1, ex: 'curious'}); const n = await askName(); B.ex = 'normal';
  if(n){ name = n; fetch('/api/memory', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Token': TOKEN}, body: JSON.stringify({add: 'My name is ' + n})}).catch(() => {}); B.ex = 'happy'; await say('nice', {text: `Nice to meet you, ${n}.`, gap: 500}); B.ex = 'normal' }
}
// A brain: the Set up page's own controls, in here for a while.
async function brain(){
  const u = S.setup; if(u.chat && u.voice) return;
  stage('dark brain'); $('m-set').append($('su-body')); $('main').inert = true; side = wide() > 620 ? 'right' : 'below';
  await fly(wide() > 620 ? Math.max(70, wide()/2 - 220) : 60, 84, {r: 44, arc: 0});
  if(!u.busy && !u.error){
    await say('look', {gap: 400}); B.aim = [0, 5];
    const v = u.hw.vram, big = Math.round(v), id = 'hw' + big;
    if(u.mac ? u.hw.ram >= 15 : u.hw.card || !v) await say(u.mac ? 'hwmid' : v < 4.5 ? 'hwcpu' : LINES[id] ? id : v >= 7.5 ? 'hwbig' : 'hwmid', {gap: 500});
    B.aim = null;
    if(u.chat){ await say(/closed/.test(S.note || '') ? 'closed' : 'got', {gap: 400}); await say('voice', {ask: 1}) } else await say(u.voice ? 'brain' : 'need', {ask: 1});
  }
  const id = run; let was = '';
  for(;;){                         // until it's loading, there, or you'd rather not now
    alive(id); const s = S.setup, st = s.busy ? 'busy' : s.error ? 'error' : s.chat && (s.voice || was === 'busy') ? 'there' : 'idle';
    if(st === 'there') break;
    if(st !== was){ was = st;
      if(st === 'busy'){ B.ex = 'happy'; await say('wait', {ask: 1}); pick([['go', 'Show me around', 1], ['stay', 'I\u2019ll watch']]) }
      else if(st === 'error'){ B.ex = 'sad'; await say('offline', {ask: 1}); pick([['go', 'Go on', 1]]) }
      else pick([['go', 'Later', 1]]);
    }
    if(picked === 'go') break; if(picked === 'stay'){ picked = null; quiet() }
    await new Promise(r => setTimeout(r, 200));
  }
  const going = picked === 'go' && S.setup.busy; picked = null; B.ex = 'normal'; quiet(); $('su-home').append($('su-body')); $('main').inert = false; return going;
}
let picked = null;
const pick = l => { picked = null; choose(l).then(v => picked = v, () => {}) };

const nav = p => () => links.find(a => a.dataset.p === p && a.getBoundingClientRect().width);
const inChat = s => () => { try{ return $('chatf').contentDocument.querySelector(s) }catch(e){ return null } };
async function tour(){
  stage('tour'); $('main').inert = document.querySelector('aside').inert = true; const dots = n => el.querySelector('#m-dots').innerHTML = [...Array(7)].map((_, i) => `<b class="${i <= n ? 'on' : ''}"></b>`).join('');
  B.aim = null;
  dots(0); await go('chat', inChat('.bar, .type'), {prefer: 'above'}); await say('chat');
  dots(1); await go('live', () => $('live')); B.aim = [0, 0]; await say('live1', {gap: 350}); await say('live2', {ex: 'happy'}); B.ex = 'normal';
  dots(2); await go('personality', () => $('modes'), {bounce: 1}); const p = say('people', {gap: 1500});
  if(!calm) for(const [k, ex] of [['sprocket', 'happy'], ['winston', 'normal'], ['coach', 'focus'], ['zen', 'sleepy'], ['normal', 'normal']]){ if(await Promise.race([wait(430), p.then(() => true)]) === true) break; B.hue = soft(HUE[k]); B.ex = ex; B.wob = now(); B.ang = Math.PI/2 }
  await p; B.hue = soft(HUE.normal); B.ex = 'normal'; cookie(true);
  dots(3); await go('memory', () => $('facts'), {land: 1}); await say('memory');
  dots(4); await go('laptop', () => $('appslist'), {peek: 1}); await say('laptop');
  dots(5); await go('drawing', () => $('imgp').closest('.make') || $('imgp'), {prefer: 'below'}); await say('images', {ex: 'squint'}); B.ex = 'normal';
  dots(6);
  if(S.buddy_url){ await go('buddy', nav('buddy')); await (S.buddy_ok ? say('body', {ex: 'love'}) : say('unplugged')) }       // it has one, but is it there?
  else { await go('general', () => $('buddy').closest('.row')); await say('desk1', {gap: 350}); B.ex = 'surprised'; B.aim = [0, 1]; await say('desk2', {gap: 100});
    F.nextBlink = 1e12; await wait(1100, {skip: 1}); blinkSlow(520); await wait(900, {skip: 1}) }                   // the look
  B.ex = 'normal'; B.aim = null; quiet(); light(false); target = null; show('chat');
}
async function last_(){ const u = S.setup, none = !u.chat && !u.busy; if(none) show('setup'); await say(none ? 'still' : 'stays', {ex: none ? 'curious' : 'happy', gap: 900}); return false }
// Out of the window. The real one appears exactly where this one is, and this one goes.
async function out(short){
  stage('tour'); light(false); cookie(false); $('main').inert = document.querySelector('aside').inert = true; show('chat');
  const p = await borrow(), can = p && p.on && p.home, k = can && p.k, r = can ? p.r/k : R;
  let x = wide()/2, y = tall()*.45; side = 'left';
  if(short){ side = 'below'; await say('fair', {gap: 350}) } else { side = wide() > 520 ? 'left' : 'above'; await fly(x, y, {r: 46}); await say('enough', {gap: 250}); await wait(250); await say('more', {ex: 'curious', gap: 250}) }
  B.ex = 'normal';
  if(!can) return last_()
  let [hx, hy] = p.home; const dx = hx - B.x, dy = hy - B.y, q = Math.min(...[dx > 0 ? (wide() - r - 3 - B.x)/dx : dx < 0 ? (r + 3 - B.x)/dx : 9, dy > 0 ? (tall() - r - 8 - B.y)/dy : dy < 0 ? (r + 3 - B.y)/dy : 9].filter(v => v > 0), 1);
  const ex = clamp(B.x + dx*q, r + 3, wide() - r - 3), ey = clamp(B.y + dy*q, r + 3, tall() - r - 8), far = Math.hypot(dx, dy) || 1;
  look(hx, hy); await wait(600); B.aim = null; side = ex > wide()/2 ? 'left' : 'right'; await say('stay', {gap: 150});
  await fly(ex - dx/far*70, ey - dy/far*70, {r, soft: 1}); side = ex > wide()/2 ? 'left' : 'right'; quiet();
  if(!calm && q < 1){ look(hx, hy); await wait(200); await fly(ex, ey, {arc: 0, ms: 170, soft: 1, quick: 1}); B.ang = Math.atan2(dy, dx); B.sq = -.2; ring(ex + dx/far*r, ey + dy/far*r); B.ex = 'squint'; await wait(90); await fly(ex - dx/far*46, ey - dy/far*46, {arc: 0, ms: 260, quick: 1}); await wait(500); B.ex = 'focus'; await wait(500) }     // bonk; again, then
  B.ex = 'normal'; look(hx, hy); B.wob = 0; B.sq = 0; B.glow = 0; hush(); F.blink = -1; B.still = true; await wait(260);
  const s = 1/(k || 1), px = Math.round((B.x - W/2*r/R)*k)*s + W/2*r/R, py = Math.round((B.y - CY*r/R)*k)*s + CY*r/R; B.x = px; B.y = py; await wait(60);
  clearInterval(beat); const o = await pet('out', {x: B.x, y: B.y, face: [F.w, F.h, F.dx, F.dy], bubble: LINES.here});
  if(!o.ok){ B.still = false; return last_() }
  B.show = false; const wx = B.x, wy = B.y, id = run;
  if(!calm && q < 1){ await wait(700); ring(wx + dx/far*r, wy + dy/far*r) }                 // where it went through
  await wait(700 + (calm ? 0 : 500)); if(id === run) speak('here'); await wait(1700); return true;
}
function ring(x, y){ const r = document.createElement('i'); r.className = 'm-ring'; r.style.left = x + 'px'; r.style.top = y + 'px'; el.append(r); setTimeout(() => r.remove(), 900) }

// ── A cookie. ──
let busyCookie = false, eaten = false;
function cookie(on){ el.querySelector('#m-cookie').classList.toggle('on', !!on && !eaten) }
async function eat(){
  if(eaten || busyCookie || B.to || !B.show || B.body < 1) return; wake(); busyCookie = eaten = true; const id = run, c = el.querySelector('#m-cookie'), r = c.getBoundingClientRect(), was = {x: B.x, y: B.y, r: B.r, ex: B.ex, side}, talk = say_(), said = talk.classList.contains('on');
  const nap = ms => new Promise(ok => setTimeout(ok, ms)), glide = (x, y, ms) => new Promise(ok => { const a = B.x, b = B.y, t0 = now(); if(calm){ B.x = x; B.y = y; return ok() } B.to = n => { const p = Math.min(1, (n - t0)/ms), e = ease(p); B.x = a + (x - a)*e; B.y = b + (y - b)*e - 60*Math.sin(Math.PI*e); if(p >= 1 || id !== run){ B.to = null; B.wob = now(); ok() } } });
  hush(); talk.classList.remove('on'); B.ex = 'surprised'; look(r.left + 13, r.top + 13); await nap(450);
  c.classList.add('up'); await glide(clamp(r.left + 13, 60, wide() - 60), tall() - 74, 620); B.ex = 'happy';
  for(let i = 1; i <= 3; i++){ c.dataset.bite = i; crunch(i > 1); crumbs(B.x, B.y + 26); B.ang = Math.PI/2; B.wob = now(); await nap(330) }
  c.classList.remove('on'); B.ex = 'love'; B.aim = [0, 0]; B.glow = .25; await nap(500);
  const p = talk.querySelector('p'), old = p.textContent; side = B.x < wide()/2 ? 'right' : 'left'; p.textContent = LINES.cookie; talk.classList.add('mini', 'on'); const len = await speak('cookie'); await nap(Math.max(1300, len + 500));
  talk.classList.remove('mini', 'on'); p.textContent = old; B.glow = 0; B.aim = null;
  if(id === run){ await glide(was.x, was.y, 620); B.ex = was.ex; side = was.side; if(said) talk.classList.add('on') }
  busyCookie = false;
}
function crumbs(x, y){ for(let i = 0; i < 7; i++){ const c = document.createElement('i'); c.className = 'm-crumb'; c.style.left = x + 'px'; c.style.top = y + 'px'; c.style.setProperty('--x', Math.random()*70 - 35 + 'px'); c.style.setProperty('--y', 18 + Math.random()*40 + 'px'); el.append(c); setTimeout(() => c.remove(), 700) } }

// ── Start and end. ──
function build_(){
  el = document.createElement('div'); el.id = 'meet'; el.setAttribute('role', 'dialog'); el.setAttribute('aria-modal', 'true'); el.setAttribute('aria-label', 'Meeting Buddy');
  el.innerHTML = `<div id="m-spot"></div><div id="m-set"></div><button id="m-cookie" aria-label="A cookie" title=""><svg viewBox="0 0 26 26"><defs><mask id="mbite"><rect width="26" height="26" fill="#fff"/><circle class="b1" cx="22" cy="5" r="7"/><circle class="b2" cx="5" cy="6" r="8"/><circle class="b2" cx="14" cy="4" r="7"/></mask></defs><g mask="url(#mbite)"><circle cx="13" cy="13" r="12" fill="#c98b4a"/><circle cx="13" cy="12.300" r="11" fill="#dba463"/><g fill="#5a3520"><circle cx="8.500" cy="9" r="1.900"/><circle cx="16" cy="7.500" r="1.600"/><circle cx="18" cy="14" r="2"/><circle cx="11" cy="16.500" r="1.900"/><circle cx="6.500" cy="14.500" r="1.200"/><circle cx="14" cy="12" r="1.200"/></g></g></svg></button>
    <canvas id="m-orb" aria-hidden="true"></canvas><img id="m-hat" src="/hat.png" alt="" hidden><div id="m-say"><p aria-hidden="true"></p><div class="m-b"></div></div><div id="m-live" class="m-sr" aria-live="polite"></div>
    <div id="m-foot"><button id="m-mute"></button><button id="m-calm"></button><button id="m-pause"></button><span id="m-dots" aria-hidden="true"></span><button id="m-next">Next</button><button id="m-skip"></button></div>`;
  document.body.append(el);
  el.querySelector('#m-mute').onclick = () => { mute = !mute; store('mute', mute ? '1' : '0'); if(mute) hush(); foot() };
  el.querySelector('#m-calm').onclick = () => { calm = !calm; store('calm', calm ? '1' : '0'); foot() };
  el.querySelector('#m-pause').onclick = () => { paused = !paused; if(paused && ac) ac.suspend(); else if(ac) ac.resume(); foot() };
  el.querySelector('#m-next').onclick = () => { paused = false; foot(); skip = true };
  el.querySelector('#m-skip').onclick = () => leave();
  el.querySelector('#m-cookie').onclick = eat;
  el.addEventListener('pointerdown', e => { if(!paused) wake(); if(!e.target.closest('button,input,a,#m-set,#m-say')) skip = true });
  el.addEventListener('pointermove', e => mouse = [e.clientX, e.clientY]);
  addEventListener('keydown', e => { if(!el.classList.contains('on')) return; if(!paused) wake();
    if(e.key === 'Escape'){ e.preventDefault(); leave() } else if(e.key === 'ArrowRight') skip = true;
    else if((e.key === 'Enter' || e.key === ' ') && !e.target.closest('button,input,select,a,.flip')){ e.preventDefault(); skip = true } }, true);
}
function foot(){ const q = i => el.querySelector(i); q('#m-mute').textContent = mute ? 'Sound off' : 'Sound on'; q('#m-mute').setAttribute('aria-pressed', String(mute)); q('#m-calm').textContent = calm ? 'Animations off' : 'Animations on'; q('#m-calm').setAttribute('aria-pressed', String(calm)); q('#m-pause').textContent = paused ? 'Go on' : 'Pause'; q('#m-pause').setAttribute('aria-pressed', String(paused)); q('#m-skip').textContent = 'Skip' }
// The app behind it stands still meanwhile: its drifting lights and frosted glass were painted again every frame.
function hold(on){ for(const f of [() => document, () => $('chatf').contentDocument]) try{ f().documentElement.classList.toggle('held', on) }catch(e){} }
function begin(){
  if(!el) build_(); run++; skip = paused = false; busyCookie = eaten = false; el.querySelector('#m-cookie').removeAttribute('data-bite'); el.querySelector('#m-cookie').classList.remove('up'); picked = null; quiet(); foot(); el.querySelector('#m-dots').innerHTML = '';
  document.body.classList.remove('new'); hold(true); el.classList.add('on'); if(!orb) orb = makeOrb(); B.to = null; B.wob = 0; B.sq = 0; B.level = 0; B.still = false; B.show = true; B.glow = 0; B.aim = null; lx = B.x; ly = B.y; last = now();
  if(!clockAt){ clockAt = now() } const c0 = clockAt; clockAt = 0; borrow().then(() => { if(!clockAt) clockAt = c0 });
  clearInterval(beat); beat = setInterval(() => pet('in'), 2500); cancelAnimationFrame(raf); raf = requestAnimationFrame(frame); return run;
}
function end(flown){
  run++; hush(); clearInterval(beat); cancelAnimationFrame(raf); B.to = null; B.show = true; paused = busyCookie = false; $('su-home').append($('su-body')); $('main').inert = document.querySelector('aside').inert = false; target = null;
  el.classList.remove('on'); hold(false); stage(''); if(orb){ orb.end(); const n = orb.cv.cloneNode(); orb.cv.replaceWith(n); orb = null; clockAt = 0; clock = 0 }
  if(!flown) pet('back'); if(S && !S.config.welcomed) set('welcomed', true);
  const u = S && S.setup; show(u && !u.chat && !u.busy ? 'setup' : 'chat'); try{ $('chatf').contentWindow.yourTurn(name) }catch(e){}
}
let leaving = false;
function leave(){ if(leaving) return; end(false) }                     // Skip and Esc: at once, no last words
const guard = f => async (...a) => { const id = begin(); try{ if(await f(...a) === 'over') return; } catch(e){ if(!(e instanceof Gone)){ console.error(e); if(id === run) end(false) } } };
const whole = guard(async () => {
  const seen = store('met') === S.born && !S.config.welcomed; await awake();
  if(seen){ await say('again', {ex: 'happy', gap: 500}); B.ex = 'normal' } else await hello();
  store('met', S.born); const going = await brain();
  if(!el.classList.contains('brain')){ side = 'below'; stage('dark') } else { stage('dark'); side = 'below'; await fly(wide()/2, tall()*.34, {r: 60, arc: 20}) }
  let way = 'tour'; if(!going){ await say('offer', {ask: 1, ex: 'curious'}); way = await choose([['tour', 'Show me around', 1], ['self', 'I\u2019ll figure it out']]) }
  B.ex = 'normal'; if(way === 'tour') await tour(); const f = await out(way !== 'tour'); end(f);
});
const around = guard(async () => { stage('tour'); Object.assign(B, {x: wide()/2, y: tall()*.4, r: R, body: 1, lid: 1, ex: 'normal', hue: soft(HUE.normal)}); await tour(); end(await out(false)) });
return {whole, around, on: () => !!(el && el.classList.contains('on')), LINES, _: {B, F, state: () => ({run, side, target: rect(), stage: el && el.className, petOk, calm, mute}), next: () => skip = true, out: guard(async () => { stage('tour'); Object.assign(B, {x: wide()/2, y: tall()*.4, r: 60, body: 1, lid: 1}); end(await out(true)) }), picture: (t, f, bob) => { if(!orb) begin(); cancelAnimationFrame(raf); orb.draw(t, f, bob); return orb.cv.toDataURL() }}};
})();
