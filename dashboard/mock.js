// Fake data for previewing the dashboard without the buddy (preview.py puts this
// in front of the page's own script). Replaces fetch: GETs answer from ST and H
// below, every other request answers "ok" and is logged in window.__log, so a
// test can check what a button sent.
window.__log=[];
const ST={state:"focus",remaining:754,phase_min:25,phase_s:1500,focus_min:25,goal:4,today:{sessions:2,minutes:50,pets:3,desk:247,longest_sit:72,first_seen:"08:41"},streak:3,best:5,sessions_total:41,
minutes_total:900,pets_total:57,mood:68,attention:false,panel:true,expr:"neutral",cam:true,present:true,dark:false,light:121,motion_age_s:4,motion_x:0.2,
sitting_min:37,mic:true,mic_db:-61.3,mic_base:-63,mic_quiet:-70,sound:0.1,ldr:1020,volume:2,chip_c:52.4,chip_max_c:58.1,hot:false,hot_c:75,led_on:true,
led:"#8a2be2",bright:-1,bright_now:22,music:false,claps:3,time:"14:14",uptime:8000,rssi:-58,heap:182000,scene:"none",
timer:{left:263,len:300,ringing:false,label:'laundry'},mute_s:0,eye_break:false,weather:{set:true,ok:true,temp:4.2,max:6.1,min:-1.3,rain:70,word:"rain"},
settings:{glow:true,scenes:true,water:true,lunch:false,eyes:true,evening:true,quiet_from:23,quiet_to:7,scenesound:false,voice:false},build:"Dec 18 2026 15:02:11",
week:[{d:"F",m:30,s:1,k:180},{d:"S",m:0,s:0,k:20},{d:"S",m:100,s:4,k:260},{d:"M",m:75,s:3,k:300},{d:"T",m:120,s:5,k:410},{d:"W",m:25,s:1,k:150},{d:"T",m:50,s:2,k:247}]};
const H={step:60,light:[],sound:[],temp:[],flags:[]};
for(let i=0;i<95;i++){H.light.push(i<40?28:i<60?null:22+Math.round(Math.sin(i/6)*3));H.sound.push(Math.round(-65+Math.sin(i/4)*6+(i%17==0?20:0)));H.temp.push(i<10?null:48+Math.round(Math.sin(i/20)*4));H.flags.push(i<30?1:i<55?3:i<70?0:1)}
H.moves=H.flags.map((f,i)=>f?(i*7)%9:(i%11==0?1:0));
ST.present_age_s=40;
ST.settings.brain=true;ST.brain={connected:true,seen_s:2,loaded:true,busy:false,model:'Gemma 4 E4B',note:'',lines:{idle:6,greet:3,pet:4,evening:3}};ST.ask={id:3,open:false,text:'do you like rain?'};ST.reply={id:3,text:"not really... i like it better when you're dry and cozy at the desk"};
ST.chat_seq=6;ST.snap={seq:2,state:3};ST.ask.look=false;ST.ask.voice=false;ST.listening=false;ST.mic='buddy';ST.rec_seq=0;ST.listen_seq=0;ST.waves=0;ST.peeks=0;ST.hearing='';ST.mode='normal';ST.talking=false;ST.sulk=false;ST.sulk_pats=0;ST.ignored_min=0;ST.gaming=false;ST.brain.warm_s=-1;
const CHAT={seq:4,msgs:[{you:true,text:'remind me in 5 minutes to take the laundry out'},{you:false,text:'Okay... laundry in five minutes. I will watch the clock for you! *tilts head*'},{you:true,text:'do you like rain?'},{you:false,text:"not really... i like it better when you're dry and cozy at the desk"},{you:true,text:"what's this?"},{you:false,photo:2,text:"oh! that's a blue coffee mug... is it tea time? *leans closer*"}]};
const SNAP='<svg xmlns="http://www.w3.org/2000/svg" width="640" height="480"><rect width="640" height="480" fill="#5a5048"/><rect x="230" y="150" width="170" height="210" rx="18" fill="#3b6fb6"/><path d="M400 200h40a40 40 0 0 1 0 100h-40" stroke="#3b6fb6" stroke-width="22" fill="none"/></svg>';
window.fetch=async(u,o)=>{__log.push((o&&o.method||'GET')+' '+u);
 if(u=='/api/state')return new Response(JSON.stringify(ST));
 if(u=='/api/history')return new Response(JSON.stringify(H));
 if(u=='/api/chat')return new Response(JSON.stringify(CHAT));
 if(u=='/api/snap'&&!(o&&o.method))return new Response(new Blob([SNAP],{type:'image/svg+xml'}),{headers:{'X-Snap-Seq':'2'}});
 if(u=='/api/screen'){const b=new Uint8Array(512);for(let i=0;i<512;i++)b[i]=(i%128>30&&i%128<60)||(i%128>70&&i%128<100)?0x3c:0;return new Response(b)}
 return new Response('ok')};
