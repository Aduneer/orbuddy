# Live talk: how it got fast (the talk-ahead spike)

The measurements behind brain/live_talk.py, round by round as they were made in the
spike (its talk_ahead.py and view.html became live_talk.py and live.html). Early rounds describe things since changed: the later rounds win.

All of it was measured on one laptop (RTX 3060, 6 GB), with LM Studio's llama.cpp and the voices in WSL. The numbers from
round 7 on have **Kokoro on the graphics card** (`voice/kokoro_setup.sh --gpu`); up to round 6 it ran on the processor, as the
one that Set up installs does (round 6: 1.07 s on average). With exactly what Set up installs
(its llama.cpp, Gemma 4 E2B, Kokoro on the processor) six questions took 1.09-1.65 s, 1.4 s on average. That llama.cpp is about as fast as
LM Studio's: 127 tokens a second against 132, on E2B.

Run: `brain\.venv\Scripts\python.exe talk_ahead.py`
(live, laptop mic and speaker), `--wav tests\q1.wav` offline, `--no-guess` for the old way.
`run_all.sh` ran the six Kokoro test questions both ways. (The spike's own files, these two and
the `tests` folder, aren't in this repository.)

## What it does
- Whisper rewrites everything you've said so far, over and over, while you talk.
- Gemma 4 E2B (Bionic's own `llama-server.exe`, no Bionic app) **continues your words as raw
  text** after its `<|turn>user` marker: "Can you set a" -> "timer for me?", "How many legs
  does a spider" -> "have?" (~100%). Its odds of "end of turn" next tell whether you're done
  (94% after the full timer question; "What do you think about" -> " the", not done).
- Done -> your turn ends after 0.3 s of silence instead of 0.7, and the answer text is
  written already. At the end it goes straight to Caramel.

## Numbers (first sound after you stop talking, offline, real time)
| | without guessing | with |
|---|---|---|
| finished sentences (timer, spider) | 1.24-2.2 s | 1.07-1.10 s |
| others | ~1.25 s | ~1.25 s (no harm) |

Thinking must be off: `chat_template_kwargs: {enable_thinking: false}`
(`--reasoning-budget 0` alone didn't). Then the model answers in ~0.2 s, Caramel starts
~0.25 s later; the rest is the silence wait and Whisper.

## Dead ends
- Asking E2B *as a chat* to guess the rest of your sentence: it echoed what it heard.
- Rendering Caramel audio for every guess: only saves ~0.3 s, and it overloaded the card.
- **The 6 GB card:** Caramel 3.9 GB + Gemma 1.6 GB + Whisper = over. Whisper and Gemma
  running at once then stall (30 s to forever). Without Caramel both run in ~0.1 s.
  So Whisper is tiny.en on the CPU (~0.4 s a pass), which mishears ("spider hat").

## Next, if it's worth it
- Smaller models so all fits on the card: Whisper base.en on the GPU (0.06 s a pass)
  needs ~1 GB freed (a smaller LLM for the guessing, e.g. Gemma 3 270M / Qwen 0.6B).
- Risk with the short pause: a sentence that sounds finished mid-thought ("What do you
  think?" ... "about pizza") gets answered too early. Only live use will show how often.

## Round 2 (same day)
- Mic: by name, `--mic` (MME). Clicks: a frame is voice only with >50% of
  its energy in 80-4000 Hz; speech starts after 6 of 10 voiced frames, goes on while 2 of 3.
  (A 250 Hz floor lost a man's voice: it ended the turn after "set in".)
- Whisper base.en is back on the card: retested beside Caramel with every model, no stall
  (0.11-0.17 s a pass). `--stt-cpu` if it stalls again. Plain answers: ~1.06 s to first sound.
- Memory: the last 6 exchanges go into answers *and* the prediction prompt. Prompts come
  from each model's chat template (`/apply-template`, cut at a marker), so any GGUF works.
- `--llm e2b|qwen|g270`: E2B best (predicts "timer for me?", remembers "Pixel", end of turn
  0% on half sentences, 76-100% on whole ones). Gemma 3 270M: good end-of-turn, poor guesses,
  forgets. Qwen3 0.6B: never ends a turn, contradicts itself. Answers 0.05-0.1 s vs 0.2 s:
  not where the time goes. Models in `models/` (931 MB), delete if not wanted.
- The live page (`view.html`, http://127.0.0.1:47815/): heard words, next word in blue, the
  rest of the guess in grey, the top 5 next tokens with odds, the finished meter, and a
  running next-word score.

## Round 3: Winston mode
- Talk over it: the mic stays open for the whole session; the next turn's Ears listen while
  Caramel speaks and stop it when you start talking. Echo: speech has to beat 3x the echo of
  what the speaker played in the last 0.3 s (ratio learnt as it plays). Not testable offline:
  needs a live try (headphones make it trivial).
- Finishing your sentence: a 0.35 s pause mid-sentence with a confident ending ("Can you set
  a timer for" -> "me?", "What is the capital of" -> "France?") and Caramel says it ~0.4 s
  after your last word; stay quiet and it's the question, talk and it stops. While paused,
  Whisper only hears up to your last word (not Caramel's echo), and the turn waits up to
  0.5 s for a fresh prediction. `--no-finish` turns it off.
- Predictions: Whisper's "." / "?" on half sentences ("Can you set A?") told the model you
  were done. Cut off now; a "?"/"." token next counts towards "finished". Whole question to
  first sound: 0.60 s.
- The page is a HUD: orb (mic cyan, voice amber, end-of-turn arc green), next-token
  constellation (likelier = closer, bigger), transcript with Caramel's part in gold.

## Round 4: Lewis, controls, glass
- Lewis (Kokoro bm_lewis, the brain's Winston voice, on the CPU) vs Caramel, warm, first
  sound: Caramel 0.15-0.32 s, Lewis 0.55-0.9 s (Kokoro renders a whole first piece). But in
  the full loop Caramel froze a turn for 36 s (card crowding) and Lewis never did: Lewis
  1.0-1.5 s every time. So Lewis is the default; Caramel is a click away (it loads in ~13 s,
  and quits again when you switch back, if the spike started it).
- Rendering Lewis ahead (`--prerender`) made it worse: Kokoro's server takes one request at
  a time, so pre-made lines queued in front of the real one (6.7 s once). Off by default.
- The personality is the brain's Winston mode (`bb.MODES["winston"]["who"]`).
- Fixed: an ending it said for you counted as accepted if its line had already finished
  playing when you carried on ("How many legs does" -> "you have." -> "a spider have?").
- Page: WebGL liquid-glass orb (refraction, iridescent rim, cool listening / warm speaking,
  ripples on interrupts), glass cards, next-token pills, words fade in from a blur. Voice
  mute, mic mute and Lewis/Caramel in the dock; POST /control needs the per-start token
  (403 without). The orb renders at 0.6x and 45 fps to leave the card to Whisper and Gemma.

## Round 5: E4B, streaming, memory, the buddy's face
- Model: Gemma 4 E4B (Q4_K_M, per-layer table in RAM) is the default now. It guesses far
  better (E2B: "Can you set a" -> "glass of water for the master", E4B -> "timer for
  twenty minutes?"; "I'm feeling a bit" -> "under the weather today.") at 0.22 s a guess
  instead of 0.11. Card: 4.6 of 6 GB with Whisper, so Caramel (3.9 GB) doesn't fit beside
  it: the page greys Caramel out; `--llm e2b` brings it back.
- Answers stream sentence by sentence into the voice (Pieces -> Render), up to ~480
  tokens when they ask for more (the brain's LONG_ASK), ~120 otherwise. "Five sentences
  about Rome" came out whole; before, 80 tokens cut it at seven half-sentences.
- Memory: ~12k characters of past turns (~3k tokens), context 8192 per slot. Dropped in
  one go down to 60% when full, so the prompt's start stays cached.
- "(you cut me off)" was read out: it copies its own past answers. A cut-off answer is
  now remembered as what it got to say ("...").
- Endings are said for you only when the whole ending is likely: the chance of each of
  its words multiplied, at least 35% (`--sure`). "timer for" -> "fifteen minutes" was a
  coin toss said out loud; now its ghost on the page is as faint as it's unsure.
- Guess hits must match word for word (a word may differ by a letter or two): 0.85
  alike let "spike" stand for "spider", and it answered about spikes. Every guess of the
  turn counts, not only the last (a misheard later "a spy" threw away "a spider").
- llama-server runs two slots (-np 2): guesses on one, answers on the other. With one,
  the "you're done" guess waited ~0.7 s behind an answer, and so did the end of the turn.
  Answers are written only for plausible guesses (done, or 35% sure of the ending); one
  in progress is finished, and the turn waits for it if it's for what you said.
- Rendering ahead is back, gated: an ending once it's sure, an answer's first sentence
  once written for the newest guess; unused ones are cancelled (Kokoro stops at its next
  piece) - a wrong guess's long sentence once held the right one up 2.1 s.
  Best case now: "How many legs does a spider have?" -> first sound 0.51 s after the
  last word. Typical: 0.5-1.4 s on a hit, 1.3-1.9 s fresh. What's left: Kokoro's first
  piece takes ~0.8 s on the CPU; llama at -t 2 didn't change it.
- Whisper small.en: 0.2-0.4 s a pass against base.en's 0.06-0.17, and no better on the
  synthetic voice ("Time her for 25 minutes"). base.en stays; `--stt small.en` to try.
- Page: the buddy's own eyes in the orb (eyes.h ported: shapes, easing, blinks, carve-
  outs; looks down at your words, up at a sure guess, aside while thinking; mouth and
  stretch with the voice; wink when it finishes your sentence, ^ ^ when its answer was
  ready early, surprised when you cut in, sleepy with the mic off). Dashboard palette.
  Memory pane scrolls (full height); answers sit in a glass card that scrolls along.

## Round 6: answers ahead as streams, "Certainly.", the page reads your mind
Offline suite (7 questions, twice): first sound 1.07 s on average, 12 of 14 hits (the
two misses: "Tell me a joke about cats." is only guessed as the turn ends, after "Kath").
Long asks: 0.35 s (were 1.7-2.6 s). Short hits: 0.35-1.9 s, noisy run to run.
- Every answer ahead is a stream (Pieces) the turn takes over, even half-written; its
  first sentence is voiced as soon as it's written, not after the whole answer (0.6 s).
- Long asks are answered ahead too, once you sound finished, and start with an instant
  "Certainly." / "Right away." / "Of course." / "With pleasure." (rendered at start; the
  model's own "Certainly, sir." is dropped). Rome: 1.74 s -> 0.35 s.
- Two answers ahead at a time (-np 3). One answering a mid-sentence guess stops once it
  isn't one of the two newest guesses: early ones ("Can you set air" -> "conditioning?")
  took 1.8 s and slowed guesses to 0.56 s; stopping at the newest one only let a
  misheard "...on pe-" -> "peco?" kill the right "...on pizza?". Answers to finished-
  sounding guesses always run to the end.
- Renders ahead make only Kokoro's first piece (<= 6 words, first_piece() mirrors the
  server's split); the rest is asked for on a hit. A cancelled render still finishes its
  current piece: "...designed to assist with a considerable array of intellectual
  pursuits." held the right answer 1.7 s.
- Whisper: one decode per pass, capped at ~8 tokens a second of audio. A half-said count
  ("write five, six...") looped, and the default temperature fallback decoded it up to
  six times: a 2.3 s pass and a 1.9 s final one. The brain's Whisper has the same default.
- The guesser sometimes waited 0.2 s on a word that came while it was busy (missed
  notify); it now only waits when nothing is new. Guesses read 8 tokens, not 10.
- Kokoro is the floor: 0.33 s even for "Certainly.", ~0.75 s for a 6-word piece (int8
  and fp32 equally fast, 6 or 8 threads alike). On the card it would be ~0.05 s:
  onnxruntime-gpu in ~/kokoro, not installed (packages, ~1-2 GB, ask first).
- Memory lasts between runs (memory.json; offline tests don't touch it), Forget on the
  page empties it, a gauge shows how full it is and dims turns it has let go.
- Page: "answer ready" decodes in under your words while you're still talking (the
  answer before the question ends), violet rim on the orb meanwhile; pills show whole
  possible endings with % when you pause ("futures", computed only in pauses: beside
  every guess they slowed guesses 0.22 -> 0.4 s); the answer lights up word by word as
  Lewis says it; a bar shows where the wait went (you stopped / words / voice); motes
  stream into the orb while you talk and out while it speaks; fixed the orb's edge seam
  (noise read by angle broke where the angle wraps).

## Round 7: Kokoro on the card, quicker ends of turn, into the buddy
Offline suite (7 questions, twice): first sound **0.70 s** on average, 13 of 14 hits
(round 6: 1.07 s, 12 of 14). Long asks 0.35 s; the spider 0.47-0.65 s (was 0.9-1.4).
- Kokoro (Lewis) on the graphics card: onnxruntime-gpu 1.32 in WSL ~/kokoro, the fp32
  model (fp16 was ~1.7x slower: 241 of its steps fell back to the CPU). A sentence it
  hasn't made before: 0.15-0.26 s, any length (the convolutions are set up per audio
  length; warming lengths 1-80 helped once, then nothing). 2 CPU threads beat 1, 4, 8.
  In the spike, beside llama and Whisper, 0.16-0.4 s. Pieces on the card are whole
  sentences. E4B + Whisper + Kokoro: 5.2 of the 6 GB. Kokoro's log was full of
  per-convolution warnings: logger severity 3.
- A one-token check before the full guess (does the next token end the sentence?):
  finished-sounding guesses in 0.06-0.23 s, silence before the turn ends 0.40 s (was
  0.66-0.98).
- The last live transcript counts as final if it reaches to within 0.15 s of your last
  voiced frame (turns end 0.34 s into the pause, before the pass that covers it):
  redoing it cost 0.25 s.
- Full guesses are streamed and dropped when newer words come (5-6 a question): a guess
  on old words took 0.69 s and the end of the turn waited behind it.
- "How many legs does a spider" answered ahead counts for "...a spider have?": up to two
  filler words after a guess (have, is, please, now, ...) don't change the question.
  Of several matches it takes one whose first sentence is written, then the exact one.
- Into the buddy: brain/live_talk.py + live.html (this spike, with the brain's bits),
  started from the tray, the settings window or the dashboard's new Live page (via the
  brain's /live launcher, which needs a click: it opens a mic). The brain unloads its
  own model and voices first and waits while live talk runs (like game mode); live
  talk's voice moves the buddy's face in Winston's look; it stops 45 s after its page
  closes, or from its End button. The dashboard and settings window went glass.

## Round 8 (in the brain): it does things, says hello, cleans up after itself
Offline suite (7 questions, twice): **0.77 s** on average, 13 of 14 hits; the timer
question 1.0-1.2 s (it's the one that now does something).
- Actions on the buddy (timers, focus, goal, quiet, tricks, summary): decided on the
  guess as the buddy's console commands ("timer 10 laundry"), the answer written as if
  done, run only on your final words, never offline. Gemma's tool calls (~30 tokens)
  took 0.6-1.2 s beside everything else; a grammar on the short commands was worse
  (llama.cpp checks it against Gemma's 262k vocabulary on the CPU: 0.1 s a token);
  plain short commands: 0.1-0.25 s, 21 of 21 test phrases right once labels keep only
  words you said and a trick you named wins (it copied the prompt's examples).
- Pinning plans to a slot made them queue behind each other: dropped. Four slots
  instead of three, and an answer ahead is listed before it plans, so the turn waits
  for that plan instead of making a second one beside it.
- An answer to a finished-sounding guess stops once you've said two more words: "Can
  you set A? Time..." held a slot 1.7 s while the right answer waited.
- The time, the weather and today's figures go in only when asked (the brain's "day"
  pattern matched "during the day": narrowed).
- Hello when the page opens (time of day, weather if worth it); a page that connects
  within 15 s gets it too; it stops when you talk.
- llama-server sits in a Windows job object: killed from outside, live talk once left
  it holding 3.5 GB of the card.

## Round 9: math, and a whiteboard
- Math: Kokoro read "$\frac{dy}{dx}$" as "dollar frac d y d x". Answers now keep LaTeX
  between $ signs; the page typesets it with KaTeX 0.19.1 (vendored, 600 KB) and the
  voice gets words from `mathspeak.py`, a small LaTeX reader: fractions ("d y by d x",
  "a half", "x plus 1 all over 2"), powers ("squared", "e to the minus x squared"),
  roots, integrals and sums with limits, limits, Greek, absolute values, primes.
- The whiteboard: asked to draw, E4B writes SVG shapes, streamed to the page one by one
  and drawn in stroke by stroke. Tree, house, car: recognisable; cat, rocket: not.
  5-14 s a drawing. It painted a navy background over the board every time until told
  the board is dark already (and the page drops a first full-board rect anyway).
- Plots: E4B writes "y = sin(x); x from -pi to pi" in 0.5-1.1 s and the page plots it
  with its own formula reader (implicit products, sin^2 x, asymptotes broken off).
- The spoken answer gets a note that it's drawing: "the whiteboard is drawing it" made
  it critique the drawing ("It appears the drawing is rather elementary").
- Caramel in live talk: picking it restarts llama-server with E2B (20.9 s), back to
  Lewis and E4B in 17.9 s. With Caramel and E2B the card holds 5.8 of 6 GB; E2B writes
  112-117 tokens a second (the first call after the swap read 18: warm-up).
- The whiteboard sizes by its top right corner or an expand button (kept in
  localStorage). Its legend's style first applied to KaTeX's own spans too and threw an
  exponent across the board.

## Round 10: Parakeet, and a full card
- Parakeet TDT 0.6B v2 on the processor hears instead of Whisper base.en on the card. 12 lines
  in one voice: 4 of 147 words wrong against 12; half-said sentences 5.7% against 12.2%.
- One word heard kept the guesser going round without a pause until the second one, which
  starved the pass that hears it: 0.5-0.9 s instead of 0.1-0.25. Now one word counts as seen.
- A talk froze: a line of Lewis took 23 s and Gemma never answered. Most likely the card was full:
  Kokoro's memory doubles in one go at a longer line (0.55 to 1.07 GB; now ~0.8). Gemma's memory
  of the talk is in 8 bits (165 MB less). If Lewis is silent for 5 s on the card, he's moved to
  the processor and says the line again; and talking over a line that hasn't started ends the wait.
