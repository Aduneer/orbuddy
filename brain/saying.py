"""What's written, as it's said out loud: "330 metres (1,083 ft) tall" becomes "three hundred
and thirty metres tall". Caramel gets about one number in ten wrong when it reads the digits
itself, and adds syllables; words it says right. Sentences get their capitals too. English,
like the voices.

words(text) is all there is to it; `python saying.py "some text"` shows it.
"""
import re

ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
        "sixteen seventeen eighteen nineteen").split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
BIG = ((10 ** 12, "trillion"), (10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand"))
NTH = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth", "twelve": "twelfth"}
MONTHS = "January February March April May June July August September October November December".split()
_MONTH = "(?:" + "|".join(m + "|" + m[:3] + r"\.?" for m in MONTHS) + ")"

# After a number: (one, more than one).
UNITS = {"km": ("kilometre", "kilometres"), "m": ("metre", "metres"), "cm": ("centimetre", "centimetres"), "mm": ("millimetre", "millimetres"),
         "ft": ("foot", "feet"), "mi": ("mile", "miles"), "lb": ("pound", "pounds"), "lbs": ("pound", "pounds"), "oz": ("ounce", "ounces"),
         "kg": ("kilogram", "kilograms"), "g": ("gram", "grams"), "mg": ("milligram", "milligrams"), "l": ("litre", "litres"), "ml": ("millilitre", "millilitres"),
         "km/h": ("kilometre an hour", "kilometres an hour"), "kph": ("kilometre an hour", "kilometres an hour"), "mph": ("mile an hour", "miles an hour"),
         "m/s": ("metre a second", "metres a second"), "km²": ("square kilometre", "square kilometres"), "km2": ("square kilometre", "square kilometres"),
         "m²": ("square metre", "square metres"), "m2": ("square metre", "square metres"), "sq mi": ("square mile", "square miles"),
         "kb": ("kilobyte", "kilobytes"), "mb": ("megabyte", "megabytes"), "gb": ("gigabyte", "gigabytes"), "tb": ("terabyte", "terabytes"),
         "hz": ("hertz", "hertz"), "khz": ("kilohertz", "kilohertz"), "mhz": ("megahertz", "megahertz"), "ghz": ("gigahertz", "gigahertz"),
         "w": ("watt", "watts"), "kw": ("kilowatt", "kilowatts"), "kwh": ("kilowatt hour", "kilowatt hours"), "v": ("volt", "volts"),
         "ms": ("millisecond", "milliseconds"), "s": ("second", "seconds"), "min": ("minute", "minutes"), "h": ("hour", "hours"), "hrs": ("hour", "hours"),
         "°c": ("degree", "degrees"), "°f": ("degree Fahrenheit", "degrees Fahrenheit"), "°": ("degree", "degrees"), "%": ("percent", "percent")}
_UNIT = "|".join(sorted(map(re.escape, UNITS), key=len, reverse=True))
_NUM = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
MONEY = {"$": ("dollar", "dollars", "cents"), "€": ("euro", "euros", "cents"), "£": ("pound", "pounds", "pence")}


def whole(n):
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("-" + ONES[n % 10] if n % 10 else "")
    if n < 1000:
        return ONES[n // 100] + " hundred" + (" and " + whole(n % 100) if n % 100 else "")
    for size, name in BIG:
        if n >= size:
            rest = n % size
            return whole(n // size) + " " + name + ((" and " if rest < 100 else ", " if n >= 10 ** 6 else " ") + whole(rest) if rest else "")


def digits(s):
    return " ".join(ONES[int(c)] for c in s)


def number(s):
    """A number as it's written ("1,083", "3.14", "007")."""
    s = s.replace(",", "")
    a, _, b = s.partition(".")
    if len(a) > 1 and a[0] == "0" or len(a) > 15:
        return digits(a) + (" point " + digits(b) if b else "")
    return whole(int(a)) + (" point " + digits(b) if b else "")


def nth(n):
    head, sep, last = re.match(r"(.*?)([ -]?)([a-z]+)$", whole(n)).groups()
    return head + sep + (NTH.get(last) or (last[:-1] + "ieth" if last.endswith("y") else last + "th"))


def year(n):
    if n % 1000 < 10 and n >= 2000 or n % 100 == 0 and n % 1000 == 0:
        return whole(n)
    a, b = divmod(n, 100)
    return whole(a) + (" hundred" if not b else " oh " + ONES[b] if b < 10 else " " + whole(b))


def _unit(m):
    n, u = m.group(1), m.group(2).lower()
    one, more = UNITS[u]
    return number(n) + " " + (one if n == "1" else more)


def _money(m):
    one, more, small = MONEY[m.group(1)]
    n, size = m.group(2).replace(",", ""), m.group(3)
    a, _, b = n.partition(".")
    if size:
        return f"{number(n)} {size} {more}"
    return number(a) + " " + (one if a == "1" else more) + (" " + number(b.ljust(2, "0")[:2].lstrip("0") or "0") if b.strip("0") else "")


def _time(m):
    h, mi, ap = int(m.group(1)), m.group(2), m.group(3)
    if h > 23 or int(mi) > 59:
        return m.group(0)
    ap = " " + " ".join(ap.replace(".", "").replace(" ", "").upper()) if ap else ""
    return whole(h) + ((" o'clock" if not ap else "") if mi == "00" else " oh " + ONES[int(mi)] if mi[0] == "0" else " " + whole(int(mi))) + ap


def words(t):
    t = t.replace("\u202f", " ").replace("\xa0", " ").replace("−", "-")
    # The same length once more in feet, said, is only noise: "330 metres (1,083 ft) tall".
    t = re.sub(rf"(\d[^()]{{0,25}}?)\s*\((?:about |approx\.? |~)?(?:{_NUM})\s?(?:{_UNIT}|feet|miles|metres|meters|kilomet(?:re|er)s|pounds|inches|in)\)", r"\1", t, flags=re.I)
    t = re.sub(r"\s*\[\d+\]", "", t)                                       # footnotes
    t = re.sub(r"https?://(?:www\.)?([\w.-]+)\S*", lambda m: m.group(1).rstrip("."), t)
    t = re.sub(r"\s*\(([^()]{1,120})\)", r", \1,", t)                       # an aside, said as one
    t = re.sub(r"\b([\w-]+)\.(txt|md|csv|json|log|py|html?|css|js|ino|cpp|pdf|docx?|xlsx?|exe|png|jpe?g|com|org|net|io|dev|de)\b(?!\.\w)",
               lambda m: f"{m.group(1).replace('_', ' ')} dot {m.group(2) if m.group(2) in ('com', 'org', 'net', 'dev', 'log') else ' '.join(m.group(2).upper())}", t)
    for a, b in (("e.g.", "for example"), ("i.e.", "that is"), ("etc.", "and so on"), ("approx.", "about"), (" vs. ", " versus "), (" vs ", " versus "), (" & ", " and ")):
        t = t.replace(a, b)
    t = re.sub(r"(?<![\w.])~\s?(?=\d)", "about ", t)
    t = re.sub(rf"\b(\d{{1,2}})(?:st|nd|rd|th)? ({_MONTH})\b(?: (\d{{4}})\b)?",
               lambda m: f"the {nth(int(m.group(1)))} of {_month(m.group(2))}" + (f" {year(int(m.group(3)))}" if m.group(3) else "") if 0 < int(m.group(1)) < 32 else m.group(0), t)
    t = re.sub(rf"\b({_MONTH}) (\d{{1,2}})(?:st|nd|rd|th)?\b(?!:)(?:,? (\d{{4}})\b)?",
               lambda m: f"{_month(m.group(1))} {nth(int(m.group(2)))}" + (f", {year(int(m.group(3)))}" if m.group(3) else "") if 0 < int(m.group(2)) < 32 else m.group(0), t)
    t = re.sub(r"\bthe the\b", "the", t)
    t = re.sub(r"(?<![\w.,])(1[1-9]|20)(\d)0s\b", lambda m: f"{whole(int(m.group(1)))} {'hundreds' if m.group(2) == '0' else _tens(m.group(2))}", t)
    t = re.sub(r"\b((?:19|20)\d\d)-(0[1-9]|1[0-2])-([0-3]\d)\b", lambda m: f"{MONTHS[int(m.group(2)) - 1]} {nth(int(m.group(3)) or 1)}, {year(int(m.group(1)))}", t)
    t = re.sub(r"\b\d+(?:\.\d+){2,}\b", lambda m: " point ".join(number(x) for x in m.group(0).split(".")), t)     # versions, addresses
    t = re.sub(r"\b(RTX|GTX|RX) (\d\d)(\d\d)\b", lambda m: f"{m.group(1)} {whole(int(m.group(2)))} {whole(int(m.group(3)))}", t)
    t = re.sub(r"\b24/7\b", "twenty-four seven", t)
    t = re.sub(rf"([$€£])\s?({_NUM})(?:\s?(thousand|million|billion|trillion)\b)?", _money, t)
    t = re.sub(r"\b(\d{1,2}):(\d\d)(?::\d\d)?(\s?[ap]\.?m\b\.?)?", _time, t, flags=re.I)
    t = re.sub(r"\b(\d+)(?:st|nd|rd|th)\b", lambda m: nth(int(m.group(1))) if len(m.group(1)) < 10 else m.group(0), t)
    t = re.sub(rf"(?<=\d)\s?[-–]\s?(?=\d+(?:\.\d+)?(?:\s?(?:{_UNIT}))?(?![\w-]))(?<!\d-\d-)", " to ", t)
    t = re.sub(r"(?<![\w-])-(?=\d)", "minus ", t)
    t = re.sub(rf"(?<![\w.,])({_NUM})\s?({_UNIT})(?![\w²/])", _unit, t, flags=re.I)
    t = re.sub(r"(?<![\w.,])(1[1-9]\d\d|20\d\d)(?![\w%]|[.,]\d)", lambda m: year(int(m.group(1))), t)
    t = re.sub(r"(?<=[A-Za-z])(?=\d)|(?<=\d)(?=[A-Za-z])", " ", t)          # "RTX3060", "4K"
    t = re.sub(rf"(?<![\w.])(?:{_NUM})(?!\w)", lambda m: number(m.group(0)), t)
    t = re.sub(r"\d+", lambda m: number(m.group(0)), t)
    t = t.replace("%", " percent").replace("°", " degrees").replace("²", " squared").replace("³", " cubed")
    t = re.sub(r"\s+=\s+", " equals ", t)
    t = re.sub(r"\s+\+\s+", " plus ", t)
    t = re.sub(r"\s+×\s+", " times ", t)
    t = re.sub(r"\s+([,.!?;:])", r"\1", t)
    t = re.sub(r",(?=[,.!?;:])", "", t)
    t = re.sub(r"\s+", " ", t).strip(" ,")
    # Buddy writes in lowercase, and Caramel garbled twice as much of that: "nope" came out as "eiffel".
    t = re.sub(r"\bi\b(?=['’ ]|$)", "I", t)
    return re.sub(r"(^|[.!?…]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), t)


def _tens(d):
    w = TENS[int(d)] if d != "1" else "ten"
    return w[:-1] + "ies" if w.endswith("y") else w + "s"


def _month(s):
    return next(m for m in MONTHS if m[:3].lower() == s[:3].lower())


if __name__ == "__main__":
    import sys
    for line in sys.argv[1:]:
        print(words(line))
