from pawne_engine.queues.film import _said, _token_stack_rows


def test_token_stack_rows_are_per_building_newest_first_and_capped():
    events = [
        {"t": 1, "event": "token placed", "item": "old", "place": "Library"},
        {"t": 2, "event": "token placed", "item": "gone", "place": "Library"},
        {"t": 3, "event": "token placed", "item": "middle", "place": "Library"},
        {"t": 4, "event": "token placed", "item": "new", "place": "Library"},
        {"t": 5, "event": "token picked up", "item": "gone", "place": "Library"},
        {"t": 6, "event": "token placed", "item": "newest", "place": "Library"},
        {"t": 7, "event": "token placed", "item": "pond-item", "place": "Duck Pond"},
    ]

    assert _token_stack_rows(events, 7) == {
        "Library": ["newest", "new", "middle", None],
        "Duck Pond": ["pond-item"],
    }
    assert _token_stack_rows(events, 3.5) == {
        "Library": ["middle", "gone", "old"],
    }


def test_worker_dialogue_keeps_long_text_and_every_presented_item():
    long_text = "This complete sentence must remain intact all the way through spoken dialogue."
    items = {
        "about": {"text": long_text},
        "first": {"text": "first complete offered item"},
        "second": {"text": "second complete offered item"},
        "third": {"text": "third complete offered item"},
    }
    event = {"question": "where does this go?", "about": "about",
             "presented": ["first", "second", "third"], "outcome": "accepted",
             "answer": ["Library"]}

    ask, offer = _said({"items": items}, event, items)

    assert long_text in ask
    assert all(items[k]["text"] in offer for k in event["presented"])
