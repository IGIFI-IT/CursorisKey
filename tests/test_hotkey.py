from cursoriskey.hotkey import ComboLatch, ComboMatcher


def test_matcher_needs_every_key():
    matcher = ComboMatcher("<ctrl>+<alt>+space")
    assert matcher.matches({"ctrl", "alt"}) is False
    assert matcher.matches({"ctrl", "alt", "space"}) is True
    assert matcher.matches({"ctrl", "alt", "space", "shift"}) is True


def test_latch_fires_once_per_hold():
    latch = ComboLatch("<ctrl>+<alt>+space")
    assert latch.feed({"ctrl"}) is False
    assert latch.feed({"ctrl", "alt"}) is False
    assert latch.feed({"ctrl", "alt", "space"}) is True
    assert latch.feed({"ctrl", "alt", "space"}) is False
    assert latch.feed({"ctrl", "alt", "space", "x"}) is False
    # Releasing any key re-arms it.
    assert latch.feed({"ctrl", "alt"}) is False
    assert latch.feed({"ctrl", "alt", "space"}) is True
