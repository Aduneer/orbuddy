"""The buddy's memory: a folder of plain Markdown notes (an Obsidian vault works), shared
by the brain and live talk.

    About you.md          what you told it to remember, one line each, with the date
    Forgotten.md          what you told it to forget (kept, so a wrong forget can be undone by hand)
    Diary/2026-12-21.md   every exchange of the day, one line each; a summary added later

Remembering and forgetting are your own words caught by a pattern (`command`), never a
model's decision: a small model asked to decide "remembered" things nobody asked it to.
Recall is plain word overlap, no embeddings: the facts are few and short, and the diary
is searched only when the question shares words with it or asks about the past.
Everything stays on the laptop."""

import difflib
import re
import threading
from datetime import date, datetime, timedelta
from pathlib import Path

LOCK = threading.Lock()
FACTS = "About you.md"
FORGOTTEN = "Forgotten.md"
DIARY = "Diary"
FACTS_HEAD = ("# About you\n\nWhat you asked the buddy to remember. Edit freely: it reads this "
              "file before answering. One line each.\n\n")

# "remember that my sister is called Nora", "don't forget I have an exam on Friday",
# "note that...", "forget that...", "forget about the exam". Final words only.
REMEMBER = re.compile(r"^(?:(?:hey|ok(?:ay)?|so|and|please|buddy)[, ]+)*(?:can you |could you |please |pls )*"
                      r"(?:remember|don'?t forget|do not forget|make a note|note|keep in mind)"
                      r"(?: that| this|:)?[, ]+(.{3,300}?)[.!?]*$", re.I)
FORGET = re.compile(r"^(?:(?:hey|ok(?:ay)?|so|and|please|buddy)[, ]+)*(?:can you |could you |please )*"
                    r"forget(?: that| about| the fact that)?[, ]+(.{2,200}?)[.!?]*$", re.I)
# "Add to memory that...", "put ... in your memory"; and "add that to memory", "remember
# that", which mean what was just said (the brain works out what: Brain.that_fact). Until
# 2026-12-21 the model just said it had saved these.
_LEAD = r"^(?:(?:hey|ok(?:ay)?|so|and|please|buddy)[, ]+)*(?:can you |could you |please |pls )*"
_TO_MEMORY = r"(?:to|in|into)(?: your| the| my)? (?:memory|memories|notes)"
ADD = re.compile(_LEAD + rf"(?:(?:add|save|put|write|store) (?:it |this |that )?{_TO_MEMORY}(?: that|:)?[, ]+(?P<a>.{{3,300}}?)"
                 rf"|(?:add|save|put|write|store) (?P<b>.{{3,300}}?) {_TO_MEMORY})[.!?]*$", re.I)
THAT = re.compile(_LEAD + rf"(?:(?:add|save|put|write|store|note|remember|keep) (?:that|this|it)(?: down)?(?: {_TO_MEMORY})?"
                  rf"|(?:add|save) {_TO_MEMORY})(?: please)?[.!?]*$", re.I)
# Questions about the past, which get the recent days' summaries.
# "What do you know about me?": the facts are the answer, so they're listed, not held back.
ABOUT_ME = re.compile(r"\b(what do you (?:know|remember) about me|what have i told you|what do you remember|"
                      r"what's in your memory|what is in your memory|tell me what you know)\b", re.I)
PAST = re.compile(r"\b(yesterday|last (?:week|time|night|days?)|the other day|earlier this week|"
                  r"did i (?:say|tell|mention)|what did (?:i|we)|do you remember|you remember|"
                  r"what do you (?:know|remember) about me|have i (?:told|said))\b", re.I)
STOP = set("""a an the and or but if so of to in on at by for with from about as is are was were be been
being am do does did have has had i me my mine you your yours we our us they them their it its this that
these those what which who whom when where why how not no yes can could would should will shall may might
must just really very too also there here then than some any all more most much many like get got okay ok
hey buddy please tell say said know think want need make let remember forget thing things something""".split())


def vault(cfg):
    return Path(str(cfg.get("vault") or "~/Documents/Buddy")).expanduser()


def words(text):
    """Content words, lightly stemmed: "exams" matches "exam"."""
    out = set()
    for w in re.findall(r"[a-z0-9']+", text.lower()):
        w = w.strip("'")
        if len(w) < 3 or w in STOP:
            continue
        out.add(w[:-1] if w.endswith("s") and len(w) > 4 else w)
    return out


def command(text, that=False):
    """("remember", fact) or ("forget", what) when your words ask for it, else None. With
    that=True also ("that", ""): remember what was just said."""
    t = text.strip()
    if THAT.match(t):
        return ("that", "") if that else None
    m = ADD.match(t)
    if m:
        fact = (m.group("a") or m.group("b")).strip().strip("\"'")
        return "remember", fact[0].upper() + fact[1:]
    m = FORGET.match(t)
    if m and not re.match(r"(?i)^(it|that|this|about it)$", m.group(1).strip()):
        return "forget", m.group(1).strip()
    m = REMEMBER.match(t)
    if m:
        fact = m.group(1).strip().strip("\"'")
        if not re.match(r"(?i)^(me|me\?|when|what|how|where|who|why|if|whether)\b", fact):   # "remember when..." is a question
            return "remember", fact[0].upper() + fact[1:]
    return None


def _facts_file(cfg):
    return vault(cfg) / FACTS


def facts(cfg):
    """[(text, added)], oldest first, read fresh each time: you may have edited it."""
    try:
        text = _facts_file(cfg).read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    out = []
    for line in text.splitlines():
        m = re.match(r"^\s*[-*]\s+(.+?)(?:\s+\((\d{4}-\d\d-\d\d)\))?\s*$", line)
        if m:
            out.append((m.group(1), m.group(2) or ""))
    return out


def _write_facts(cfg, items):
    p = _facts_file(cfg)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(FACTS_HEAD + "".join(f"- {t} ({d})\n" if d else f"- {t}\n" for t, d in items), encoding="utf-8")


_switched = 0


def switched():
    """Memory was just switched on or off (or live talk told to forget)."""
    global _switched
    _switched += 1


def since(cfg):
    """What to hold on to when something is said, for still() later: None with Memory off."""
    return _switched if cfg["memory"] else None


def still(cfg, at):
    """Whether what was said then may be written down now: Memory was on, and never off since."""
    return at is not None and at == since(cfg)


def remember(cfg, fact):
    """Saves a fact; a near-repeat updates the old one instead. What happened, for the model."""
    with LOCK:
        items = facts(cfg)
        low = fact.lower()
        for i, (t, _) in enumerate(items):
            if difflib.SequenceMatcher(None, t.lower(), low).ratio() > 0.85:
                items[i] = (fact, str(date.today()))
                _write_facts(cfg, items)
                return f"you already had this in your memory and updated it (tell them you've got it): {fact}"
        items.append((fact, str(date.today())))
        _write_facts(cfg, items)
        return f"you saved this to your memory, to remember from now on (tell them you'll remember): {fact}"


def forget(cfg, what):
    """Drops the facts that best match `what` ("everything" drops all), into Forgotten.md."""
    with LOCK:
        items = facts(cfg)
        if not items:
            return "your memory was already empty: there was nothing to forget"
        if re.match(r"(?i)^(everything|all of it|all that|it all|all)$", what.strip()):
            gone = items
        else:
            want = words(what)
            scored = [(len(want & words(t)) / max(1, len(want)), difflib.SequenceMatcher(None, t.lower(), what.lower()).ratio(), t, d)
                      for t, d in items]
            best = max(s[0] for s in scored)
            gone = [(t, d) for o, r, t, d in scored if (best > 0 and o == best and o >= 0.5) or r > 0.75]
            if not gone:
                return f"nothing in your memory matched \"{what}\", so nothing was forgotten; say so"
        _write_facts(cfg, [x for x in items if x not in gone])
        p = vault(cfg) / FORGOTTEN
        new = not p.exists()
        with p.open("a", encoding="utf-8") as f:
            if new:
                f.write("# Forgotten\n\nWhat you told the buddy to forget, in case it was a mistake: "
                        "move a line back to About you.md to undo.\n\n")
            for t, d in gone:
                f.write(f"- {t} (forgotten {date.today()})\n")
        # Said plainly: told "forgot: ..." the small model answered about the exam instead.
        return ("you erased this from your memory, as they asked; tell them it's forgotten and don't "
                "bring it up: " + "; ".join(t for t, _ in gone))


def drop(cfg, fact):
    """Takes exactly this fact off the list (the Memory page's ×), into Forgotten.md."""
    if any(t == fact for t, _ in facts(cfg)):
        with LOCK:
            _write_facts(cfg, [x for x in facts(cfg) if x[0] != fact])
            p = vault(cfg) / FORGOTTEN
            new = not p.exists()
            with p.open("a", encoding="utf-8") as f:
                if new:
                    f.write("# Forgotten\n\nWhat you told the buddy to forget, in case it was a mistake: "
                            "move a line back to About you.md to undo.\n\n")
                f.write(f"- {fact} (forgotten {date.today()})\n")
        return True
    return False


def days(cfg, most=14):
    """The newest diary days: date, how many exchanges, the summary if there is one, and
    the last few lines of talk."""
    out = []
    for p in sorted((vault(cfg) / DIARY).glob("????-??-??.md"), reverse=True)[:most]:
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        talk = _talk_lines(text)
        out.append({"day": p.stem, "n": len(talk),
                    "summary": [re.sub(r"^\s*-\s*", "", l) for l in _summary(text).splitlines() if l.strip()],
                    "last": [re.sub(r"\*\*", "", l)[:300] for l in talk[-6:]]})
    return out


def _diary(cfg, day):
    return vault(cfg) / DIARY / f"{day}.md"


def log(cfg, you, it, where="desk"):
    """One exchange into today's diary."""
    you, it = (re.sub(r"\s+", " ", s).strip() for s in (you, it))
    if not you or not it:
        return
    now = datetime.now()
    p = _diary(cfg, now.date())
    with LOCK:
        p.parent.mkdir(parents=True, exist_ok=True)
        new = not p.exists()
        with p.open("a", encoding="utf-8") as f:
            if new:
                f.write(f"# {now:%A %d %B %Y}\n\n## Talk\n\n")
            f.write(f"- {now:%H:%M} · {where} · **You:** {you} · **Buddy:** {it}\n")


def _talk_lines(text):
    return [l[2:] for l in text.split("## Summary")[0].splitlines() if l.startswith("- ")]


def _summary(text):
    return text.split("## Summary", 1)[1].strip() if "## Summary" in text else ""


def context(cfg, question, today_too=False, with_facts=True):
    """What to put in a prompt: the facts (all of them while they're few, else the ones
    that share words with the question), and from past days the lines that do, or the
    summaries when the question asks about the past. "" when there's nothing."""
    q = words(question)
    out = []
    items = facts(cfg) if with_facts else []
    if items:
        if sum(len(t) for t, _ in items) > 1500:
            ranked = sorted(items, key=lambda x: (len(q & words(x[0])), x[1]), reverse=True)
            items = [x for x in ranked[:10] if q & words(x[0])] + [x for x in items[-3:] if x not in ranked[:10]]
        head = ("Everything your human asked you to remember (they're asking about it now: tell them all "
                "of it, in your words)" if ABOUT_ME.search(question) else
                "Things your human asked you to remember (their own words; bring one up only when it fits, "
                "never list them unasked)")
        out.append(head + ":\n" + "\n".join(f"- {t}" for t, _ in items))
    elif with_facts and ABOUT_ME.search(question):
        # With nothing saved, asked what it knows, it made things up ("you move your hand a lot").
        out.append("IMPORTANT: you know nothing about your human yet; your memory is empty. Don't guess or "
                   "describe them. Say your memory's empty so far, and that they can tell you "
                   "\"remember that...\" for anything you should keep.")
    past = []
    asks_past = bool(PAST.search(question))
    today = date.today()
    for back in range(0 if today_too else 1, 15):
        day = today - timedelta(days=back)
        try:
            text = _diary(cfg, day).read_text(encoding="utf-8")
        except FileNotFoundError:
            continue
        when = "yesterday" if back == 1 else "today" if back == 0 else f"{day:%A %d %B}"
        if asks_past and back <= 7 and _summary(text):
            past.append(f"{when}: " + re.sub(r"\s+", " ", _summary(text))[:500])
        elif q:
            hits = [(len(q & words(l)), l) for l in _talk_lines(text)]
            hits = [(n, l) for n, l in hits if n >= (1 if asks_past else 2)]
            for n, l in sorted(hits, reverse=True)[:2]:
                past.append(f"{when}, " + re.sub(r"\*\*", "", l.split(" · ", 2)[-1])[:300])
        if len(past) >= 5:
            break
    if past:
        out.append("From your diary of past days (only if it helps answer):\n" + "\n".join(f"- {p}" for p in past))
    return "\n\n".join(out)


def facts_block(cfg):
    """Just the facts, for a system prompt that must stay the same turn after turn
    (live talk: llama-server keeps the prompt's start cached)."""
    items = facts(cfg)
    if not items:
        return ""
    return ("Things your human asked you to remember (their own words; bring one up only when it "
            "fits, never list them unasked):\n" + "\n".join(f"- {t}" for t, _ in items[-30:]))


SUMMARY_ASK = """Here is everything said between your human and you, a little desk buddy, on {day}:

{talk}

Write the day's diary summary: 3 to 6 short bullet points, plainly, in the third person
("they asked about..."): what they talked about, anything they planned, felt or decided,
and anything worth remembering later. Only what's in the talk above. Bullets only."""


def summary_due(cfg):
    """The oldest of the last 7 days with talk and no summary yet, or None."""
    for back in range(7, 0, -1):
        day = date.today() - timedelta(days=back)
        try:
            text = _diary(cfg, day).read_text(encoding="utf-8")
        except FileNotFoundError:
            continue
        if _talk_lines(text) and "## Summary" not in text:
            return day
    return None


def summarize(cfg, day, chat):
    """Writes the day's summary with `chat(prompt) -> text`. Returns it."""
    p = _diary(cfg, day)
    text = p.read_text(encoding="utf-8")
    talk = "\n".join(re.sub(r"\*\*", "", l) for l in _talk_lines(text))
    if len(talk) > 6000:                       # the small model's context: the start and the end
        talk = talk[:2500] + "\n...\n" + talk[-3500:]
    out = chat(SUMMARY_ASK.format(day=f"{day:%A %d %B %Y}", talk=talk)).strip()
    bullets = [re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", l).strip() for l in out.splitlines()]
    bullets = [b for b in bullets if len(b) > 3][:8]
    with LOCK:
        with p.open("a", encoding="utf-8") as f:
            f.write("\n## Summary\n\n" + "".join(f"- {b}\n" for b in bullets or ["(nothing to sum up)"]))
    return "\n".join(bullets)
