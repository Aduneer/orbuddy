/* Snow over the app window (settings.html; the "Snow" switch, in December). Drawn in front of the
   page and never in the way of a click. In front, because the page's frosted glass would be blurred
   again for every flake behind it. Nothing runs while it's off or the window's hidden. */
'use strict';
const Snow = (() => {
let cv = null, g = null, raf = 0, last = 0, flakes = [], gust = 0, mx = null;
const N = () => Math.min(110, Math.round(innerWidth*innerHeight/9000));
const born = top => { const z = Math.random(); return {x: Math.random()*innerWidth, y: top ? -8 : Math.random()*innerHeight, z, r: .8 + 2.1*z*z, v: 14 + 34*z, a: .22 + .5*z, p: Math.random()*6.3, w: .4 + Math.random()*.9} };
function size(){ const d = Math.min(2, devicePixelRatio || 1); cv.width = innerWidth*d; cv.height = innerHeight*d; g.setTransform(d, 0, 0, d, 0, 0); flakes = Array.from({length: N()}, () => born(false)) }
function step(n){
  raf = requestAnimationFrame(step); const dt = (n - last)/1000; if(dt < .03) return; last = n;           // 30 a second is plenty for snow
  const t = Math.min(dt, .1); gust *= Math.pow(.25, t); g.clearRect(0, 0, innerWidth, innerHeight); g.fillStyle = '#fff';
  for(let i = 0; i < flakes.length; i++){
    const f = flakes[i]; f.p += f.w*t; f.y += f.v*t; f.x += (Math.sin(f.p)*9 + gust*(.4 + f.z))*t;
    if(f.y > innerHeight + 6){ flakes[i] = born(true); continue }
    if(f.x < -6) f.x = innerWidth + 5; else if(f.x > innerWidth + 6) f.x = -5;
    g.globalAlpha = f.a*Math.min(1, (innerHeight + 6 - f.y)/90); g.beginPath(); g.arc(f.x, f.y, f.r, 0, 6.3); g.fill();
  }
}
const blow = e => { if(mx !== null) gust = Math.max(-90, Math.min(90, gust + (e.clientX - mx)*.25)); mx = e.clientX };       // your mouse stirs it a little
const run = () => { cancelAnimationFrame(raf); if(cv && !document.hidden){ last = performance.now(); raf = requestAnimationFrame(step) } };
return on => {
  if(on === !!cv || on && matchMedia('(prefers-reduced-motion:reduce)').matches) return;
  if(on){
    cv = document.createElement('canvas'); cv.id = 'snow'; cv.setAttribute('aria-hidden', 'true'); cv.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:45';
    g = cv.getContext('2d'); document.body.append(cv); size();
    addEventListener('resize', size); addEventListener('pointermove', blow); document.addEventListener('visibilitychange', run); run();
  } else {
    cancelAnimationFrame(raf); removeEventListener('resize', size); removeEventListener('pointermove', blow); document.removeEventListener('visibilitychange', run); cv.remove(); cv = g = null; flakes = [];
  }
};
})();
