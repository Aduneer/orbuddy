"""Looking things up on the web, when you ask for it ("look up...", "search the web for...").

Wikipedia works as it is. With the address of a SearXNG in the settings (your own, or one that lets
programs in: its settings.yml needs "json" under search: formats) it searches the whole web there and
reads the first pages. What's sent: the search words, never the chat or your memories.

A page's text is only ever something to read: buddy_brain.do_web hands it to the model for the answer,
in a call that has no tools. Pages are fetched from public addresses only, never from your own network.
"""
import html
import http.client
import ipaddress
import json
import re
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser

# Wikipedia allows 10 requests a minute to a program it doesn't know, and 200 to one that says where its page is:
# https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits. Yours, if you publish a version of your own.
PROJECT = "https://github.com/Aduneer/orbuddy"
AGENT = "orbuddy/1.0" + (f" ({PROJECT})" if PROJECT else "")
WIKI = "https://en.wikipedia.org/w/api.php"
TIMEOUT = 8
PAGE_MAX = 1_500_000        # bytes read of a page

_LEAD = r"(?:^\W*(?:(?:hey|ok|okay|yo|buddy|hi)\W+)*|[,.:;!?]\s*|\b(?:you|please|pls|now|then|and|just|buddy|to me|let's|lets)[\s,]+)"
_WEB = r"(?:the )?(?:web|internet|net|online|google|wikipedia|wiki|searxng)"
ASKS = [re.compile(p, re.I) for p in (
    _LEAD + r"(?:search|look|check|browse|go)(?: it| this| that)?(?: up)?(?: on| in| through| to)? " + _WEB + r"\b(?: and (?:find|see|tell me|check))?(?:\s*(?:for|about|to see|to find|whether|if)\b|:)?\s*(.*)$",
    _LEAD + r"(?:search|look|find|check)(?: up| for| out)*\s+(.+?)\s+(?:up )?(?:on|in|using|from|via) " + _WEB + r"\b",
    _LEAD + r"(?:search|look|find|check)(?: up| for| out)*\s+(.+?)\s+(?:up )?online\b",
    _LEAD + r"google\s+(?!(?:is|was|has|had|maps?|docs?|drive|chrome|sheets|earth|play|home|translate|and|or|made|makes)\b)(.+)$",
    _LEAD + r"look up\s+(?!(?:at|to|from|and|there|in the sky|when (?:you|i|we|i'm|you're))\b)(.+)$",
    _LEAD + r"look\s+(it|that|this|him|her|them|.{2,60}?)\s+up\b",
    _LEAD + r"search for\s+(?!.*\b(?:file|files|folder|folders|document|laptop|computer|pc|desk|room|keys)\b)(.+)$",
    r"\bwhat (?:does|do) " + _WEB + r" (?:say|know) (?:about|on)\s+(.+)$",
)]
_NOTHING = re.compile(r"(?:things?|stuff|something|anything|everything|information|info|the answer)(?: up)?", re.I)
_TAIL = re.compile(r"\W*(?:\b(?:please|pls|for me|now|quickly|thanks|thank you|and (?:tell|let|give|explain|summari[sz]e|say)\b.*)\W*)+$", re.I)
VAGUE = re.compile(r"\b(?:it|its|that|this|them|they|their|he|she|him|her|his|these|those|there|one|same)\b", re.I)

QUERY = ("You turn a request into search words. Reply with the search words only: no quotes, no explanation.")


def ask(q):
    """What q wants looked up: the words for it, "" when they lie in what was said before, None when it isn't asked for."""
    if len(q) > 400:
        return None
    for p in ASKS:
        m = p.search(q)
        if m:
            what = _TAIL.sub("", m.group(1) or "").strip(" \t\"'“”?!.,:;")
            what = re.sub(r"^me\s+", "", what)
            if re.fullmatch(VAGUE.pattern + r"(?: up)?", what, re.I):
                return ""
            if _NOTHING.fullmatch(what):          # "can you look things up online?": a question about what it can do
                return None
            return what
    return None


def query_prompt(q, what, history, wiki):
    said = "".join(f"They said: {a}\nYou said: {b}\n" for a, b in history)
    want = ("the title of the Wikipedia article that would have the answer, 1 to 5 words, the thing itself (for \"how tall is the eiffel "
            "tower\": Eiffel Tower), without what they want to know about it" if wiki else "good search words, 2 to 8 words")
    return f"{said and 'Before this:' + chr(10) + said + chr(10)}The request: {q}\n{'What to find: ' + what + chr(10) if what else ''}Write {want}."


def tidy(t):
    """The model's search words, as one short line."""
    t = (t or "").strip().splitlines()[0] if (t or "").strip() else ""
    t = re.sub(r"^\W*(?:search words|title|query|article)\s*:\s*", "", t, flags=re.I)
    return re.sub(r"\s+", " ", re.sub(r"[\"“”*`<>\[\]{}|#]", "", t)).strip(" .,:;")[:120]


# ---- getting there

KEPT = {}                    # what Wikipedia said in the last ten minutes: a second question about it doesn't ask again


def wiki(**params):
    key, now = json.dumps(params, sort_keys=True), time.monotonic()
    for k in [k for k, (at, _) in KEPT.items() if now - at > 600]:
        KEPT.pop(k, None)
    if key not in KEPT:
        params.update(format="json", formatversion=2, redirects=1, action="query")
        try:
            d = fetch_json(WIKI, params)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503):
                raise
            wait = e.headers.get("Retry-After") or ""
            wait = int(wait) if wait.isdigit() else 5
            if wait > 8:
                raise
            time.sleep(wait)
            d = fetch_json(WIKI, params)
        KEPT[key] = now, d.get("query", {})
        while len(KEPT) > 40:
            del KEPT[next(iter(KEPT))]
    return KEPT[key][1]


def fetch_json(url, params):
    r = urllib.request.Request(url + "?" + urllib.parse.urlencode(params), headers={"User-Agent": AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(r, timeout=TIMEOUT) as f:
        return json.loads(f.read(6_000_000))


def public(host, port):
    """An address to connect to, if every one the name has is out on the internet: a search result can't send us to your router."""
    found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not found or not all(ipaddress.ip_address(a[4][0].split("%")[0]).is_global for a in found):
        raise ValueError("not a public address")
    return found[0][4][0]


def trust():
    """Checks a site's certificate the way Windows does (truststore comes with huggingface_hub): Python alone doesn't
    know the ones Windows fetches only when it needs them."""
    try:
        import truststore
        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except ImportError:
        return ssl.create_default_context()


def get_page(url):
    """A web page's HTML. Connects to the very address it checked, at every redirect."""
    end = time.monotonic() + TIMEOUT
    for _ in range(4):
        u = urllib.parse.urlsplit(url)
        if u.scheme not in ("http", "https") or not u.hostname or u.username or u.port not in (None, 80, 443):
            raise ValueError("not a web page's address")
        port = u.port or (443 if u.scheme == "https" else 80)
        sock = socket.create_connection((public(u.hostname, port), port), timeout=5)
        try:
            if u.scheme == "https":
                sock = trust().wrap_socket(sock, server_hostname=u.hostname)
            c = http.client.HTTPConnection(u.hostname, port, timeout=5)
            c.sock = sock
            c.request("GET", urllib.parse.quote(u.path or "/", safe="/%:@!$&'()*+,;=~-._") + ("?" + urllib.parse.quote(u.query, safe="/%:@!$&'()*+,;=~-._?") if u.query else ""),
                      headers={"User-Agent": AGENT, "Accept": "text/html", "Accept-Language": "en", "Connection": "close"})
            r = c.getresponse()
            if r.status in (301, 302, 303, 307, 308) and r.getheader("Location"):
                url = urllib.parse.urljoin(url, r.getheader("Location"))
                continue
            kind = r.getheader("Content-Type") or ""
            if r.status != 200 or "html" not in kind and "text/plain" not in kind:
                raise ValueError(f"no page ({r.status}, {kind[:40]})")
            body = b""
            while len(body) < PAGE_MAX and time.monotonic() < end:
                part = r.read1(65536)
                if not part:
                    break
                body += part
            m = re.search(r"charset=[\"']?([\w-]+)", kind) or re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", body[:3000])
            code = m.group(1) if m else "utf-8"
            try:
                return body.decode(code if isinstance(code, str) else code.decode(), "replace")
            except LookupError:
                return body.decode("utf-8", "replace")
        finally:
            sock.close()
    raise ValueError("too many redirects")


class Text(HTMLParser):
    """A page's paragraphs, without its menus, scripts and hidden parts."""
    SKIP = {"script", "style", "noscript", "svg", "nav", "header", "footer", "aside", "form", "button", "select", "template", "iframe", "head"}
    BLOCK = {"p", "div", "li", "br", "tr", "h1", "h2", "h3", "h4", "h5", "td", "th", "section", "article", "blockquote", "pre", "dt", "dd"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip = [], []

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip.append(tag)
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if self.skip and tag in self.skip:
            while self.skip.pop() != tag:
                pass
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def page_text(source):
    t = Text()
    t.feed(source)
    lines = (re.sub(r"\s+", " ", x).strip() for x in "".join(t.out).split("\n"))
    return "\n".join(x for x in lines if len(x) > 40 or re.search(r"\d", x) and len(x) > 8)


# ---- searching

_SMALL = set("a an the of in on at to for and or is are was were be do does did how what when where who which why much many i me my you your "
             "it its that this with from by about search look up web online internet wikipedia tell find google please".split())


def best(text, words, room):
    """The parts of a long text that have most of the question's words, in their order; the start always."""
    parts = [p.strip() for p in re.split(r"\n+", text) if p.strip() and not re.fullmatch(r"=+.*=+", p.strip())]
    cut_ = []
    for p in parts:                      # a very long paragraph, by sentences
        while len(p) > 900:
            at = p.rfind(". ", 300, 900) + 1 or 900
            cut_.append(p[:at].strip())
            p = p[at:].strip()
        cut_.append(p)
    want = {w[:6] for w in re.findall(r"[a-z0-9]{2,}", words.lower()) if w not in _SMALL}
    number = bool(re.search(r"\b(?:how (?:many|much|tall|high|big|old|long|far|deep|fast|heavy)|when|what year|height|population|age|date|price|cost)\b", words, re.I))

    def score(i):
        have = {w[:6] for w in re.findall(r"[a-z0-9]{2,}", cut_[i].lower())}
        s = len(want & have)
        return s + (0.7 if s and number and re.search(r"\d", cut_[i]) else 0) + (2.5 if i == 0 else 0) - i * 0.001

    take, used = [], 0
    for i in sorted(range(len(cut_)), key=score, reverse=True):
        if used + len(cut_[i]) > room and take:
            continue
        if score(i) < 1 and take:
            break
        take.append(i)
        used += len(cut_[i])
        if used >= room * 0.9:
            break
    return "\n".join(cut_[i] for i in sorted(take))[:room]


def article(title):
    """The longest start of title that's an article: "Marie Curie birth date" is Marie Curie, where a search finds her relatives."""
    w = title.split()
    least = 1 if len(w) < 3 else 2
    tries = [t for n in range(len(w), least - 1, -1) for t in dict.fromkeys((" ".join(w[:n]), " ".join(x[:1].upper() + x[1:] for x in w[:n])))][:20]
    q = wiki(titles="|".join(tries), prop="pageprops", ppprop="disambiguation")
    to = {m["from"]: m["to"] for k in ("normalized", "redirects") for m in q.get(k, [])}
    there = {p["title"] for p in q.get("pages", []) if not p.get("missing") and not p.get("invalid") and "disambiguation" not in p.get("pageprops", {})}
    for t in tries:
        end = t
        for _ in range(3):
            end = to.get(end, end)
        if end in there:
            return end
    return None


def wikipedia(title, question, room):
    """[(title, address, text)]: the article of that name if there is one, else the first two its search finds."""
    names = [article(title)]
    if not names[0]:
        found = wiki(list="search", srsearch=title, srlimit=5, srprop="").get("search", [])
        names = [s["title"] for s in found if "(disambiguation)" not in s["title"]][:2]
    pages = [p for n in names for p in wiki(titles=n, prop="extracts|info", inprop="url", explaintext=1).get("pages", []) if p.get("extract")]
    share = room // max(1, len(pages))
    return [(p["title"], p["fullurl"], best(p["extract"], question + " " + title, share)) for p in pages]


def searxng(base, words, question, room):
    d = fetch_json(base + "/search", {"q": words, "format": "json", "language": "en"})
    found, seen = [], set()
    for r in d.get("results") or []:
        u = str(r.get("url") or "")
        host = urllib.parse.urlsplit(u).hostname
        if not re.match(r"https?://", u) or not host or host in seen:
            continue
        seen.add(host)
        found.append((plain(r.get("title")) or host, u, plain(r.get("content"))))
        if len(found) == 4:
            break

    def read(f):
        try:
            return page_text(get_page(f[1]))
        except Exception:                 # closed to programs, slow, or not a page: the search's own words about it stay
            return ""
    with ThreadPoolExecutor(4) as pool:
        texts = list(pool.map(read, found[:3])) + [""] * 4
    share = room // max(1, len(found))
    return [(t, u, (about + "\n" + best(full, question + " " + words, share - len(about))).strip()[:share]) for (t, u, about), full in zip(found, texts)]


def plain(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", str(t or "")))).strip()[:400]


def search(base, words, question, room):
    """(what it found, "") or ([], why not, for you to read)."""
    where = "your SearXNG" if base else "Wikipedia"
    try:
        return (searxng(base, words, question, room) if base else wikipedia(words, question, room)), ""
    except urllib.error.HTTPError as e:
        if base and e.code == 403:
            return [], "your SearXNG doesn't let programs in: add json under search: formats in its settings.yml"
        return [], f"{where} is busy" + (" and wants a short break. Ask me again in a minute" if e.code == 429 else f" ({e.code})")
    except (OSError, ValueError, http.client.HTTPException):
        return [], f"{where} didn't answer" + (". Is its address right, and is it running" if base else ". Is the internet on")
