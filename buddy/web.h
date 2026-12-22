// Part of the desk buddy sketch. See docs/BUDDY.md.
#pragma once

// The dashboard at http://buddy.local, in four pages:
//   Home      a live mirror of the OLED and its light, the study and quick
//             timers, today's numbers, a box to put a message on its screen
//   Stats     streak, mood, the last 7 days (desk time and focus), the goal
//   Senses    the last two hours as graphs, the camera, chip temperature
//   Settings  sound, quiet hours, light, brightness, scenes and reminders
// Every setting goes through /api/cmd, so the console can do all of it too.
// Plus a small JSON API, which is also how Claude Code hooks reach it:
//   GET  /api/state            everything as JSON
//   GET  /api/history          the last 120 minutes (history.h)
//   POST /api/ask?text=...     talk to it; the laptop's brain answers (laptop.h)
//   GET  /api/chat             the conversation with the laptop's brain, for the chat page
//   POST /api/snap | GET /api/snap   take / fetch the "What's this?" photo (login required)
//   POST /api/listen          record a spoken question; GET /api/rec fetches it (login),
//                             GET /api/rec?from=N the samples so far, while you talk
//   POST /api/heard?id=&text= the laptop: what it heard in that recording
//   POST /api/warm            the chat page: you started typing, so the laptop can load ahead
//   POST /api/hearing?text=   the laptop: what it has heard so far, while you talk
//   POST /api/brain | /api/lines | /api/reply   the laptop's side (laptop.h)
//   GET  /api/screen           the 512-byte OLED buffer
//   POST /api/focus?min=25     (or ?sec=20 for a practice run)
//   POST /api/stop | /api/pet | /api/skip
//   POST /api/goal?n=4
//   POST /api/event?type=done|waiting|clear|commit|msg&text=...
//   POST /api/cmd?c=...        any serial console command
//   GET  /api/cam              live camera frame + motion grid (login required)
// LAN only and mostly open: anyone on your WiFi can pet it, set its timers, chat with it
// and read that chat. The login in secrets.h is for the firmware upload (/update), the
// camera view, photos and recordings, for starting one of those ("listen", "look"), and
// for being taken for you: a question without it only gets a chat from the laptop.

WebServer g_server(80);
HTTPUpdateServer g_updater;
bool g_webStarted = false;

static const char DASHBOARD_HTML[] PROGMEM = R"HTML(<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>buddy</title>
<style>
:root{color-scheme:dark;--bg:#07080b;--card:rgba(255,255,255,.045);--card2:rgba(255,255,255,.075);--line:rgba(255,255,255,.1);--fg:#ebe8e4;--mut:#8b909a;--acc:#b48cff;--acc2:#8ecbff;--warn:#ffb454;--ok:#7ee0a1;--red:#ff8a8a}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif;min-height:100vh}
/* Glass, as live talk's page (brain/live.html): soft light behind translucent cards. */
body:before{content:"";position:fixed;inset:-10%;z-index:-1;pointer-events:none;
 background:radial-gradient(40% 35% at 12% 8%,#4b3392aa,transparent 70%),radial-gradient(38% 34% at 92% 88%,#1d5a8a99,transparent 70%),
  radial-gradient(30% 26% at 78% 22%,#6a35806b,transparent 70%),radial-gradient(28% 24% at 20% 80%,#25406e66,transparent 70%);animation:sky 40s ease-in-out infinite alternate}
@keyframes sky{to{transform:translate(3%,-2%) scale(1.06)}}
.card,nav,.screen,.pill,.log div,.menu{backdrop-filter:blur(20px) saturate(160%);-webkit-backdrop-filter:blur(20px) saturate(160%)}
.card,nav{box-shadow:inset 0 1px 0 rgba(255,255,255,.12),0 14px 40px rgba(0,0,0,.28)}
option,optgroup{background:#15171c}
main{max-width:680px;margin:0 auto;padding:18px 16px 48px}
header{display:flex;align-items:center;gap:10px}
h1{font-size:21px;margin:0;font-weight:700;letter-spacing:-.02em}h1 i{font-style:normal;color:var(--acc)}
.pill{font-size:13px;padding:2px 10px;border-radius:99px;border:1px solid var(--line);color:var(--mut);white-space:nowrap}
.pill.focus{color:var(--red);border-color:#5b2b2e}.pill.break,.pill.celebrate{color:var(--ok);border-color:#22503a}
.pill.waiting,.pill.nudge{color:var(--acc2);border-color:#264a66}.pill.doze,.pill.nap{opacity:.6}
#ledw{margin-left:auto;display:flex;align-items:center;gap:8px;color:var(--mut);font-size:12.5px}
#led{width:16px;height:16px;border-radius:50%;background:#000;border:1px solid var(--line);transition:background .3s,box-shadow .3s}
nav{display:flex;gap:4px;margin:14px 0 14px;background:var(--card);border:1px solid var(--line);border-radius:99px;padding:4px}
nav a{flex:1;text-align:center;padding:7px 0;border-radius:99px;color:var(--mut);text-decoration:none;font-weight:550;font-size:14px;transition:color .2s,background .2s}
nav a.on{background:linear-gradient(180deg,rgba(255,255,255,.16),rgba(255,255,255,.06));color:var(--fg);box-shadow:inset 0 1px 0 rgba(255,255,255,.25),0 2px 10px rgba(0,0,0,.25)}
nav a.lv{color:var(--acc2)}nav a.lv.on{color:#dff1ff}
section{display:none}section.on{display:block}
.warn{background:#2a2112;border:1px solid #5c4316;color:var(--warn);border-radius:10px;padding:9px 13px;margin-bottom:12px;font-size:14px}
.screen{background:rgba(0,0,0,.82);border-radius:20px;padding:14px;box-shadow:0 0 0 1px var(--line),inset 0 1px 0 rgba(255,255,255,.1),0 14px 40px #0009}
canvas{display:block;width:100%;image-rendering:pixelated}
.prog{height:5px;background:var(--line);border-radius:3px;margin-top:10px;overflow:hidden}.prog i{display:block;height:100%;width:0;background:var(--acc2);transition:width 1s linear}
.prog.focus i{background:var(--red)}.prog.break i{background:var(--ok)}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:12px}.g3{grid-template-columns:repeat(3,1fr)}.g2{grid-template-columns:1fr 1fr}
.card{background:linear-gradient(180deg,rgba(255,255,255,.07),rgba(255,255,255,.025));border:1px solid var(--line);border-radius:18px;padding:12px 14px;margin-top:12px}.grid .card{margin-top:0}
.k{color:var(--mut);font-size:11.5px;text-transform:uppercase;letter-spacing:.07em}.v{font-size:23px;font-weight:650;margin-top:2px;font-variant-numeric:tabular-nums}
.s{color:var(--mut);font-size:13px}
.meter{height:4px;background:var(--line);border-radius:2px;margin-top:6px;overflow:hidden}.meter i{display:block;height:100%;background:var(--acc)}
.bars{display:flex;align-items:flex-end;gap:8px;height:96px;margin-top:10px}
.bars div{flex:1;position:relative;height:100%}.bars b,.bars u{position:absolute;bottom:0;left:0;right:0;border-radius:4px 4px 1px 1px;display:block}
.bars u{background:#2c2540}.bars b{background:var(--acc2);left:22%;right:22%}.bars b.g{background:var(--ok)}
.days{display:flex;gap:8px;margin-top:6px}.days span{flex:1;text-align:center;color:var(--mut);font-size:12px}
.legend{display:flex;gap:14px;margin-top:8px}.legend span:before{content:"";display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:6px;background:var(--c)}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:10px}
.set{display:grid;grid-template-columns:110px 1fr;gap:12px 10px;align-items:center;margin-top:10px}.set>.s{font-size:13.5px}
.seg{display:inline-flex;border:1px solid var(--line);border-radius:11px;overflow:hidden;justify-self:start}.seg button{border:0;border-radius:0;border-right:1px solid var(--line)}.seg button:last-child{border-right:0}
button,select,input{font:inherit;color:var(--fg);background:var(--card2);border:1px solid var(--line);border-radius:11px;padding:7px 12px}
button,select{cursor:pointer}button:disabled{opacity:.45;cursor:default}button:hover,select:hover{border-color:rgba(255,255,255,.22)}button:active{transform:translateY(1px)}
button.p,button.on{background:var(--acc);color:#140a24;border-color:var(--acc);font-weight:600}
input[type=text],input[type=password]{flex:1;min-width:0}input[type=range]{flex:1;padding:0;accent-color:var(--acc)}
.sw{justify-self:start;min-width:64px}
.chart{margin-top:8px}.chart svg{display:block;width:100%;height:70px}.chart .hd{display:flex;justify-content:space-between}
.strip{display:flex;height:8px;border-radius:3px;overflow:hidden;margin-top:6px;background:var(--line)}.strip i{flex:1}
a.lk{color:var(--acc2)}
footer{margin-top:18px;color:var(--mut);font-size:12.5px}
.log{display:flex;flex-direction:column;gap:8px;margin-top:10px;max-height:58vh;overflow-y:auto;padding:2px}
.log div{max-width:85%;padding:8px 12px;border-radius:14px 14px 14px 4px;background:var(--card2);border:1px solid var(--line);white-space:pre-wrap;overflow-wrap:anywhere}
.log .me{align-self:flex-end;border-radius:14px 14px 4px 14px;background:rgba(124,92,214,.28);border-color:rgba(180,140,255,.3)}
.log .th{color:var(--mut);font-style:italic}.log img{display:block;width:100%;max-width:320px;border-radius:10px;margin-bottom:6px}.log i.s{display:block;margin-bottom:4px}.log .hint{align-self:center;background:none;border:0;color:var(--mut);font-size:13px;text-align:center}
.cmdw{position:relative}.menu{position:absolute;left:0;right:0;bottom:calc(100% - 4px);background:rgba(21,23,28,.92);border:1px solid var(--line);border-radius:10px;max-height:46vh;overflow-y:auto;z-index:5;box-shadow:0 10px 30px #000a;display:none;padding:4px 0}
.menu div{padding:6px 12px;cursor:pointer;display:flex;gap:8px;align-items:baseline;flex-wrap:wrap}.menu div.on,.menu div:hover{background:var(--card2)}
.menu b{color:var(--acc);font-weight:600}.menu i{font-style:normal;color:var(--acc2);font-size:13px}.menu span{color:var(--mut);font-size:13px}
.hero{text-align:center;padding:30px 20px 24px;background:radial-gradient(120% 90% at 50% 0%,rgba(142,203,255,.14),transparent 60%),linear-gradient(180deg,rgba(255,255,255,.08),rgba(255,255,255,.02))}
.hero h2{font-size:28px;margin:0;font-weight:700;letter-spacing:-.02em}.hero h2 i{font-style:normal;color:var(--acc)}
.hero p{max-width:470px;margin:10px auto 20px}
.eyes{display:flex;gap:28px;justify-content:center;margin:4px 0 22px}
.eyes i{width:30px;height:46px;border-radius:12px;background:#dff1ff;box-shadow:0 0 22px #8ecbff,0 0 60px #8ecbff66;animation:blink 5.5s infinite,look 7s ease-in-out infinite}
@keyframes blink{0%,92%,100%{transform:scaleY(1)}95%{transform:scaleY(.08)}}
@keyframes look{0%,40%,100%{translate:0 0}50%,60%{translate:-8px 0}70%,85%{translate:8px -2px}}
a.go{display:inline-block;font-weight:650;color:#140a24;background:linear-gradient(180deg,#c6a8ff,#a37cf5);border-radius:14px;padding:11px 24px;text-decoration:none;box-shadow:0 8px 30px #b48cff55}
a.go:hover{filter:brightness(1.08)}
.how{display:grid;gap:10px;margin-top:10px}.how div{display:flex;gap:12px;align-items:baseline}.how b{color:var(--acc2);font-variant-numeric:tabular-nums;flex:none;width:18px}
/* Inside the brain's app window (its Desk buddy section): the app has the chat, live talk
   and the brain's switches, so they go here, and the cards turn to the app's glass. */
.inapp nav a[data-p=chat],.inapp nav a[data-p=live],.inapp #talkcard,.inapp #braincard{display:none}
html.inapp,body.inapp{background:transparent}body.inapp:before{display:none}.inapp main{padding-top:6px}
.inapp .card,.inapp nav{background:linear-gradient(180deg,rgba(255,255,255,.10),rgba(255,255,255,.025));border:0;
 box-shadow:inset 0 1px 1px rgba(255,255,255,.3),inset 0 0 0 .6px rgba(255,255,255,.12),0 12px 34px rgba(0,0,0,.28);border-radius:20px}
@media(max-width:520px){.grid{grid-template-columns:1fr 1fr}.g3{grid-template-columns:1fr 1fr}.set{grid-template-columns:1fr}}
</style></head><body><main>
<header><h1>buddy<i>.</i></h1><span class="pill" id="st">connecting&hellip;</span><span id="ledw" title="what its light shows right now"><span id="ledt"></span><span id="led"></span></span></header>
<nav><a href="#home" data-p="home">Home</a><a href="#chat" data-p="chat">Chat</a><a href="#stats" data-p="stats">Stats</a><a href="#senses" data-p="senses">Senses</a><a href="#settings" data-p="settings">Settings</a><a href="#live" data-p="live" class="lv">Live</a></nav>
<div class="warn" id="warn" hidden></div>

<section id="p-home">
<div class="screen"><canvas id="scr" width="512" height="128"></canvas><div class="prog" id="prog" hidden><i id="bar"></i></div></div>
<div class="card"><div class="k">Study timer</div>
 <div class="row"><select id="len"></select><button class="p" onclick="post('focus?min='+$('len').value)">Start focus</button>
 <button onclick="post('stop')">Stop</button><button onclick="post('skip')">Skip</button><button onclick="post('pet')">Pet &#9829;</button></div></div>
<div class="card"><div class="k">Quick timer <span class="s" id="qt" style="text-transform:none;letter-spacing:0;margin-left:6px"></span></div>
 <div class="row" id="qtb"></div></div>
<div class="grid">
 <div class="card"><div class="k">Sessions</div><div class="v" id="today">&ndash;</div><div class="s" id="todays"></div></div>
 <div class="card"><div class="k">Focused</div><div class="v" id="focm">&ndash;</div><div class="s">today</div></div>
 <div class="card"><div class="k">At the desk</div><div class="v" id="desk">&ndash;</div><div class="s" id="since"></div></div>
 <div class="card"><div class="k">Pets</div><div class="v" id="petst">&ndash;</div><div class="s">today</div></div>
</div>
<div class="card" id="talkcard"><div class="k">Talk to it</div>
 <div class="row"><input type="text" id="msg" maxlength="190" placeholder="say something" onkeydown="if(event.key=='Enter')askIt()"><button class="p" id="askb" onclick="askIt()">Ask</button><button onclick="sayIt()" title="put your words on its screen as they are (20 letters)">Show</button></div>
 <div class="s" id="chat" style="margin-top:8px"></div>
 <div class="s" style="margin-top:6px"><a class="lk" href="#chat">the whole conversation, and what it can do &rarr;</a></div>
 <div class="s" id="wx" style="margin-top:10px"></div></div>
</section>

<section id="p-chat">
<div class="card"><div class="k">Talk to it</div>
 <div class="log" id="log"></div>
 <div class="cmdw"><div class="menu" id="cmenu"></div>
 <div class="row"><input type="text" id="cmsg" maxlength="190" placeholder="ask it something, or type / for commands" onkeydown="chatKey(event)" oninput="chatWarm();cmdMenu()" onblur="setTimeout(()=>$('cmenu').style.display='none',150)" autocomplete="off"><button class="p" id="csend" onclick="chatSend()">Send</button><button id="clook" onclick="chatLook()" title="hold something up to the buddy's camera and it tells you what it is">Look</button><button id="ctalk" onclick="chatTalk()">Talk</button></div></div>
 <div class="s" id="chint" style="margin-top:6px;color:var(--acc2)"></div>
 <div class="s" id="cst" style="margin-top:8px"></div></div>
<div class="card"><div class="k">It can</div><div class="s" style="margin-top:4px">Type <b>/</b> in the box for the list of commands. Talk: <b>hold its touch pad</b> and talk, let go when you&rsquo;re done; or press <b>Talk</b> here and talk to the buddy, it stops listening after a pause. The laptop turns what you said into words (Whisper, on the laptop) and answers. Look: hold something up to the buddy and press <b>Look</b> (or ask &ldquo;what&rsquo;s this?&rdquo;). It says &ldquo;show me!&rdquo;, takes one photo after a few seconds and tells you what it sees. Set a timer (&ldquo;remind me in 20 minutes to take the laundry out&rdquo;), start or stop a focus session, set the daily goal, be quiet for a while, play a scene, show the day&rsquo;s summary, and answer about your day and week. It sees what the dashboard sees: today, the week, the weather, the room.</div>
 <div class="set"><span class="s">Speak answers</span><span class="row" style="margin:0"><button class="sw" data-set="voice">On</button><span class="s">out loud on the laptop, with Caramel</span></span></div></div>
</section>
<section id="p-stats">
<div class="grid g3">
 <div class="card"><div class="k">Streak</div><div class="v" id="streak">&ndash;</div><div class="s" id="best"></div></div>
 <div class="card"><div class="k">All time</div><div class="v" id="tot">&ndash;</div><div class="s" id="toth"></div></div>
 <div class="card"><div class="k">Mood</div><div class="v" id="mood">&ndash;</div><div class="meter"><i id="moodb"></i></div><div class="s" id="petsall" style="margin-top:4px"></div></div>
</div>
<div class="card"><div class="k">Last 7 days</div><div class="bars" id="bars"></div><div class="days" id="days"></div>
 <div class="legend s"><span style="--c:#2c2540">at the desk</span><span style="--c:var(--acc2)">focused</span><span style="--c:var(--ok)">goal reached</span></div></div>
<div class="card"><div class="k">Today</div><div class="s" id="todayd" style="margin-top:4px"></div>
 <div class="row"><span class="s">Daily goal</span><button onclick="post('goal?n='+(goal-1))">&minus;</button><b id="goalv" style="min-width:1.4em;text-align:center"></b><button onclick="post('goal?n='+(goal+1))">+</button>
 <button style="margin-left:auto" onclick="cmd('summary')">Show summary on screen</button></div></div>
</section>

<section id="p-senses">
<div class="card"><div class="k">Right now</div><div class="s" id="sense" style="margin-top:4px"></div></div>
<div class="card"><div class="k">Last two hours</div>
 <div class="chart"><div class="hd"><span class="s">room light</span><span class="s" id="cl"></span></div><svg id="gl" viewBox="0 0 120 40" preserveAspectRatio="none"></svg></div>
 <div class="chart"><div class="hd"><span class="s">sound</span><span class="s" id="cs"></span></div><svg id="gs" viewBox="0 0 120 40" preserveAspectRatio="none"></svg></div>
 <div class="chart"><div class="hd"><span class="s">chip temperature</span><span class="s" id="ct"></span></div><svg id="gt" viewBox="0 0 120 40" preserveAspectRatio="none"></svg></div>
 <div class="chart"><div class="hd"><span class="s">movement it counted, per minute</span><span class="s" id="cm"></span></div><svg id="gm" viewBox="0 0 120 40" preserveAspectRatio="none"></svg></div>
 <div class="chart"><div class="hd"><span class="s">you were here <span style="color:var(--acc)">&#9632;</span> focusing <span style="color:var(--red)">&#9632;</span></span><span class="s" id="ch"></span></div><div class="strip" id="gh"></div></div>
</div>
<div class="card"><div class="k">Camera</div>
 <div class="row" id="camlock"><input id="pw" type="password" placeholder="update password"><button onclick="camOn()">Show camera</button></div>
 <canvas id="cam" width="320" height="240" style="display:none;margin-top:10px;border-radius:8px;background:#000"></canvas>
 <div class="row" id="camctl" style="display:none"><span class="s">red squares: what it counts as movement</span><button style="margin-left:auto" onclick="camOff()">Hide camera</button></div>
 <div class="row" id="forget" style="display:none"><span class="s">this browser remembers the password</span><button style="margin-left:auto" onclick="delete localStorage.bp;$('pw').value='';camOff();tick()">Forget it</button></div>
</div>
<div class="card"><div class="k">System</div><div class="s" id="sys" style="margin-top:4px"></div></div>
</section>

<section id="p-live">
<div class="card hero">
 <div class="eyes"><i></i><i></i></div>
 <h2>live <i>talk</i></h2>
 <p class="s">A real-time conversation with Winston at the laptop. It writes down what you say as you say it, guesses how your sentence ends, and has the answer written and voiced before you stop. Talk over it any time. While it runs the buddy's face moves with its voice.</p>
 <a class="go" id="lgo" href="http://127.0.0.1:47814/live" target="_blank" rel="noopener">Open live talk (on the laptop)</a>
 <div class="s" id="lst" style="margin-top:12px"></div>
</div>
<div class="card"><div class="k">How it works</div>
 <div class="how s">
  <div><b>1</b><span>Whisper on the graphics card turns your voice into words every fraction of a second.</span></div>
  <div><b>2</b><span>Gemma reads them and guesses the rest of your sentence, and whether you're done.</span></div>
  <div><b>3</b><span>It writes the answer to its best guess and has Lewis voice the first words, before you stop.</span></div>
  <div><b>4</b><span>When you stop and the guess was right, the answer plays at once: about half a second after your last word.</span></div>
 </div></div>
<div class="s" style="margin:12px 4px 0">The link opens the brain's launcher on the laptop (its settings server), so it works in a browser there. Live talk takes the whole graphics card while it runs: the brain unloads its own model and the buddy's own questions wait. It stops a minute after you close its page.</div>
</section>

<section id="p-settings">
<div class="card"><div class="k">Sound</div>
 <div class="set">
  <span class="s">Volume</span><span class="row" style="margin:0"><span class="seg" id="vol"><button>off</button><button>low</button><button>mid</button><button>high</button></span><button id="mute" onclick="cmd(S.mute_s?'mute off':'mute 60')">Mute 1 h</button></span>
  <span class="s">Quiet hours</span><span class="row" style="margin:0"><select id="qf"></select><span class="s">to</span><select id="qto"></select><span class="s">timers still ring</span></span>
  <span class="s">Play a sound</span><span class="row" style="margin:0"><select id="snd"></select><button onclick="cmd('play '+$('snd').value)">Play</button></span>
 </div></div>
<div class="card"><div class="k">Light</div>
 <div class="set">
  <span class="s">LED</span><span class="row" style="margin:0"><button class="sw" id="ledb" onclick="cmd(S.led_on?'led off':'led on')">On</button><button onclick="cmd('led test')">Test colours</button></span>
  <span class="s">Idle glow</span><button class="sw" data-set="glow">On</button>
  <span class="s">Brightness</span><span class="row" style="margin:0"><button id="autob" onclick="cmd(S.bright<0?'bright '+S.bright_now:'bright auto')">Auto</button><input type="range" id="br" min="0" max="100"><span class="s" id="brv" style="min-width:3em"></span></span>
 </div></div>
<div class="card"><div class="k">Behaviour</div>
 <div class="set">
  <span class="s">Little scenes</span><span class="row" style="margin:0"><button class="sw" data-set="scenes">On</button><select id="scn"></select><button onclick="cmd('scene '+$('scn').value)">Play now</button></span>
  <span class="s">Scene sounds</span><span class="row" style="margin:0"><button class="sw" data-set="scenesound">On</button><span class="s">off: scenes it starts on its own are silent</span></span>
  <span class="s">Water reminder</span><button class="sw" data-set="water">On</button>
  <span class="s">Lunch reminder</span><button class="sw" data-set="lunch">On</button>
  <span class="s">Eye breaks</span><button class="sw" data-set="eyes">On</button>
  <span class="s">Evening</span><button class="sw" data-set="evening">On</button>
 </div>
 <div class="s" style="margin-top:12px">Water: every 90 minutes at the desk. Eye breaks: every 20 minutes of a long focus session, look far away for 20 seconds. Evening: warm light and the day's summary from 21:00.</div></div>
<div class="card" id="braincard"><div class="k">Laptop brain</div>
 <div class="set">
  <span class="s">Use it</span><span class="row" style="margin:0"><button class="sw" data-set="brain">On</button><span class="s">off: the laptop unloads its model and it speaks its own words</span></span>
  <span class="s">Speak answers</span><span class="row" style="margin:0"><button class="sw" data-set="voice">On</button><span class="s">out loud on the laptop, with Caramel</span></span>
 </div>
 <div class="s" id="brs" style="margin-top:10px"></div></div>
<div class="card"><div class="k">Weather</div><div class="s" id="wxs" style="margin-top:4px"></div></div>
<div class="card"><div class="k">Firmware</div><div class="s" style="margin-top:4px"><span id="build"></span> &middot; <a class="lk" href="/update">upload new firmware</a></div></div>
</section>
<footer id="foot"></footer>
</main><script>
if(window.top!==window){document.body.classList.add('inapp');document.documentElement.classList.add('inapp')}
const $=i=>document.getElementById(i),c=$('scr').getContext('2d');let S={},goal=4,first=true,on=true,dragging=false,page='home';
const NAMES={idle:'idle',focus:'focusing',celebrate:'celebrating',break:'on a break',waiting:'break over',cancelled:'cancelled',stats:'showing stats',nudge:'stretch?',doze:'dozing off',nap:'asleep'};
for(let m=10;m<=60;m+=5)$('len').add(new Option(m+' min',m));
'hello focus done goal breakover cancel pet fluster hi yawn attention claudedone msg timer boo vwoop grumble whistle remind chime sneeze wow'.split(' ').forEach(n=>$('snd').add(new Option(n,n)));
'teleport fly nodoff peek whistle sneeze'.split(' ').forEach(n=>$('scn').add(new Option(n,n)));
for(let h=0;h<24;h++){$('qf').add(new Option(h+':00',h));$('qto').add(new Option(h+':00',h))}
$('qf').onchange=$('qto').onchange=()=>cmd('set quiet '+$('qf').value+' '+$('qto').value);
[1,3,5,10,15,30].forEach(m=>{const b=document.createElement('button');b.textContent=m+' min';b.onclick=()=>cmd('timer '+m);$('qtb').appendChild(b)});
{const b=document.createElement('button');b.textContent='Cancel';b.id='qtx';b.onclick=()=>cmd('timer off');$('qtb').appendChild(b)}
[...$('vol').children].forEach((b,i)=>b.onclick=()=>cmd('volume '+i));
document.querySelectorAll('[data-set]').forEach(b=>b.onclick=()=>cmd('set '+b.dataset.set+' '+(S.settings&&S.settings[b.dataset.set]?'off':'on')));
const br=$('br');br.oninput=()=>{dragging=true;$('brv').textContent=br.value+'%'};br.onchange=()=>{dragging=false;cmd('bright '+br.value)};
function show(){page=(location.hash||'#home').slice(1);if(!$('p-'+page))page='home';
 document.querySelectorAll('section').forEach(s=>s.classList.toggle('on',s.id=='p-'+page));
 document.querySelectorAll('nav a').forEach(a=>a.classList.toggle('on',a.dataset.p==page));
 if(page=='senses')hist();if(page!='senses'&&camRun)camOff()}
window.onhashchange=show;
// With the password (typed once under Senses, camera) you're you; without it, someone on
// the WiFi: chatting works, listening, looking and the laptop's own things don't.
function auth(){return localStorage.bp?{Authorization:'Basic '+btoa('buddy:'+localStorage.bp)}:{}}
async function post(p){try{const r=await fetch('/api/'+p,{method:'POST',headers:auth()});
 if(r.status==401){delete localStorage.bp;chatHint('that needs the password: enter it once under Senses, camera')}}catch(e){}tick()}
function cmd(x){return post('cmd?c='+encodeURIComponent(x))}
function sayIt(){const m=$('msg');if(m.value.trim()){post('event?type=msg&text='+encodeURIComponent(m.value.trim().slice(0,20)));m.value=''}}
function askIt(){const m=$('msg');if(m.value.trim()){post('ask?text='+encodeURIComponent(m.value.trim()));m.value=''}}
// The "/" menu: what it understands, as commands. Some become a sentence for the
// laptop's brain (it decides from words anyway); the rest go straight to the buddy's
// console, instantly and without the model. A go() that returns nothing means a
// missing or wrong argument.
const enc=encodeURIComponent,askT=t=>post('ask?text='+enc(t));
const CMDS=[
 ['mode','name','who it is: normal, sprocket, winston, coach, commentator, zen, noir, genius, unhinged',a=>a&&askT('switch to '+a+' mode')],
 ['debate','[topic] [two modes]','two modes argue it out loud, then you say who won',a=>askT('debate '+a)],
 ['story','[about]','a bedtime story, read out in voices',a=>askT(a?'tell me a bedtime story about '+a:'story time')],
 ['draw','what','a real picture, made on the laptop and opened on its screen (~10-20 s)',a=>a&&askT('draw me '+a)],
 ['look','[question]','hold something up: it takes a photo and tells you what it is',a=>post('ask?look=1&text='+enc(a))],
 ['timer','minutes [what for]','a timer that rings',a=>{const m=a.match(/^(\d+)\s*(.*)$/);return m&&askT('set a timer for '+m[1]+' minutes'+(m[2]?' for '+m[2]:''))}],
 ['day','','how your day is going, in its words',()=>askT('how is my day going?')],
 ['focus','[minutes]','start a focus session',a=>cmd('focus'+(parseInt(a)>0?' '+parseInt(a):''))],
 ['stop','','end the focus session or break',()=>cmd('stop')],
 ['goal','sessions','today\u2019s goal',a=>parseInt(a)>0&&post('goal?n='+parseInt(a))],
 ['quiet','[minutes]','no sounds for a while; 0 turns them back on',a=>cmd(a==='0'?'mute off':'mute '+(parseInt(a)||60))],
 ['summary','','today\u2019s summary on its screen',()=>cmd('summary')],
 ['scene','teleport | fly | nodoff | peek | whistle | sneeze','a little trick, right away',a=>a&&cmd('scene '+a)],
 ['fx','hearts | confetti | firework','sparkles on its screen',a=>a&&cmd('fx '+a)],
 ['face','happy | sad | love | surprised | squint | wink | dizzy | sleepy | curious','pull a face for 3 s',a=>a&&cmd('expr '+a)],
 ['say','text','a few words on its screen (20 letters)',a=>a&&post('event?type=msg&text='+enc(a.slice(0,20)))],
 ['talk','[mode]','the talking face for 6 s, no sound',a=>cmd('sim talk'+(a?' '+a:''))],
 ['sulk','','make it sulk; three pats end it',()=>cmd('sim sulk')],
 ['game','on | off','game mode: it naps and the laptop frees the graphics card',a=>(a=='on'||a=='off')&&cmd('game '+a)],
];
let menuSel=0,menuItems=[];
function cmdParts(v){const sp=v.indexOf(' ');return [(sp<0?v.slice(1):v.slice(1,sp)).toLowerCase(),sp<0?null:v.slice(sp+1).trim()]}
function cmdMenu(){const v=$('cmsg').value,M=$('cmenu');if(!v.startsWith('/')){M.style.display='none';return}
 const [w,a]=cmdParts(v);menuItems=a===null?CMDS.filter(c=>c[0].startsWith(w)):CMDS.filter(c=>c[0]==w);
 if(!menuItems.length){M.style.display='none';return}
 menuSel=Math.min(menuSel,menuItems.length-1);
 M.innerHTML=menuItems.map((c,i)=>'<div class="'+(i==menuSel&&a===null?'on':'')+'" onmousedown="event.preventDefault();cmdPick('+i+')"><b>/'+c[0]+'</b>'+(c[1]?'<i>'+esc(c[1])+'</i>':'')+'<span>'+esc(c[2])+'</span></div>').join('');
 M.style.display='block'}
function cmdPick(i){const c=menuItems[i],m=$('cmsg');if(!c)return;
 if(c[1]){m.value='/'+c[0]+' ';m.focus();cmdMenu()}else{m.value='/'+c[0];chatSend()}}
function chatKey(e){const M=$('cmenu'),v=$('cmsg').value,naming=M.style.display=='block'&&v.startsWith('/')&&v.indexOf(' ')<0;
 if(naming&&(e.key=='ArrowDown'||e.key=='ArrowUp')){menuSel=(menuSel+(e.key=='ArrowDown'?1:menuItems.length-1))%menuItems.length;cmdMenu();e.preventDefault()}
 else if(naming&&(e.key=='Tab'||e.key=='Enter')){e.preventDefault();cmdPick(menuSel)}
 else if(e.key=='Escape')M.style.display='none';
 else if(e.key=='Enter')chatSend()}
function chatHint(t){$('chint').textContent=t;clearTimeout(chatHint.t);chatHint.t=setTimeout(()=>$('chint').textContent='',4000)}
function chatSend(){const m=$('cmsg'),t=m.value.trim();if(!t)return;
 if(t.startsWith('/')){const [n,a]=cmdParts(t),c=CMDS.find(c=>c[0]==n);
  if(!c){chatHint('no /'+n+': type / for the list');return}
  if(!c[3](a||'')){chatHint('/'+c[0]+' '+c[1]);return}
  m.value='';$('cmenu').style.display='none';chatHint('sent /'+c[0]+(a?' '+a:''));return}
 if(!$('csend').disabled){post('ask?text='+enc(t));m.value=''}}
function chatTalk(){if(S.listening)post('listen?stop=1');else if(!$('csend').disabled)post('listen')}
let warmAt=0;function chatWarm(){if(Date.now()-warmAt>15000&&!$('csend').disabled){warmAt=Date.now();fetch('/api/warm',{method:'POST'}).catch(()=>{})}}
function chatLook(){const m=$('cmsg');if(!$('csend').disabled){post('ask?look=1&text='+encodeURIComponent(m.value.trim()));m.value=''}}
let chatSeq=-1,chatMsgs=[],photo={seq:0,url:'',busy:0};
// The "What's this?" photo is of your room, so it needs the same password as the
// camera view; only the latest one exists (the buddy keeps one).
async function photoGet(seq){const p=localStorage.bp;if(!p||photo.busy||photo.seq==seq)return;photo.busy=1;
 try{const r=await fetch('/api/snap',{headers:{Authorization:'Basic '+btoa('buddy:'+p)}});
  if(r.status==401)delete localStorage.bp;
  if(r.ok&&r.headers.get('X-Snap-Seq')==String(seq)){if(photo.url)URL.revokeObjectURL(photo.url);photo={seq,url:URL.createObjectURL(await r.blob()),busy:0}}else photo.seq=seq}catch(e){}
 photo.busy=0;chatDraw()}
function photoHtml(seq){if(!S.snap||seq!=S.snap.seq)return '<i class="s">(it looked at a photo; only the newest is kept)</i>';
 if(photo.url&&photo.seq==seq)return '<img src="'+photo.url+'" alt="what it saw" onload="const L=$(\'log\');L.scrollTop=L.scrollHeight">';
 if(!localStorage.bp)return '<i class="s">(looked at a photo: enter the password under Senses, camera, to see it here)</i>';
 setTimeout(()=>photoGet(seq));return ''}
async function chatLoad(seq){try{const c=await (await fetch('/api/chat')).json();chatSeq=seq;chatMsgs=c.msgs;chatDraw()}catch(e){}}
function chatDraw(){const L=$('log'),end=L.scrollHeight-L.scrollTop-L.clientHeight<40;
 let h=chatMsgs.map(m=>'<div class="'+(m.you?'me':'')+'">'+(m.photo?photoHtml(m.photo):'')+esc(m.text)+'</div>').join('');
 const sn=S.snap?S.snap.state:0;
 if(S.listening||(S.ask&&S.ask.open&&S.ask.voice&&!S.ask.text&&S.hearing))h+='<div class="me th">'+(S.hearing?esc(S.hearing)+'\u2026':'listening\u2026 talk to the buddy')+'</div>';
 if(S.ask&&S.ask.open)h+='<div class="th">'+(S.ask.voice&&!S.ask.text?'listening to what you said\u2026':sn==1?'hold it up to the camera\u2026':sn==2?'taking a photo\u2026':S.ask.look||sn==3?'looking\u2026':'thinking\u2026'+genius())+'</div>';
 if(!chatMsgs.length&&!(S.ask&&S.ask.open))h='<div class="hint">Nothing said yet. It forgets the conversation when it restarts.</div>';
 if(L.innerHTML!=h){L.innerHTML=h;if(end||first)L.scrollTop=L.scrollHeight}}
// The slow genius says how far along it is ("genius writing, 40 tok, 31 s"): its answers can take a while.
function genius(){const b=S.brain||{};return b.busy&&/^genius /.test(b.note||'')?' <span class="s">('+esc(b.note.slice(7))+')</span>':''}
function liveText(s){const bq=s.brain||{};
 if(!bq.connected)return 'The brain isn\u2019t running on the laptop: start it first (brain\\start.cmd, or its tray icon).';
 if(/live talk/.test(bq.note||''))return bq.note.charAt(0).toUpperCase()+bq.note.slice(1)+'.';
 return 'Ready when you are: starting takes about 20 s, while it frees the graphics card.'}
function brainText(s){const bq=s.brain,ln=bq.lines,nl=ln.idle+ln.greet+ln.pet+ln.evening;
 if(!bq.connected)return bq.seen_s<0?'The brain program isn\u2019t running on the laptop (brain\\start.cmd, or its tray icon).':'Not heard from the laptop for '+bq.seen_s+' s: it\u2019s off, asleep or not running.';
 if(!s.settings.brain)return 'Switched off: no model loaded.';
 return (bq.note?bq.note:bq.loaded?'Running, '+bq.model+' loaded':'Running, model not loaded (it loads when needed and unloads after 10 idle minutes)')+(bq.busy?', thinking\u2026':'')+' \u00b7 '+nl+' fresh lines ('+ln.idle+' idle, '+ln.greet+' greetings, '+ln.pet+' pets, '+ln.evening+' evening)'}
function esc(t){return t.replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'})[c])}
function fmt(s){return Math.floor(s/60)+':'+String(s%60).padStart(2,'0')}
function dur(m){return m>=60?Math.floor(m/60)+'h'+String(m%60).padStart(2,'0'):m+'m'}
function deg(v){return v==null?'?':Math.round(v)+'°C'}
async function screen(){if(document.hidden||page!='home')return;try{const b=new Uint8Array(await (await fetch('/api/screen',{headers:auth()})).arrayBuffer());
 c.fillStyle='#000';c.fillRect(0,0,512,128);if(!on)return;c.fillStyle='#d9c8ff';
 for(let y=0;y<32;y++)for(let x=0;x<128;x++)if(b[x+(y>>3)*128]>>(y&7)&1)c.fillRect(x*4,y*4,4,4)}catch(e){}}
async function tick(){if(document.hidden&&!first)return;$('forget').style.display=localStorage.bp?'':'none';try{const s=S=await (await fetch('/api/state')).json();on=s.panel;
 const st=$('st');st.className='pill '+s.state;st.textContent=(NAMES[s.state]||s.state)+(s.remaining?' · '+fmt(s.remaining)+' left':'')+(s.scene!='none'?' · '+s.scene:'');
 const pr=$('prog');pr.hidden=!(s.remaining&&s.phase_s);pr.className='prog '+s.state;if(!pr.hidden)$('bar').style.width=Math.min(100,100-s.remaining/s.phase_s*100)+'%';
 const w=[];if(s.hot)w.push('It’s getting hot inside: '+deg(s.chip_c)+' (warns above '+s.hot_c+'°C). Give it some air.');
 if(s.attention)w.push('Claude is waiting on you.');if(s.timer.ringing)w.push('The timer is ringing.');if(s.eye_break)w.push('Eye break: look at something far away.');
 $('warn').hidden=!w.length;$('warn').textContent=w.join(' ');
 const lc=s.led_on?s.led:'#000000',lit=lc!='#000000';$('led').style.background=lc;$('led').style.boxShadow=lit?'0 0 10px 2px '+lc:'none';
 $('ledt').textContent=s.led_on?'':'light off';
 // home
 $('today').textContent=s.today.sessions+' / '+s.goal;$('todays').textContent=s.today.sessions>=s.goal?'goal reached':(s.goal-s.today.sessions)+' to go';
 $('focm').textContent=dur(s.today.minutes);$('desk').textContent=dur(s.today.desk);$('since').textContent=s.today.first_seen?'since '+s.today.first_seen:'today';
 $('petst').textContent=s.today.pets;
 $('qt').textContent=(s.timer.ringing?'ringing':s.timer.len?fmt(s.timer.left)+' left':'')+(s.timer.len&&s.timer.label?' \u00b7 '+s.timer.label:'');$('qtx').hidden=!s.timer.len&&!s.timer.ringing;
 const wx=s.weather;$('wx').textContent=wx.ok?'Outside: '+Math.round(wx.temp)+'°C, '+wx.word+' · '+Math.round(wx.min)+'–'+Math.round(wx.max)+'°C · '+wx.rain+'% chance of rain':'';
 if(first){$('len').value=s.focus_min;first=false}
 // stats
 $('streak').textContent=s.streak+(s.streak==1?' day':' days');$('best').textContent='best '+s.best;
 $('tot').textContent=s.sessions_total;$('toth').textContent='sessions · '+dur(s.minutes_total)+' focused';
 $('mood').textContent=s.mood+'%';$('moodb').style.width=s.mood+'%';$('petsall').textContent=s.pets_total+' pets ever';
 goal=s.goal;$('goalv').textContent=s.goal;
 const mx=Math.max(60,...s.week.map(d=>Math.max(d.m,d.k)));
 $('bars').innerHTML=s.week.map(d=>'<div title="'+dur(d.k)+' at the desk, '+dur(d.m)+' focused, '+d.s+' sessions"><u style="height:'+(d.k/mx*100)+'%"></u><b class="'+(d.s>=s.goal?'g':'')+'" style="height:'+(d.m?Math.max(3,d.m/mx*100):0)+'%"></b></div>').join('');
 $('days').innerHTML=s.week.map(d=>'<span>'+d.d+'</span>').join('');
 $('todayd').textContent=[s.today.first_seen?'first saw you at '+s.today.first_seen:'hasn’t seen you yet today','at the desk '+dur(s.today.desk),
  'longest sitting stretch '+dur(s.today.longest_sit),s.today.pets+' pets'].join(' · ');
 // senses
 $('sense').textContent=[s.cam?(s.present?'you’re here':'away'):'camera off',
  s.cam?'last movement '+(s.motion_age_s<0?'none yet':s.motion_age_s+' s ago')+(s.present_age_s>=0&&s.present_age_s!=s.motion_age_s?' (counted '+s.present_age_s+' s ago)':''):'',s.sitting_min>=0?'sitting '+s.sitting_min+' min':'',
  s.ldr>=0?'room light '+Math.round(s.ldr/40.95)+'%':'camera light '+s.light+'/255',s.dark?'dark':'',
  s.mic?'sound '+Math.round(s.mic_db)+' dB'+(s.music?' (music)':''):''].filter(Boolean).join(' · ');
 $('sys').textContent=['chip '+deg(s.chip_c)+(s.chip_max_c!=null?' (hottest '+deg(s.chip_max_c)+')':''),'wifi '+s.rssi+' dBm',
  'up '+(s.uptime<5400?Math.round(s.uptime/60)+' min':Math.round(s.uptime/3600)+' h'),Math.round(s.heap/1024)+' KB free'].join(' · ');
 // settings
 [...$('vol').children].forEach((b,i)=>b.className=i==s.volume?'on':'');
 $('ledb').textContent=s.led_on?'On':'Off';$('ledb').className='sw'+(s.led_on?' on':'');
 document.querySelectorAll('[data-set]').forEach(b=>{const v=s.settings[b.dataset.set];b.textContent=v?'On':'Off';b.className='sw'+(v?' on':'')});
 if(document.activeElement!=$('qf'))$('qf').value=s.settings.quiet_from;if(document.activeElement!=$('qto'))$('qto').value=s.settings.quiet_to;
 $('autob').className=s.bright<0?'on':'';if(!dragging){br.value=s.bright<0?s.bright_now:s.bright;$('brv').textContent=s.bright_now+'%'}
 $('wxs').textContent=!wx.set?'Off: add WEATHER_LAT and WEATHER_LON to secrets.h (your city is close enough) to get the morning forecast and weather on the clock.':
  wx.ok?Math.round(wx.temp)+'°C, '+wx.word+', '+Math.round(wx.min)+'–'+Math.round(wx.max)+'°C, '+wx.rain+'% chance of rain (Open-Meteo)':'Waiting for the first forecast…';
 $('build').textContent='built '+s.build;
 $('brs').textContent=brainText(s);$('lst').textContent=liveText(s);
 const can=s.settings.brain&&s.brain.connected;$('ctalk').textContent=s.listening?'Done':'Talk';$('ctalk').className=s.listening?'p':'';
 ['askb','csend','clook','ctalk'].forEach(i=>{$(i).disabled=!can||(!!(s.ask&&s.ask.open)&&!(i=='ctalk'&&s.listening));$(i).title=!can?'the laptop\u2019s brain is off or not running':s.ask&&s.ask.open?'it\u2019s still answering':i=='clook'?'hold something up to the buddy\u2019s camera and it tells you what it is':''});
 $('cst').textContent=brainText(s);if(s.chat_seq!=chatSeq)chatLoad(s.chat_seq);else chatDraw();
 $('mute').textContent=s.mute_s?'Unmute ('+Math.ceil(s.mute_s/60)+' min left)':'Mute 1 h';$('mute').className=s.mute_s?'on':'';
 $('chat').innerHTML=s.ask.id?('<b>you:</b> '+esc(s.ask.text)+'<br><b>it:</b> '+(s.ask.open?'<i>thinking\u2026</i>':s.reply.id==s.ask.id?esc(s.reply.text):'<i>no answer</i>')):'';
 $('foot').textContent=[s.time||'clock not set','wifi '+s.rssi+' dBm','up '+(s.uptime<5400?Math.round(s.uptime/60)+' min':Math.round(s.uptime/3600)+' h')].join(' · ')}
 catch(e){$('st').className='pill';$('st').textContent='offline'}}
function line(id,arr,lo,hi,col){const n=arr.length;if(!n){$(id).innerHTML='';return}
 let d='',pen=false;arr.forEach((v,i)=>{if(v==null){pen=false;return}const x=(i+120-n),y=40-(Math.min(hi,Math.max(lo,v))-lo)/(hi-lo)*38-1;d+=(pen?'L':'M')+x+' '+y.toFixed(1);pen=true});
 $(id).innerHTML='<path d="'+d+'" fill="none" stroke="'+col+'" stroke-width="1.6" vector-effect="non-scaling-stroke"/>'}
function last(a){for(let i=a.length-1;i>=0;i--)if(a[i]!=null)return a[i];return null}
async function hist(){if(page!='senses'||document.hidden)return;try{const h=await (await fetch('/api/history')).json();
 line('gl',h.light,0,100,'#ffd36e');line('gs',h.sound,-80,-20,'#8ecbff');
 const tv=h.temp.filter(v=>v!=null),tl=Math.min(30,...tv)-2,th=Math.max(60,...tv)+2;line('gt',h.temp,tl,th,'#ff8a8a');
 $('cl').textContent=last(h.light)!=null?last(h.light)+'%':'';$('cs').textContent=last(h.sound)!=null?last(h.sound)+' dB':'';
 $('ct').textContent=tv.length?Math.min(...tv)+'–'+Math.max(...tv)+'°C':'';
 if(h.moves){const n=h.moves.length,mm=Math.max(5,...h.moves);$('gm').innerHTML=h.moves.map((v,i)=>v?'<rect x="'+(i+120-n+0.15)+'" y="'+(40-v/mm*38)+'" width="0.7" height="'+(v/mm*38)+'" fill="#b48cff"/>':'').join('');
  $('cm').textContent=h.moves.filter(v=>v).length+' of '+n+' min'}
 $('gh').innerHTML=h.flags.map(f=>'<i style="background:'+(f&2?'var(--red)':f&1?'var(--acc)':'transparent')+'"></i>').join('');
 const here=h.flags.filter(f=>f&1).length;$('ch').textContent=h.flags.length?here+' of '+h.flags.length+' min':'collecting (one point a minute)'}catch(e){}}
const cam=$('cam'),cc=cam.getContext('2d'),off=document.createElement('canvas');off.width=160;off.height=120;
const oc=off.getContext('2d'),img=oc.createImageData(160,120);let camRun=false;
function camOn(){if($('pw').value)localStorage.bp=$('pw').value;if(!camRun){camRun=true;camLoop()}}
function camOff(){camRun=false;cam.style.display=$('camctl').style.display='none';$('camlock').style.display=''}
async function camLoop(){if(!camRun)return;const p=localStorage.bp;if(!p){camRun=false;return}
 try{const r=await fetch('/api/cam',{headers:{Authorization:'Basic '+btoa('buddy:'+p)}});
  if(r.status==401){delete localStorage.bp;camOff();$('pw').placeholder='wrong password, try again';return}
  const b=new Uint8Array(await r.arrayBuffer());
  if(b.length>=19392){$('camlock').style.display='none';cam.style.display='block';$('camctl').style.display='';
   for(let y=0;y<120;y++)for(let x=0;x<160;x++){const v=b[y*160+159-x],i=(y*160+x)*4;img.data[i]=img.data[i+1]=img.data[i+2]=v;img.data[i+3]=255}
   oc.putImageData(img,0,0);cc.imageSmoothingEnabled=false;cc.drawImage(off,0,0,320,240);
   cc.strokeStyle='#ff5c7a';cc.lineWidth=2;
   for(let gy=0;gy<12;gy++)for(let gx=0;gx<16;gx++)if(b[19200+gy*16+gx])cc.strokeRect((15-gx)*20+2,gy*20+2,16,16)}}
 catch(e){}
 setTimeout(camLoop,300)}
show();screen();
// Every 2 s, but every 0.5 s while you talk to it, so the live words keep up.
(function loop(){tick().finally(()=>setTimeout(loop,S&&(S.listening||S.ask&&S.ask.open)?500:2000))})();setInterval(screen,250);setInterval(hist,60000);
</script></body></html>)HTML";

static void sendText(int code, const String& body) {
  g_server.send(code, "text/plain", body + "\n");
}

static bool loggedIn() { return g_server.authenticate(UPDATE_USER, UPDATE_PASS); }

// Runs a console command and answers 200, or 400 when the reply is an error.
static void sendCommand(const String& line) {
  g_cmdOpen = !loggedIn();
  String r = runCommand(line, g_now);
  g_cmdOpen = false;
  sendText(r.startsWith("error") ? 400 : 200, r);
}

void webStart() {
#if USE_WIFI
  if (g_webStarted) return;
  // Any website you have open could post here too: browsers send along where a request
  // comes from, and only this page's own count. The laptop and curl send no Origin.
  static const char* keep[] = {"Origin"};
  g_server.collectHeaders(keep, 1);
  g_server.addMiddleware([](WebServer& s, Middleware::Callback next) -> bool {
    String from = s.header("Origin");
    if (s.method() != HTTP_GET && from.length() && !from.equalsIgnoreCase("http://" + s.hostHeader())) {
      sendText(403, "not from another site");
      return true;
    }
    return next();
  });
  g_server.on("/", HTTP_GET, [] { g_server.send_P(200, "text/html; charset=utf-8", DASHBOARD_HTML); });
  g_server.on("/api/state", HTTP_GET, [] { g_server.send(200, "application/json", stateJson(g_now)); });
  g_server.on("/api/history", HTTP_GET, [] { g_server.send(200, "application/json", historyJson()); });
  g_server.on("/api/screen", HTTP_GET, [] {
    if (g_framePrivate && !loggedIn()) {   // an answer from the laptop's own chat
      static const uint8_t dark[128 * 32 / 8] = {0};
      g_server.send_P(200, "application/octet-stream", (const char*)dark, sizeof dark);
      return;
    }
    g_server.send_P(200, "application/octet-stream", (const char*)display.getBuffer(), 128 * 32 / 8);
  });
  g_server.on("/api/focus", HTTP_POST, [] {
    if (g_server.hasArg("sec")) sendCommand("focus s" + g_server.arg("sec"));
    else sendCommand("focus " + g_server.arg("min"));
  });
  g_server.on("/api/stop", HTTP_POST, [] { sendCommand("stop"); });
  g_server.on("/api/skip", HTTP_POST, [] { sendCommand("skip"); });
  g_server.on("/api/pet", HTTP_POST, [] { sendCommand("pet"); });
  g_server.on("/api/goal", HTTP_POST, [] { sendCommand("goal " + g_server.arg("n")); });
  g_server.on("/api/event", HTTP_POST, [] {
    String type = g_server.arg("type");
    type.replace(" ", "");
    sendCommand("event " + type + " " + g_server.arg("text"));
  });
  g_server.on("/api/cmd", HTTP_POST, [] { sendCommand(g_server.arg("c")); });
  // The laptop's brain (laptop.h).
  g_server.on("/api/chat", HTTP_GET, [] { g_server.send(200, "application/json", chatJson()); });
  g_server.on("/api/ask", HTTP_POST, [] {
    String t = g_server.arg("text");
    bool look = g_server.arg("look") == "1";
    bool open = !loggedIn();
    if (look && open) { sendText(401, "login required"); return; }
    if (!t.length() && look) t = "what's this?";
    laptopAsk(t, g_now, look, open);
    sendText(200, "ok");
  });
  g_server.on("/api/listen", HTTP_POST, [] {
    if (g_server.arg("stop") == "1") { listenEnd(g_now, true); sendText(200, "ok"); return; }
    if (!loggedIn()) { sendText(401, "login required"); return; }
    sendText(listenStart(g_now, true) ? 200 : 409, "listening");
  });
  g_server.on("/api/warm", HTTP_POST, [] { g_warmAt = g_now; sendText(200, "ok"); });
  g_server.on("/api/hearing", HTTP_POST, [] { laptopHearing(g_server.arg("text"), g_now); sendText(200, "ok"); });
  g_server.on("/api/heard", HTTP_POST, [] {
    sendText(laptopHeard(g_server.arg("id").toInt(), g_server.arg("text")) ? 200 : 409, "ok");
  });
  // A recording of your room, so the login, like the camera.
  g_server.on("/api/rec", HTTP_GET, [] {
    if (!g_server.authenticate(UPDATE_USER, UPDATE_PASS)) { sendText(401, "login required"); return; }
    // ?from=N: live, while you're still talking: the raw 16-bit samples from N
    // on, so the laptop can write down what you've said so far and get its
    // answer ready before you've finished.
    if (g_server.hasArg("from")) {
      size_t n = g_recN, from = min((size_t)max(0L, g_server.arg("from").toInt()), n);
      g_server.sendHeader("X-Rec-N", String((unsigned)n));
      g_server.sendHeader("X-Listen-Seq", String(g_listenSeq));
      g_server.sendHeader("X-Listening", g_listening ? "1" : "0");
      g_server.sendHeader("Cache-Control", "no-store");
      g_server.send_P(200, "application/octet-stream", (const char*)(g_recBuf + REC_HDR + from * 2), (n - from) * 2);
      return;
    }
    if (!g_recReady || g_listening) { sendText(404, "no recording"); return; }
    g_server.sendHeader("X-Rec-Seq", String(g_recSeq));
    g_server.sendHeader("Cache-Control", "no-store");
    g_server.send_P(200, "audio/wav", (const char*)g_recBuf, REC_HDR + g_recN * 2);
  });
  // The photo is of your room, so both need the login, like the camera view.
  g_server.on("/api/snap", HTTP_POST, [] {
    if (!g_server.authenticate(UPDATE_USER, UPDATE_PASS)) { sendText(401, "login required"); return; }
    unsigned long wait = constrain(g_server.arg("wait").toInt(), 0, 6000);
    sendText(snapRequest(g_now, g_server.hasArg("wait") ? wait : 2500) ? 202 : 409, "taking");
  });
  g_server.on("/api/snap", HTTP_GET, [] {
    if (!g_server.authenticate(UPDATE_USER, UPDATE_PASS)) { sendText(401, "login required"); return; }
    if (g_snapState == SNAP_WAIT || g_snapState == SNAP_TAKING) { sendText(202, "taking"); return; }
    if (g_snapState != SNAP_READY || !g_snapLen) { sendText(404, "no photo"); return; }
    g_server.sendHeader("X-Snap-Seq", String(g_snapSeq));
    g_server.sendHeader("Cache-Control", "no-store");
    g_server.send_P(200, "image/jpeg", (const char*)g_snapBuf, g_snapLen);
  });
  g_server.on("/api/reply", HTTP_POST, [] {
    bool ok = laptopReply(g_server.arg("id").toInt(), g_server.arg("text"), g_server.arg("screen"),
                          g_server.arg("photo") == "1");
    sendText(ok ? 200 : 409, ok ? "ok" : "no such question");
  });
  g_server.on("/api/tell", HTTP_POST, [] {
    bool ok = laptopTell(g_server.arg("text"), g_server.arg("screen"), g_server.arg("private") == "1");
    sendText(ok ? 200 : 409, ok ? "ok" : "busy");
  });
  g_server.on("/api/lines", HTTP_POST, [] {
    String kind = g_server.arg("kind");
    for (int k = 0; k < LK_COUNT; k++) {
      if (kind == LINE_KIND_NAME[k]) { sendText(200, String(laptopSetLines((LineKind)k, g_server.arg("plain")))); return; }
    }
    sendText(400, "unknown kind");
  });
  g_server.on("/api/brain", HTTP_POST, [] {
    g_brainSeenAt = g_now;
    g_brainOn = g_server.arg("on") == "1";
    g_brainLoaded = g_server.arg("loaded") == "1";
    g_brainBusy = g_server.arg("busy") == "1";
    strlcpy(g_brainModel, g_server.arg("model").c_str(), sizeof(g_brainModel));
    strlcpy(g_brainNote, g_server.arg("note").c_str(), sizeof(g_brainNote));
    sendText(200, g_set.brain ? "on" : "off");   // the dashboard's switch, for the laptop to follow
  });
  g_server.on("/api/cam", HTTP_GET, [] {
    // Plain 401 without a WWW-Authenticate challenge: the page asks for the
    // password itself, and a challenge would make the browser pop its own box.
    if (!g_server.authenticate(UPDATE_USER, UPDATE_PASS)) { sendText(401, "login required"); return; }
    if (!g_camOk || !g_camView) { sendText(503, "camera off"); return; }
    g_camViewUntil = g_now + 3000;  // keep frames coming while the page keeps asking
    static uint8_t out[CAM_VIEW_W * CAM_VIEW_H + 16 * 12];
    memcpy(out, g_camView, CAM_VIEW_W * CAM_VIEW_H);
    memcpy(out + CAM_VIEW_W * CAM_VIEW_H, g_camMask, sizeof g_camMask);
    g_server.send_P(200, "application/octet-stream", (const char*)out, sizeof out);
  });
  g_server.onNotFound([] { sendText(404, "not found"); });
  g_updater.setup(&g_server, "/update", UPDATE_USER, UPDATE_PASS);
  g_server.begin();
  g_lineServer.begin();
  if (MDNS.begin(HOSTNAME)) MDNS.addService("http", "tcp", 80);
  g_webStarted = true;
  Serial.println("[web] dashboard up");
#endif
}

void webService() {
#if USE_WIFI
  if (g_webStarted) {
    g_server.handleClient();
    lineService(g_now);
  }
#endif
}
