"""Math written in LaTeX, as it's said out loud: "$\\frac{dy}{dx} + 2xy = x^3$" becomes
"d y by d x plus 2 x y equals x cubed". Gemma writes its math in LaTeX between $ signs;
the live page renders it with KaTeX and the voice gets these words instead (Kokoro read
the dollar signs and backslashes out, "dollar frac d y d x").

speakable(text) swaps each math span for words; MATH finds the spans, inside(text) says
whether text ends inside one (so a sentence isn't cut at a "." in the middle of math).
"""
import re

MATH = re.compile(r"\$\$(.+?)\$\$|\$([^$\n]+?)\$|\\\((.+?)\\\)|\\\[(.+?)\\\]", re.S)

GREEK = {g: g for g in ("alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi "
                         "omicron pi rho sigma tau upsilon phi chi psi omega").split()}
GREEK.update({g.capitalize(): "capital " + g for g in "gamma delta theta lambda xi pi sigma upsilon phi psi omega".split()})
GREEK.update(varepsilon="epsilon", vartheta="theta", varphi="phi", varrho="rho", varsigma="sigma", varpi="pi", ell="l")

SYMBOLS = {
    "cdot": "times", "times": "times", "ast": "times", "div": "divided by", "pm": "plus or minus",
    "mp": "minus or plus", "le": "is at most", "leq": "is at most", "leqslant": "is at most",
    "ge": "is at least", "geq": "is at least", "geqslant": "is at least", "neq": "is not equal to",
    "ne": "is not equal to", "approx": "is about", "sim": "is about", "simeq": "is about",
    "equiv": "is equivalent to", "cong": "is congruent to", "propto": "is proportional to",
    "ll": "is much less than", "gg": "is much greater than",
    "to": "to", "rightarrow": "to", "longrightarrow": "to", "leftarrow": "from",
    "Rightarrow": ", which means", "implies": ", which means", "Longrightarrow": ", which means",
    "iff": "if and only if", "Leftrightarrow": "if and only if", "mapsto": "maps to",
    "infty": "infinity", "partial": "partial", "nabla": "del", "in": "in", "notin": "not in",
    "subset": "is a subset of", "subseteq": "is a subset of", "cup": "union", "cap": "intersect",
    "emptyset": "the empty set", "varnothing": "the empty set", "forall": "for all", "exists": "there is",
    "neg": "not", "land": "and", "lor": "or", "wedge": "and", "vee": "or",
    "ldots": "and so on", "cdots": "and so on", "dots": "and so on", "vdots": "", "ddots": "",
    "angle": "angle", "triangle": "triangle", "perp": "is perpendicular to", "parallel": "is parallel to",
    "circ": "degrees", "degree": "degrees", "prime": "prime", "hbar": "h bar", "%": "percent",
    "$": "dollars", "mid": "given", "colon": ":", "therefore": ", so", "because": "because",
}
FUNCS = {"sin": "sine", "cos": "cosine", "tan": "tangent", "sec": "secant", "csc": "cosecant",
         "cot": "cotangent", "arcsin": "arc sine", "arccos": "arc cosine", "arctan": "arc tangent",
         "sinh": "hyperbolic sine", "cosh": "hyperbolic cosine", "tanh": "hyperbolic tangent",
         "ln": "the natural log of", "log": "log", "exp": "the exponential of", "det": "the determinant of",
         "max": "the max of", "min": "the min of", "gcd": "the gcd of", "deg": "the degree of",
         "arg": "the argument of", "dim": "the dimension of", "Pr": "the probability of"}
BIG = {"int": "the integral", "iint": "the double integral", "iiint": "the triple integral",
       "oint": "the contour integral", "sum": "the sum", "prod": "the product",
       "bigcup": "the union", "bigcap": "the intersection"}
IGNORE = {"left", "right", "big", "Big", "bigg", "Bigg", "bigl", "bigr", "Bigl", "Bigr", "displaystyle",
          "textstyle", "scriptstyle", "limits", "nolimits", "quad", "qquad", ",", ";", ":", "!", " ", ">",
          "{", "}", "lbrace", "rbrace", "langle", "rangle", "lvert", "rvert", "vert", "|", "lfloor", "rfloor",
          "lceil", "rceil", "label", "nonumber", "notag", "tag", "displaylimits", "mathstrut", "strut"}
TEXTLIKE = {"text", "textrm", "textbf", "textit", "mathrm", "mathbf", "mathit", "mathsf", "mathtt",
            "operatorname", "boldsymbol", "mathbb", "mathcal", "mathfrak", "bm", "emph", "mbox", "textnormal"}
ACCENT = {"vec": ("vector", ""), "overrightarrow": ("vector", ""), "hat": ("", "hat"), "widehat": ("", "hat"),
          "bar": ("", "bar"), "overline": ("", "bar"), "tilde": ("", "tilde"), "widetilde": ("", "tilde"),
          "dot": ("", "dot"), "ddot": ("", "double dot"), "underline": ("", "")}
OPS = {"+": "plus", "-": "minus", "=": "equals", "<": "is less than", ">": "is greater than",
       "/": "over", "*": "times", "!": "factorial", ",": ",", ";": ",", ":": ":", "\u2212": "minus",
       "\u00d7": "times", "\u00b7": "times", "\u2264": "is at most", "\u2265": "is at least",
       "\u2260": "is not equal to", "\u2248": "is about", "\u221e": "infinity", "\u00b1": "plus or minus"}
ORDINAL = {4: "fourth", 5: "fifth", 6: "sixth", 7: "seventh", 8: "eighth", 9: "ninth", 10: "tenth"}
PARTS = {2: "half", 3: "third", 4: "quarter", 5: "fifth", 6: "sixth", 8: "eighth", 10: "tenth"}


def tokens(s):
    """LaTeX math as (kind, value): cmd, text (a \\text{...} argument kept whole), num,
    var, op, and the brackets { } ^ _ ' & as themselves."""
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\":
            m = re.match(r"\\([A-Za-z]+|.?)", s[i:])
            name, i = m.group(1), i + m.end()
            if name in TEXTLIKE:
                j = i
                while j < len(s) and s[j].isspace():
                    j += 1
                if j < len(s) and s[j] == "{":           # its argument, braces and all, kept as written
                    depth, k = 0, j
                    while k < len(s):
                        depth += {"{": 1, "}": -1}.get(s[k], 0)
                        if depth == 0:
                            break
                        k += 1
                    out.append(("text" if name.startswith(("text", "mbox", "operator", "emph")) else "group",
                                s[j + 1:k]))
                    i = k + 1
                    continue
            out.append(("cmd", name))
        elif c.isspace() or c == "~":
            i += 1
        elif c.isdigit() or (c == "." and s[i + 1:i + 2].isdigit()):
            m = re.match(r"\d*\.?\d+(?:,\d{3})*", s[i:])
            out.append(("num", m.group().replace(",", "")))
            i += m.end()
        elif c.isalpha():
            out.append(("var", c))
            i += 1
        else:
            out.append(("op" if c not in "{}^_'&()[]|" else c, c))
            i += 1
    return out


class Reader:
    def __init__(self, s):
        self.t, self.i, self.bars, self.paren = tokens(s), 0, 0, False

    def peek(self, k=0):
        return self.t[self.i + k] if self.i + k < len(self.t) else (None, None)

    def take(self):
        tok = self.peek()
        self.i += 1
        return tok

    def seq(self, stop=()):
        """Words until a closing token in stop (taken) or the end."""
        out = []
        while self.i < len(self.t):
            kind, v = self.peek()
            if kind in stop or (kind == "cmd" and v in stop):
                self.i += 1
                break
            self.paren = False
            words = self.item()
            if self.paren and words and out:
                if re.fullmatch(r"[fghFGHyPQuv]|prime|double prime", out[-1]):
                    words = ["of"] + words                        # f(x): "f of x"
                elif re.fullmatch(r"[\w.]+", out[-1]) and out[-1] not in OPS.values():
                    words = ["times"] + words                     # n(n+1): "n times n plus 1,"
            out += words
        return out

    def arg(self):
        """One argument: a {group}, or a single token."""
        kind, v = self.peek()
        if kind == "{":
            self.i += 1
            return self.seq(("}",))
        if kind == "group":
            self.i += 1
            return Reader(v).seq()
        if kind is None:
            return []
        return self.atom()

    def item(self):
        words = self.atom()
        while True:                                   # what follows an atom: powers, indices, primes
            kind, v = self.peek()
            if kind == "^":
                self.i += 1
                words = self.power(words, self.arg())
            elif kind == "_":
                self.i += 1
                sub = self.arg()
                if words == ["log"]:
                    words = ["log base"] + sub + ["of"]
                elif len(sub) == 1 and sub[0].isdigit():
                    words = words + sub                          # x_1: "x 1"
                else:
                    words = words + ["sub"] + sub + ([","] if len(sub) > 1 else [])
            elif kind == "'":
                n = 0
                while self.peek()[0] == "'":
                    self.i += 1
                    n += 1
                words = words + [{1: "prime", 2: "double prime", 3: "triple prime"}.get(n, "prime")]
            else:
                return words

    def power(self, base, exp):
        e = " ".join(exp)
        if not base:
            return exp
        many = len(base) > 1 and base[0] not in FUNCS.values()
        lead = base + ([","] if many else [])
        if e in ("degrees", "prime"):
            return base + [e]
        if e == "2":
            return lead + (["all squared"] if many else ["squared"])
        if e == "3":
            return lead + (["all cubed"] if many else ["cubed"])
        if base == ["e"]:
            if exp and exp[0].startswith("the "):
                exp = [exp[0][4:]] + exp[1:]                     # "e to the integral of", not "the the"
            return ["e to the"] + exp + ([","] if len(exp) > 1 else [])
        if e == "-1" and base[-1] in FUNCS.values():
            return base + ["inverse"]
        if re.fullmatch(r"\d+", e) and int(e) in ORDINAL:
            return lead + ["to the", ORDINAL[int(e)]]
        if len(exp) == 1:
            return lead + ["to the", e]
        return lead + ["to the power of"] + exp + [","]

    def big(self, name):
        """An integral, sum or product, with its limits in either order."""
        lo = hi = None
        for _ in range(2):
            kind, _v = self.peek()
            if kind == "_":
                self.i += 1
                lo = self.arg()
            elif kind == "^":
                self.i += 1
                hi = self.arg()
        words = [BIG[name]]
        if lo and hi:
            words += ["from"] + lo + ["to"] + hi
        elif lo:
            words += ["over"] + lo
        return words + ["of"]

    def atom(self):
        kind, v = self.take()
        if kind == "num":
            return [v]
        if kind == "var":
            return [v]
        if kind == "text":
            return [v.strip()] if v.strip() else []
        if kind == "group":
            return Reader(v).seq()
        if kind == "{":
            return self.seq(("}",))
        if kind in ("(", "["):
            inner = Reader.__new__(Reader)
            inner.t, inner.i, inner.bars, inner.paren = self.t, self.i, 0, False
            words = inner.seq((")" if kind == "(" else "]",))
            self.i = inner.i
            self.paren = True
            if len(words) > 1 and self.peek()[0] != "^":
                words = words + [","]          # the comma is the bracket: "x squared minus 1, plus C"
            return words
        if kind in (")", "]", "}", "&"):
            return []
        if kind == "|":
            self.bars += 1
            return ["the absolute value of"] if self.bars % 2 else [","]
        if kind == "op":
            if v == "." or v == "\\":
                return []
            return [OPS.get(v, "")] if OPS.get(v, "") else []
        if kind == "cmd":
            return self.command(v)
        return []

    def command(self, name):
        if name in ("frac", "dfrac", "tfrac", "cfrac"):
            num, den = self.arg(), self.arg()
            if num[:1] in (["d"], ["partial"]) and den[:1] == num[:1]:
                return num + ["by"] + den                    # d y by d x
            if (len(num) == 1 and len(den) == 1 and num[0].isdigit() and den[0].isdigit()
                    and int(den[0]) in PARTS and int(num[0]) < int(den[0])):
                n = int(num[0])
                return ["a" if n == 1 else num[0], PARTS[int(den[0])] + ("" if n == 1 else "s")]
            if len(num) == 1 and len(den) == 1:
                return num + ["over"] + den
            return num + ["all over"] + den + [","]
        if name == "sqrt":
            root = None
            if self.peek()[0] == "[":
                self.i += 1
                root = self.seq(("]",))
            inside = self.arg()
            r = " ".join(root or [])
            head = {"": "the square root of", "2": "the square root of", "3": "the cube root of"}.get(
                r, f"the {ORDINAL.get(int(r), r + 'th') if r.isdigit() else r + '-th'} root of")
            return [head] + inside + ([","] if len(inside) > 1 else [])
        if name == "binom":
            n, k = self.arg(), self.arg()
            return n + ["choose"] + k
        if name in ACCENT:
            before, after = ACCENT[name]
            return ([before] if before else []) + self.arg() + ([after] if after else [])
        if name == "lim":
            words = ["the limit"]
            if self.peek()[0] == "_":
                self.i += 1
                words += ["as"] + [w if w != "to" else "goes to" for w in self.arg()]
            return words + ["of"]
        if name in BIG:
            return self.big(name)
        if name in FUNCS:
            return [FUNCS[name]]
        if name in GREEK:
            return [GREEK[name]]
        if name in SYMBOLS:
            return [SYMBOLS[name]] if SYMBOLS[name] else []
        if name == "\\":                       # a line break in an aligned block
            return [","]
        if name in IGNORE or not name.isalpha():
            return []
        return [name]                          # unknown: its name is the best guess (\cos-like)


def say_math(tex):
    words = [w for w in Reader(tex).seq() if w]
    out = ""
    for w in words:
        if w in (",", ":"):
            out = out.rstrip(" ,") + w + " "
        else:
            out += w + " "
    out = re.sub(r"(,\s*)+", ", ", out)
    # a lone "a" is read "uh" by Kokoro; the letter is wanted
    out = re.sub(r"(?<![\w'])a(?![\w'])", "A", out) if not re.search(r"\ba (half|third|quarter|fifth|sixth|eighth|tenth)\b", out) else out
    return out.strip(" ,")


LOOSE = re.compile(r"(?<![\w$\\])([A-Za-z0-9)]+)\^(\{[^}]*\}|-?\w+)")


def speakable(text):
    """text with each math span said in words; loose bits ("x^2" outside $...$) too,
    and stray $ and \\ dropped."""
    def one(m):
        tex = next(g for g in m.groups() if g is not None)
        return " " + say_math(tex) + " "
    t = MATH.sub(one, text)
    t = LOOSE.sub(lambda m: " " + say_math(m.group(0)) + " ", t)
    t = re.sub(r"\\[A-Za-z]+", lambda m: " " + say_math(m.group(0)) + " ", t)
    t = t.replace("$", " ").replace("\\", " ")
    t = re.sub(r"\s+([,.;:!?])", r"\1", t)
    return re.sub(r"\s+", " ", t).strip()


def inside(text):
    """Does text end inside a math span (an odd $, or an open \\( or \\[)?"""
    t = re.sub(r"\\\$", "", text)
    t = re.sub(r"\$\$(.+?)\$\$", "", t, flags=re.S)
    return t.count("$") % 2 == 1 or t.count("\\(") > t.count("\\)") or t.count("\\[") > t.count("\\]")


def held(text):
    """text with its math spans swapped for markers, and a function putting them back:
    for cleanups that would strip a formula's brackets and stars."""
    keep = []

    def hold(m):
        keep.append(m.group(0))
        return f"\u2060{len(keep) - 1}\u2060"
    return MATH.sub(hold, text), lambda t: re.sub("\u2060(\\d+)\u2060", lambda m: keep[int(m.group(1))], t)


if __name__ == "__main__":
    for s in [r"Consider $\frac{dy}{dx} + 2xy = x^3$.",
              r"The integrating factor is $\mu = e^{\int 2x\,dx} = e^{x^2}$.",
              r"So $y = \frac{1}{2}(x^2 - 1) + C e^{-x^2}$, sir.",
              r"$\int_0^1 x^2 \, dx = \frac{1}{3}$", r"$\sum_{i=1}^{n} i = \frac{n(n+1)}{2}$",
              r"$\lim_{x \to 0} \frac{\sin x}{x} = 1$", r"$\sqrt{a^2 + b^2}$ and $\sqrt[3]{8} = 2$",
              r"$x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}$", r"$f'(x) = 3x^2$ and $y'' + y = 0$",
              r"$E = mc^2$", r"$\alpha + \beta \geq 90^\circ$", r"$|x - 3| < 2$", r"$\sin^2\theta + \cos^2\theta = 1$",
              r"$(x+1)^2$", r"$\frac{d^2y}{dx^2}$", r"Water boils at 100 degrees, and x^2 is loose here.",
              r"\(a_n = a_{n-1} + 2\)", r"$\vec{F} = m\vec{a}$", r"$\log_2 8 = 3$", r"$\text{area} = \pi r^2$"]:
        print(f"{s}\n   -> {speakable(s)}")
