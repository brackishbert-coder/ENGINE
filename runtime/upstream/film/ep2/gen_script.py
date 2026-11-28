# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Episode DBT: script generator. The seed is the sha256 of the twenty pictures, in the order they were sent. The word bank and
the sentence frames are the cards' own text (see cards.txt). Operators drawn from the cards: negate ("Not valid on ..."),
swap (1 = HELLO, 0 = I am), vet (a line already said gets "Null check. Here ya go."), sew (two lines joined), and
push / pop (lines pushed on a stack of T's, then popped back in reverse order). Nothing here is written by hand except the bank.
Output: script.json (timed lines with speakers and acts), voice.wav (the spoken track), script.txt (readable)."""
import sys, json, hashlib, random, re
sys.path[:0] = [str(__import__("pathlib").Path(__file__).resolve().parent.parent)]
import numpy as np, soundfile as sf
import tts

import os
UP = os.path.join(sys.argv[1] if len(sys.argv) > 1 else os.getcwd(), "")  # folder holding the pictures; pass it as the first argument
PICS = ["83426b2a-image.jpg", "e04a15b6-image.jpg", "2479e0ef-image.jpg", "7736d645-image.jpg", "b64df970-image.jpg",
        "7e47ffaa-image.jpg", "7ef7b326-image.jpg", "53a52f48-image.jpg", "906b8c5b-image.jpg", "56c544cb-image.png",
        "7a990080-image.png", "151236a6-image.png", "3445aa29-image.jpg", "28da1569-image.jpg", "22a897ae-image.png",
        "851e8dc0-image.jpg", "f06fa063-image.png", "0ac59e54-image.jpg", "c150d739-image.jpg", "61508d67-image.jpg"]
h = hashlib.sha256()
for p in PICS:
    try: h.update(open(UP + p, "rb").read())
    except FileNotFoundError: h.update(p.encode())
SEED = int(h.hexdigest()[:16], 16)
R = random.Random(SEED)

# ---- the cast: five creatures from the cards. Their tags are the login names on the card. They do not know who they are,
# so the tags, not the names, are what the screen shows.
CAST = [  # tag, kind, espeak variant, speed, pitch
    ("#io+", "cloud", b"en-us+f3", 150, 72),
    ("#io-", "nullcheck", b"en-us+m3", 168, 52),
    ("#ONE", "marble", b"en-us+f5", 196, 90),
    ("#ZRO", "square", b"en-us+m7", 128, 38),
    ("#TRASH", "trash", b"en-us+croak", 112, 14),
]
SPOKEN = {"#io+": "hash i o plus", "#io-": "hash i o minus", "#ONE": "hash one", "#ZRO": "hash zero", "#TRASH": "hash trash",
          "#HATT": "hash hat", "#H@T": "hash hat", "#push": "hash push", "#PUSH": "hash push", "#ASL": "hash a s l", "e==E": "e equals E",
          "Meme-ius": "meme ee us", "T1": "T one"}

def spoken(s):
    for k, v in SPOKEN.items(): s = s.replace(k, v)
    s = re.sub(r"\bT (\d+)", lambda m: "tee " + m.group(1), s)
    return s.replace("#", "hash ").replace("->", " becomes ").replace("(", "").replace(")", "")

NOUNS = ["the cloud", "the marble", "the trash monster", "the square", "the dog", "the Greeks", "the portal", "the function", "the game",
         "the cloud seed", "the null check", "the recursive search", "the end point", "space babies", "the pump", "the spout",
         "the roller skates", "the pants", "the car", "the data"]
CLOUDWORDS = ["accumulate", "release", "filter", "flow", "rhythm"]
QUALITIES = ["growth", "movement", "physics", "flow", "rhythm"]
OFS = ["clouds", "cloud space", "the marble", "the trash monster", "the dog", "the portal"]
UPGR = ["car", "pants", "roller skates", "pump", "spoup becomes spout", "incognito mode"]
FILTERS = ["removes", "negation", "set", "vet", "sew"]
RELEASERS = ["TEV", "TES", "TAG"]
LOGINS = ["#io+", "#io-", "#ONE", "#ZRO"]
NOTVALID_ON = ["read", "#push", "#push pop", "#PUSH", "#HATT", "#H@T", "any reference to rickrolling", "Electric 6", "{...}", "(...)"]
RIDDLE_END = ["Meme-ius", "Richard Nixon", "get you"]
GREEK = ["Hang out with the Greeks for a week.", "Hash A S L.", "A O L. L O L."]

# fixed card sentences (verbatim from the cards)
FIXED = {
    "cloud": ["Clouds accumulate.", "Clouds release.", "Clouds filter.", "Clouds are solar driven.", "Clouds have flow.", "Clouds have rhythm.",
              "Clouds have space babies.", "Describe the growth of clouds.", "Describe the movement of clouds.", "Describe the physics of cloud space.",
              "Accumulate data until a recursive search reaches its end point.", "Feed a hungry cloud."],
    "code": ["if return 1", "if return 0", "1 = HELLO", "0 = I am", "Null check. Here ya go.", "Just figure it out.", "Not valid.", "Log in."],
    "world": ["World.", "Physics.", "e==E", "e approaches E."],
}

def frame_line():
    """one line from the sentence frames on the cards"""
    k = R.choice(range(12))
    n1, n2 = R.choice(NOUNS), R.choice(NOUNS)
    if k == 0: return f"Describe the {R.choice(QUALITIES)} of {R.choice(OFS)}."
    if k == 1: return f"Should the marble go in the {R.choice(['#TRASH monster', 'cloud', 'portal', 'end point'])}?"
    if k == 2: return f"Feed a hungry {n1[4:] if n1.startswith('the ') else n1}."
    if k == 3: return f"Potential upgrade: {R.choice(UPGR)}."
    if k == 4: return f"Releases data by {R.choice(RELEASERS)}."
    if k == 5: return f"Filters: {R.choice(FILTERS)}."
    if k == 6: return f"Log in credentials for {R.choice(LOGINS)}."
    if k == 7: return f"Riddle. If you throw a dog a bone and she no get your {R.choice(RIDDLE_END)}."
    if k == 8: return f"{n1.capitalize()} will {R.choice(CLOUDWORDS)} {n2} until a recursive search reaches its end point."
    if k == 9: return f"Not valid on {R.choice(NOT_VALID_ON)}." if False else f"Not valid on {R.choice(NOTVALID_ON)}."
    if k == 10: return f"If {n1} return {R.choice(['1', '0'])}."
    return R.choice(GREEK)

def base_line(act):
    r = R.random()
    pools = {1: ["cloud", "code"], 2: ["cloud"], 3: ["code"], 4: ["code", "cloud"], 5: ["code"], 6: ["code"]}[act]
    if r < .35: return R.choice(FIXED[R.choice(pools)])
    return frame_line()

def swap01(s):
    return s.replace("HELLO", "\0").replace("I am", "HELLO").replace("\0", "I am").replace("return 1", "\1").replace("return 0", "return 1").replace("\1", "return 0")

ACTS = [  # title, seconds budget
    ("Act one: the square and the marbles", 225), ("Act two: the clouds", 255), ("Act three: the square wave", 225),
    ("Act four: the chain of circles", 245), ("Act five: the stack of T", 265), ("Act six: not valid", 225),
]

def build():
    lines = []        # (act, speaker_index, display, spoken_text, op, reverse_audio)
    t = 8.0           # title card first
    voice = []        # (start_time, audio)
    seen = set()
    spoke_idx = {}
    def synth(si, text, speedmul=1.0, pitchadd=0):
        tag, kind, var, sp, pi = CAST[si]
        tts._lib.espeak_SetVoiceByName(var)
        x, sr = tts.say(spoken(text), int(sp * speedmul), max(0, min(99, pi + pitchadd)))
        return x
    out = []
    acts_meta = []
    for ai, (title, budget) in enumerate(ACTS, 1):
        t0 = t
        t += 4.0                                  # act title card
        bag = []
        stack = []
        def next_speaker():
            nonlocal bag
            if not bag: bag = list(range(5)); R.shuffle(bag)
            return bag.pop()
        def emit(si, display, op, rev=False, pitchadd=0, speedmul=1.0):
            nonlocal t
            x = synth(si, display, speedmul, pitchadd)
            if rev: x = x[::-1].copy()
            dur = len(x) / 22050
            out.append({"act": ai, "t": round(t, 3), "dur": round(dur, 3), "speaker": si, "tag": CAST[si][0], "text": display, "op": op, "reverse": rev})
            voice.append((t, x))
            t += dur + R.choice([.35, .5, .7, .9, 1.2, 1.6]) + (R.choice([1.5, 2.5]) if R.random() < .06 else 0)
        while t < t0 + budget:
            if ai == 5:                           # push ten, pop ten
                n = R.choice([6, 8, 10])
                pushed = []
                for k in range(1, n + 1):
                    txt = base_line(ai)
                    d = f"T {k} equals: {txt}"
                    emit(next_speaker(), d, "push")
                    pushed.append((k, txt))
                    if t > t0 + budget: break
                for k, txt in reversed(pushed):
                    emit(next_speaker(), f"T {k} pops: {txt}", "pop", rev=(k % 3 == 0), pitchadd=-8, speedmul=.92)
                    if t > t0 + budget + 6: break
                continue
            op = R.choices(["say", "negate", "swap", "vet", "sew", "say", "say"], k=1)[0]
            txt = base_line(ai)
            si = next_speaker()
            if op == "negate": emit(si, "Not valid on " + re.sub(r"^(\w)", lambda m: m.group(1).lower(), re.sub(r"[.?!]$", "", txt)) + ".", "negate")
            elif op == "swap" and swap01(txt) != txt: emit(si, swap01(txt), "swap")
            elif op == "vet" and txt in seen: emit(si, "Null check. Here ya go.", "vet")
            elif op == "sew":
                emit(si, re.sub(r"[.?!]$", "", txt) + ", and " + re.sub(r"^(\w)", lambda m: m.group(1).lower(), base_line(ai)), "sew")
            else: emit(si, txt, "say")
            seen.add(txt)
        acts_meta.append({"act": ai, "title": title, "start": t0, "end": t})
        t += 1.5
    # coda: the green cards
    t0 = t
    coda = [("World.", 0), ("Physics.", 1), ("e==E", 3), ("e approaches E.", 2), ("Knot.", 4), ("Knot.", 0)]
    t += 3
    for txt, si in coda:
        x = synth(si, txt); dur = len(x) / 22050
        out.append({"act": 7, "t": round(t, 3), "dur": round(dur, 3), "speaker": si, "tag": CAST[si][0], "text": txt, "op": "coda", "reverse": False})
        voice.append((t, x)); t += dur + 2.2
    acts_meta.append({"act": 7, "title": "Coda", "start": t0, "end": t})
    total = t + 14                                # credits
    return out, voice, acts_meta, total

if __name__ == "__main__":
    out, voice, acts, total = build()
    N = int(total * 22050) + 22050
    wav = np.zeros(N, np.float32)
    for t0, x in voice:
        i = int(t0 * 22050); wav[i:i + len(x)] += x
    sf.write("voice.wav", wav, 22050)
    json.dump({"seed": SEED, "cast": [c[0] + " " + c[1] for c in CAST], "acts": acts, "lines": out, "total": total}, open("script.json", "w"), indent=1)
    with open("script.txt", "w") as f:
        f.write("HIGH-LEVEL, OUT-OF-SYSTEM WORK\nDBT, episode one. Generated from the seed %d (sha256 of the twenty pictures).\n" % SEED)
        f.write("Cast (tag, creature): " + ", ".join(c[0] + " " + c[1] for c in CAST) + "\n\n")
        cur = 0
        for L in out:
            if L["act"] != cur:
                cur = L["act"]; f.write("\n== %s ==\n" % next(a["title"] for a in acts if a["act"] == cur))
            m, s = divmod(L["t"], 60)
            f.write("[%02d:%05.2f] %s: %s%s\n" % (m, s, L["tag"], L["text"], "   <reversed>" if L["reverse"] else ""))
    print("seed", SEED, "lines", len(out), "total", round(total, 1), "= %d:%02d" % divmod(int(total), 60))
    from collections import Counter
    print(Counter(l["op"] for l in out)); print(Counter(l["tag"] for l in out))
