# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Letters to sounds for English, by hand-written rules, plus the sound table.

The rules are small on purpose. They cover ordinary words, a short list of
exceptions, and numbers up to 999,999. Unknown or odd words come out in a
plausible robot way, not a perfect one.
"""
import re

# ---- the sound table -------------------------------------------------------
# vowels: name -> list of (F1, F2, F3) targets in Hz; two targets make a glide
VOWELS = {
    "IY": [(270, 2290, 3010)], "IH": [(390, 1990, 2550)], "EH": [(530, 1840, 2480)],
    "AE": [(660, 1720, 2410)], "AA": [(730, 1090, 2440)], "AO": [(570, 840, 2410)],
    "UH": [(440, 1020, 2240)], "UW": [(300, 870, 2240)], "AH": [(640, 1190, 2390)],
    "ER": [(490, 1350, 1690)],
    "AY": [(730, 1090, 2440), (390, 1990, 2550)], "EY": [(530, 1840, 2480), (390, 2100, 2650)],
    "OW": [(570, 840, 2410), (350, 800, 2300)], "AW": [(730, 1090, 2440), (350, 900, 2250)],
    "OY": [(570, 840, 2410), (390, 1990, 2550)],
}
# sonorants: voiced, formant targets, relative loudness
SONORANTS = {
    "L": ((360, 1300, 2900), 0.8), "R": ((310, 1060, 1380), 0.8), "W": ((290, 610, 2150), 0.8),
    "Y": ((260, 2070, 3020), 0.8), "M": ((250, 1100, 2200), 0.55), "N": ((250, 1500, 2500), 0.55),
    "NG": ((250, 2000, 2500), 0.55),
}
# fricatives: (voiced?, noise centre Hz, noise bandwidth Hz, noise level)
FRICATIVES = {
    "S": (False, 5500, 2200, 0.55), "Z": (True, 5500, 2200, 0.35), "SH": (False, 2800, 1600, 0.6),
    "ZH": (True, 2800, 1600, 0.35), "F": (False, 4200, 4200, 0.22), "V": (True, 4200, 4200, 0.15),
    "TH": (False, 4500, 4500, 0.16), "DH": (True, 4500, 4500, 0.10), "HH": (False, 0, 0, 0.0),
}
# stops: (voiced?, burst centre Hz, locus F2 Hz)
STOPS = {
    "P": (False, 900, 900), "B": (True, 900, 900), "T": (False, 4200, 1700), "D": (True, 4200, 1700),
    "K": (False, 2100, 1800), "G": (True, 2100, 1800),
}
AFFRICATES = {"CH": ("T", "SH"), "JH": ("D", "ZH")}

# ---- exceptions ------------------------------------------------------------
EXC = {
    "a": ["AH"], "the": ["DH", "AH"], "of": ["AH", "V"], "to": ["T", "UW"], "is": ["IH", "Z"], "are": ["AA", "R"],
    "you": ["Y", "UW"], "your": ["Y", "AO", "R"], "i": ["AY"], "one": ["W", "AH", "N"], "two": ["T", "UW"],
    "was": ["W", "AH", "Z"], "were": ["W", "ER"], "what": ["W", "AH", "T"], "who": ["HH", "UW"], "do": ["D", "UW"],
    "does": ["D", "AH", "Z"], "done": ["D", "AH", "N"], "have": ["HH", "AE", "V"], "give": ["G", "IH", "V"],
    "live": ["L", "IH", "V"], "said": ["S", "EH", "D"], "says": ["S", "EH", "Z"], "there": ["DH", "EH", "R"],
    "where": ["W", "EH", "R"], "here": ["HH", "IH", "R"], "their": ["DH", "EH", "R"], "they": ["DH", "EY"],
    "them": ["DH", "EH", "M"], "then": ["DH", "EH", "N"], "this": ["DH", "IH", "S"], "that": ["DH", "AE", "T"],
    "these": ["DH", "IY", "Z"], "those": ["DH", "OW", "Z"], "with": ["W", "IH", "TH"], "from": ["F", "R", "AH", "M"],
    "some": ["S", "AH", "M"], "come": ["K", "AH", "M"], "love": ["L", "AH", "V"], "move": ["M", "UW", "V"],
    "of.": ["AH", "V"], "claude": ["K", "L", "AO", "D"], "robot": ["R", "OW", "B", "AA", "T"],
    "could": ["K", "UH", "D"], "would": ["W", "UH", "D"], "should": ["SH", "UH", "D"], "people": ["P", "IY", "P", "AH", "L"],
    "eye": ["AY"], "eyes": ["AY", "Z"], "he": ["HH", "IY"], "she": ["SH", "IY"], "we": ["W", "IY"], "me": ["M", "IY"],
    "be": ["B", "IY"], "my": ["M", "AY"], "by": ["B", "AY"], "no": ["N", "OW"], "go": ["G", "OW"], "so": ["S", "OW"],
    "hello": ["HH", "AH", "L", "OW"], "world": ["W", "ER", "L", "D"], "water": ["W", "AO", "T", "ER"],
    "key": ["K", "IY"], "clock": ["K", "L", "AA", "K"], "tea": ["T", "IY"], "ocean": ["OW", "SH", "AH", "N"],
    "open": ["OW", "P", "AH", "N"], "over": ["OW", "V", "ER"], "after": ["AE", "F", "T", "ER"], "paper": ["P", "EY", "P", "ER"], "city": ["S", "IH", "T", "IY"], "tower": ["T", "AW", "ER"], "garden": ["G", "AA", "R", "D", "AH", "N"], "market": ["M", "AA", "R", "K", "AH", "T"], "library": ["L", "AY", "B", "R", "EH", "R", "IY"], "any": ["EH", "N", "IY"], "many": ["M", "EH", "N", "IY"], "only": ["OW", "N", "L", "IY"],
    "also": ["AO", "L", "S", "OW"], "again": ["AH", "G", "EH", "N"], "very": ["V", "EH", "R", "IY"],
    "every": ["EH", "V", "R", "IY"], "mill": ["M", "IH", "L"], "square": ["S", "K", "W", "EH", "R"],
}
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
EXC.update({"zero": ["Z", "IY", "R", "OW"], "three": ["TH", "R", "IY"], "four": ["F", "AO", "R"], "five": ["F", "AY", "V"],
            "six": ["S", "IH", "K", "S"], "seven": ["S", "EH", "V", "AH", "N"], "eight": ["EY", "T"], "nine": ["N", "AY", "N"],
            "ten": ["T", "EH", "N"], "eleven": ["IH", "L", "EH", "V", "AH", "N"], "twelve": ["T", "W", "EH", "L", "V"],
            "twenty": ["T", "W", "EH", "N", "T", "IY"], "thirty": ["TH", "ER", "T", "IY"], "forty": ["F", "AO", "R", "T", "IY"],
            "fifty": ["F", "IH", "F", "T", "IY"], "hundred": ["HH", "AH", "N", "D", "R", "AH", "D"],
            "thousand": ["TH", "AW", "Z", "AH", "N", "D"]})


def number_words(n):
    if n < 20: return [ONES[n]]
    if n < 100: return [TENS[n // 10]] + ([ONES[n % 10]] if n % 10 else [])
    if n < 1000: return [ONES[n // 100], "hundred"] + (number_words(n % 100) if n % 100 else [])
    return number_words(n // 1000) + ["thousand"] + (number_words(n % 1000) if n % 1000 else [])


VOW = set("aeiouy")
V_DIGRAPH = {"ai": "EY", "ay": "EY", "ee": "IY", "ea": "IY", "oo": "UW", "ou": "AW", "oa": "OW", "oi": "OY", "oy": "OY",
             "au": "AO", "aw": "AO", "ie": "IY", "ei": "EY", "ue": "UW", "ew": "UW", "ow": "OW"}
SHORT = {"a": "AE", "e": "EH", "i": "IH", "o": "AA", "u": "AH", "y": "IH"}
LONG = {"a": ["EY"], "e": ["IY"], "i": ["AY"], "o": ["OW"], "u": ["Y", "UW"], "y": ["AY"]}


def word_to_phonemes(w):
    w = w.lower()
    if w in EXC: return list(EXC[w])
    if w.isdigit():
        out = []
        for part in number_words(int(w)): out += pronounce(part) + ["|"]
        return out[:-1]
    n = len(w); i = 0; out = []
    def vowel_at(k): return 0 <= k < n and w[k] in VOW
    while i < n:
        c = w[i]; two = w[i:i + 2]; three = w[i:i + 3]
        nxt = w[i + 1] if i + 1 < n else ""
        if three == "tch": out.append("CH"); i += 3; continue
        if three == "dge": out += ["JH"]; i += 3; continue
        if two == "sh": out.append("SH"); i += 2; continue
        if two == "ch": out.append("CH"); i += 2; continue
        if two == "th": out.append("TH"); i += 2; continue
        if two == "ph": out.append("F"); i += 2; continue
        if two == "wh": out.append("W"); i += 2; continue
        if two == "ck": out.append("K"); i += 2; continue
        if two == "ng": out.append("NG"); i += 2; continue
        if two == "qu": out += ["K", "W"]; i += 2; continue
        if two == "kn" and i == 0: out.append("N"); i += 2; continue
        if two == "wr" and i == 0: out.append("R"); i += 2; continue
        if two == "mb" and i + 2 == n: out.append("M"); i += 2; continue
        if two == "gh": i += 2; continue
        if two in ("ll", "ss", "tt", "ff", "dd", "pp", "bb", "gg", "nn", "mm", "rr", "zz") : i += 1; continue
        if c in VOW:
            if c == "y" and i == 0: out.append("Y"); i += 1; continue
            if c == "e" and i == n - 1 and n > 2 and not vowel_at(i - 1): i += 1; continue          # silent final e
            if two == "es" and i + 2 == n and n > 3 and not vowel_at(i - 1): out.append("Z" if out and out[-1] in ("B","D","G","V","Z","M","N","L","R") else "IH"); out.append("Z"); i += 2; continue
            if two == "ed" and i + 2 == n and n > 3 and not vowel_at(i - 1):
                out += (["IH", "D"] if out and out[-1] in ("T", "D") else (["T"] if out and out[-1] in ("P", "K", "F", "S", "SH", "CH", "TH") else ["D"])); i += 2; continue
            if two in V_DIGRAPH and not (two == "ow" and i + 2 < n and w[i + 2] not in "sn "): out.append(V_DIGRAPH[two]); i += 2; continue
            if two == "ow": out.append("OW"); i += 2; continue
            if nxt == "r" and c in "aeiou":
                out += {"a": ["AA", "R"], "o": ["AO", "R"]}.get(c, ["ER"]); i += 2; continue
            if w[i:] in ("le",) : out += ["AH", "L"]; i += 2; continue
            magic = (i + 2 < n and w[i + 1] not in VOW and w[i + 2] == "e" and (i + 3 == n or w[i + 3] in "sd"))
            if c == "y" and i == n - 1: out.append("IY" if n > 3 else "AY"); i += 1; continue
            if magic: out += LONG[c]
            elif i == n - 1 and c in "o": out.append("OW")
            else: out.append(SHORT[c])
            i += 1; continue
        if c == "c": out.append("S" if nxt in ("e", "i", "y") else "K")
        elif c == "g": out.append("JH" if nxt in ("e", "i", "y") and w not in ("get", "girl") else "G")
        elif c == "s": out.append("Z" if (vowel_at(i - 1) and vowel_at(i + 1)) or (i == n - 1 and i > 0 and w[i - 1] in "bdgvlmnr") else "S")
        elif c == "x": out += ["K", "S"]
        elif c == "q": out.append("K")
        elif c == "j": out.append("JH")
        elif c == "h": out.append("HH")
        elif c in "bdfklmnprtvwz": out.append(c.upper())
        i += 1
    return out or ["AH"]


_DICT = None
_KNOWN = set(VOWELS) | set(SONORANTS) | set(FRICATIVES) | set(STOPS) | set(AFFRICATES)
VOICELESS = {"P", "T", "K", "F", "TH", "S", "SH", "CH", "HH"}
SIBILANT = {"S", "Z", "SH", "ZH", "CH", "JH"}


def _dictionary():
    """The pronunciation list, read once. Empty if the data file is missing (the letter rules then do everything)."""
    global _DICT
    if _DICT is None:
        _DICT = {}
        try:
            import gzip
            from pathlib import Path
            with gzip.open(Path(__file__).with_name("data") / "pronunciations.txt.gz", "rt", encoding="ascii") as f:
                for line in f:
                    w, _, rest = line.rstrip("\n").partition(" ")
                    _DICT[w] = rest.split()
        except OSError:
            pass
    return _DICT


def _clean(ph):
    return [p for p in ph if p in _KNOWN]


def _suffix(base, ending):
    last = base[-1]
    if ending == "s":
        return base + (["IH", "Z"] if last in SIBILANT else ["S"] if last in VOICELESS else ["Z"])
    if ending == "ed":
        return base + (["IH", "D"] if last in ("T", "D") else ["T"] if last in VOICELESS else ["D"])
    return base + ["IH", "NG"]


def lookup(word):
    """Pronunciation from the list, with simple endings (s, ed, ing, 's) added to a known base. None if unknown."""
    d = _dictionary()
    w = word.lower()
    if w in d:
        return _clean(d[w])
    for ending, spell in (("s", "s"), ("ed", "ed"), ("ing", "ing")):
        if w.endswith(spell) and len(w) > len(spell) + 2:
            stem = w[: -len(spell)]
            for cand in (stem, stem + "e", stem[:-1] if len(stem) > 2 and stem[-1] == stem[-2] else None):
                if cand and cand in d:
                    return _suffix(_clean(d[cand]), ending)
    return None


def pronounce(word):
    w = word.lower()
    return EXC.get(w) or lookup(w) or word_to_phonemes(w)


TOKEN = re.compile(r"[A-Za-z']+|\d+|[,.;:!?]")


def text_to_phonemes(text):
    """Return a list of tokens: phoneme names, '|' for a word break, and ',' '.' '?' '!' for pauses."""
    out = []
    for t in TOKEN.findall(text.replace("\u2019", "'")):
        if t in ",.;:!?":
            out.append(t if t in "?!" else ("," if t in ",;:" else "."))
        else:
            if out and out[-1] not in ",.?!|": out.append("|")
            out += pronounce(t.strip("'"))
    return out
