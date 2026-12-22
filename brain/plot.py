"""Graphs, for the chat and live talk: the model writes the formula, plot.js reads and
draws it (its own little parser, never eval). `picture` is the same graph as a PNG, for
Discord: keep the two readers in step."""

import io
import math
import re

# Live talk's whiteboard: already asked to draw, is it a graph?
MATHS = (r"function|parabola|hyperbola|sine|cosine|tangent|sin|cos|tan|exponential|logarithm|log|ln|sqrt|"
         r"square root|squared|cubed|quadratic|cubic|polynomial|y ?=|f ?\( ?x|e ?\^|x ?\^|\d ?x|x ?[-+*/²³]|bell curve|gaussian")
# Words that are only maths next to an x: "draw a tan dog", "show me the log".
SURE = re.sub(r"\|sin\|cos\|tan\|", r"|(?:sin|cos|tan|log|ln|sqrt) ?\\(? ?x|", MATHS).replace("|log|ln|sqrt|", "|")
PLOT_ASK = re.compile(r"\b(?:plot|graph|curve|" + MATHS + ")", re.I)

# The chat: a plain request. "What's the plot of Dune?" isn't one; a wrong hit only costs
# one short call, since an answer with no formula in it goes on as an ordinary question.
_LEAD = r"(?:(?:^|[,.:;!?])\W*|\b(?:you|please|pls|now|then|and|buddy|to|me|just)[\s,]+)"
CHAT_ASK = re.compile(
    _LEAD + r"(?:plot|graph)\b(?!\s*(?:twists?|holes?|lines?|armou?r|against|of\b|is\b|was\b|\?))"
    r"|\b(?:plot|graph|curve) (?:of|for)\b.{0,60}?\b(?:" + MATHS + ")"
    r"|" + _LEAD + r"(?:draw|sketch|show)\b.{0,60}?\b(?:" + SURE + ")", re.I)
FOLLOW = re.compile(r"\b(?:zoom|wider|narrower|range|from .+ to|add|also|too|instead|as well|compare|only|without|"
                    r"now (?:with|do|for)|and (?:sin|cos|tan|x|y))\b", re.I)
ASK = 'They want a graph: "{q}"\n'
FORM = ("Write each function to plot and its range of x, one per line, in exactly this form and nothing else:\n"
        "y = <the function of x>; x from <start> to <end>\n"
        "Write the function with x, numbers, + - * / ^ and brackets, sin cos tan exp ln log sqrt abs, pi and e. "
        "For a differential equation, plot one solution of it, with simple numbers for its constants. "
        "Only the functions they asked for: usually one line, at most 3.")
IT = re.compile(r"\b(?:it|that|this|them|those|these)\b", re.I)      # "plot it": what was just talked about
AGAIN = ("The graph they have now:\n{old}\nThey want it changed: \"{q}\"\nThe new graph keeps what they "
         "didn't change.\n")
CURVE = re.compile(r"y\s*=\s*([^;\n]+?)\s*[;,]\s*(?:for\s+)?x\s*(?:from|in|=|:)?\s*\[?\s*([^\s,\]]+)\s*"
                   r"(?:to|,|\.\.|\u2026|-)\s*([^\s\]]+)", re.I)


def plain_math(t):
    """A formula as the page's plotter reads it: "$\\frac{1}{2}x^{2}$" -> "((1)/(2))x^(2)"."""
    t = t.replace("$", "").replace("\\left", "").replace("\\right", "").strip().rstrip(".")
    for _ in range(3):
        t = re.sub(r"\\[dt]?frac\{([^{}]*)\}\{([^{}]*)\}", r"((\1)/(\2))", t)
    t = re.sub(r"\\sqrt\{([^{}]*)\}", r"sqrt(\1)", t)
    t = re.sub(r"\\(cdot|times)", "*", t)
    t = re.sub(r"\\(sin|cos|tan|exp|ln|log|pi|sqrt|abs)", r"\1", t)
    t = t.replace("{", "(").replace("}", ")").replace("\u2212", "-").replace("\u00b7", "*").replace("\u00d7", "*")
    return t.replace("\\", "").strip()


def read(text):
    """[{"expr", "from", "to"}] from what the model wrote, at most 3."""
    out = {}
    for m in CURVE.finditer(text or ""):          # one each: E2B gave sine twice, with two ranges
        i = {"expr": plain_math(m.group(1))[:200], "from": plain_math(m.group(2))[:40], "to": plain_math(m.group(3))[:40]}
        out.setdefault(i["expr"].replace(" ", ""), i)
    return list(out.values())[:3]


def words(items):
    return ", ".join(f"y = {i['expr']}" for i in items) + f" for x from {items[0]['from']} to {items[0]['to']}"


def prompt(q, old=None, said=""):
    """`said`: the last answer, for "plot it"."""
    if not old:
        return (f"You just told them: {said[:600]}\n" if said and IT.search(q) else "") + ASK.format(q=q) + FORM
    was = "\n".join(f"y = {i['expr']}; x from {i['from']} to {i['to']}" for i in old)
    return AGAIN.format(old=was, q=q) + FORM.replace("Only the functions they asked for: usually one line, at most 3", "At most 3 lines")


# ---- the graph as a picture (plot.js, in Python)

def _pow(a, b):
    r = a ** b
    return r if isinstance(r, float) else math.nan          # a negative to a fraction: complex here, nothing there


FN = {"sin": math.sin, "cos": math.cos, "tan": math.tan, "asin": math.asin, "acos": math.acos, "atan": math.atan,
      "arcsin": math.asin, "arccos": math.acos, "arctan": math.atan, "sinh": math.sinh, "cosh": math.cosh, "tanh": math.tanh,
      "exp": math.exp, "ln": math.log, "log": math.log10, "sqrt": math.sqrt, "abs": abs}
WORDS = sorted([*FN, "pi", "x", "e"], key=len, reverse=True)
COLOURS = ["#8ecbff", "#ffb454", "#b48cff"]


def formula(src):
    """y = f(x) as a function; ValueError for anything that isn't one."""
    s = re.sub(r"\s+", "", src.lower().replace("**", "^").replace("\u03c0", "pi").replace("math.", ""))
    t, i = [], 0
    while i < len(s):
        num = re.match(r"\d*\.?\d+", s[i:])
        name = next((n for n in WORDS if s.startswith(n, i)), None)
        if num:
            t.append(("n", float(num.group())))
            i += num.end()
        elif name:
            t.append(("f" if name in FN else "v", name))
            i += len(name)
        elif s[i] in "+-*/^()[]{}":
            t.append(("o", {"[": "(", "{": "(", "]": ")", "}": ")"}.get(s[i], s[i])))
            i += 1
        else:
            raise ValueError("cannot read " + s[i:])
    if len(t) > 120:
        raise ValueError("too long")
    p = 0

    def at(o):
        return p < len(t) and t[p] == ("o", o)

    def take():
        nonlocal p
        p += 1
        return t[p - 1] if p <= len(t) else ("end", "end")

    def two(f, a, b):
        return lambda x: f(a(x), b(x))

    def expr():
        a = term()
        while at("+") or at("-"):
            a = two((lambda m, n: m + n) if take()[1] == "+" else (lambda m, n: m - n), a, term())
        return a

    def term():
        a = unary()
        while True:
            if at("*") or at("/"):
                a = two((lambda m, n: m * n) if take()[1] == "*" else (lambda m, n: m / n), a, unary())
            elif p < len(t) and (t[p][0] in "nvf" or at("(")):
                a = two(lambda m, n: m * n, a, power())               # 2x, 3(x+1), x sin x
            else:
                return a

    def unary():
        if at("-"):
            take()
            a = unary()
            return lambda x: -a(x)
        if at("+"):
            take()
            return unary()
        return power()

    def power():
        b = call()
        if at("^"):
            take()
            return two(_pow, b, unary())
        return b

    def call():
        if p < len(t) and t[p][0] == "f":
            f = FN[take()[1]]
            if at("^"):                                                # sin^2 x
                take()
                e = unary()
                a = call()
                return lambda x: _pow(float(f(a(x))), e(x))
            a = atom() if at("(") else power()
            return lambda x: f(a(x))
        return atom()

    def atom():
        k, v = take()
        if k == "n":
            return lambda x: v
        if k == "v":
            return (lambda x: x) if v == "x" else (lambda x: math.pi) if v == "pi" else (lambda x: math.e)
        if (k, v) == ("o", "("):
            a = expr()
            if at(")"):
                take()
            return a
        raise ValueError(f"unexpected {v}")

    out = expr()
    if p < len(t):
        raise ValueError("left over")

    def f(x):
        try:
            y = float(out(x))
        except (ValueError, ZeroDivisionError, OverflowError):
            return math.nan
        return y if math.isfinite(y) else math.nan
    return f


def _nice(span):
    r = 10 ** math.floor(math.log10(span / 5))
    m = span / 5 / r
    return r * (1 if m < 1.5 else 2 if m < 3.5 else 5 if m < 7.5 else 10)


def _fmt(v):
    return "0" if abs(v) < 1e-9 else f"{v:.0e}" if abs(v) >= 1e5 or abs(v) < .001 else f"{float(f'{v:.4g}'):g}"


def picture(items):
    """The graph of read()'s items as a PNG, or None when none of them can be drawn."""
    from PIL import Image, ImageDraw, ImageFont
    curves = []
    for it in items:
        try:
            f, a, b = formula(it["expr"]), formula(it["from"])(0.0), formula(it["to"])(0.0)
        except (ValueError, RecursionError):
            continue
        if math.isfinite(a) and math.isfinite(b) and a != b:
            curves.append((f, min(a, b), max(a, b), it["expr"]))
    pts = [[(x, f(x)) for x in (a + (b - a) * i / 800 for i in range(801))] for f, a, b, _ in curves]
    ys = sorted(y for c in pts for _, y in c if math.isfinite(y))
    if not ys:
        return None
    x0, x1 = min(c[1] for c in curves), max(c[2] for c in curves)
    y0, y1 = ys[int(len(ys) * .02)], ys[math.ceil(len(ys) * .98) - 1]       # asymptotes don't flatten the rest
    if 0 < y0 < (y1 - y0) * .5:
        y0 = 0.0
    if y1 < 0 and -y1 < (y1 - y0) * .5:
        y1 = 0.0
    if y1 - y0 < 1e-9:
        y0, y1 = y0 - 1, y1 + 1
    pad = (y1 - y0) * .08
    y0, y1 = y0 - pad, y1 + pad
    k = 2                                          # drawn twice as big, for smooth lines
    W, H, L, R, T, B = 960 * k, 640 * k, 84 * k, 28 * k, (28 + 34 * len(curves)) * k, 52 * k
    im = Image.new("RGB", (W, H), "#0d1420")
    d = ImageDraw.Draw(im)
    small, big = ImageFont.load_default(19 * k), ImageFont.load_default(24 * k)

    def sx(x):
        return L + (x - x0) / (x1 - x0) * (W - L - R)

    def sy(y):
        return H - B - (y - y0) / (y1 - y0) * (H - T - B)
    dx, dy = _nice(x1 - x0), _nice(y1 - y0)
    for i in range(math.ceil(x0 / dx), math.floor(x1 / dx + 1e-9) + 1):
        d.line([sx(i * dx), T, sx(i * dx), H - B], "#1c2838", k)
        d.text((sx(i * dx), H - B + 10 * k), _fmt(i * dx), "#8fa3ba", small, anchor="mt")
    for i in range(math.ceil(y0 / dy), math.floor(y1 / dy + 1e-9) + 1):
        d.line([L, sy(i * dy), W - R, sy(i * dy)], "#1c2838", k)
        d.text((L - 10 * k, sy(i * dy)), _fmt(i * dy), "#8fa3ba", small, anchor="rm")
    ax, ay = sy(min(max(0, y0), y1)), sx(min(max(0, x0), x1))
    d.line([L, ax, W - R, ax], "#5c7088", 2 * k)
    d.line([ay, T, ay, H - B], "#5c7088", 2 * k)
    top = Image.new("RGB", (W, H - T - B))                    # the curves, cut off at the frame
    mask = Image.new("L", top.size)
    td, md, span = ImageDraw.Draw(top), ImageDraw.Draw(mask), y1 - y0
    for n, ps in enumerate(pts):
        run, last = [], None
        for x, y in [*ps, (0, math.nan)]:
            ok = math.isfinite(y) and y0 - span * 3 < y < y1 + span * 3 and not (last is not None and abs(y - last) > span * 1.5)
            if ok:
                run.append((sx(x), sy(y) - T))
            else:
                if len(run) > 1:
                    td.line(run, COLOURS[n], 4 * k, joint="curve")
                    md.line(run, 255, 4 * k, joint="curve")
                run = []
            last = y if math.isfinite(y) else None
        name = "y = " + curves[n][3].replace("*", "\u00b7")
        at = (20 + 34 * n) * k
        d.line([L, at + 14 * k, L + 30 * k, at + 14 * k], COLOURS[n], 4 * k)
        d.text((L + 42 * k, at + 14 * k), name if len(name) < 60 else name[:57] + "...", "#e6eef8", big, anchor="lm")
    im.paste(top, (0, T), mask)
    out = io.BytesIO()
    im.resize((W // k, H // k), Image.LANCZOS).save(out, "PNG", optimize=True)
    return out.getvalue()
