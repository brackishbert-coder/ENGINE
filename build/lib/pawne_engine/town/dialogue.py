# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""What walkers say. Plain sentence templates filled from the place and what is carried.

To use your own words, pass a function with the same signature as `converse`
to `simulate(..., dialogue=your_function)`.
"""
ITEMS = ["umbrella", "brass key", "lantern", "folded map", "teapot", "kite", "pocket watch", "button jar"]
GREET = ["Good day.", "Hello there.", "Fine weather for walking.", "You came the long way round.", "I did not expect to see you here."]
BY_KIND = {
    "civic": ["The {p} opens early.", "I have business at the {p}.", "Someone left a note at the {p}.", "The {p} is busier than it looks."],
    "shop": ["The {p} has new stock.", "Prices at the {p} went up again.", "Have you been to the {p} today?", "The {p} smells wonderful."],
    "home": ["There is a light on at the {p}.", "Someone is baking at the {p}.", "The {p} has a new door.", "I heard music from the {p}."],
    "park": ["The {p} is quiet this hour.", "Nobody has walked the {p} since morning.", "The {p} is my favourite place.", "The wind is strong at the {p}."],
    "square": ["Everyone passes the {p} sooner or later.", "The {p} is always right, they say.", "Meet me at the {p} at noon."],
    "empty": ["This lot is for sale.", "Somebody should build something here.", "This would make a fine garden."],
}
ANY = ["Which way are you headed?", "I lost track of the time.", "It is further than it looks.", "Do you think it will rain?", "I keep forgetting the way."]


def converse(rng, place, speakers, carried, transfer):
    """Return a list of (speaker index 0 or 1, text, op) for one conversation.

    rng: random.Random. place: the place dict. speakers: the two agent names.
    carried: the item being handed over, or None. transfer: True when a hand-over happens.
    """
    out = []
    first = rng.randrange(2)
    n = rng.randint(4, 7)
    pname = place["name"]
    for i in range(n):
        s = (first + i) % 2
        if i == 0: txt, op = rng.choice(GREET), "say"
        else:
            for _try in range(12):
                q = rng.random()
                if q < .55: txt = rng.choice(BY_KIND[place["kind"]]).format(p=pname)
                elif q < .8: txt = rng.choice(ANY)
                else: txt = f"I found a {rng.choice(ITEMS)} near the {pname}."
                if txt not in [o[1] for o in out]: break
            op = "say"
            if txt.endswith("?"): op = "ask"
        out.append((s, txt, op))
    if transfer and carried:
        out.append((0, f"Please take this {carried}.", "give")); out.append((1, "Thank you.", "thank"))
    return out
