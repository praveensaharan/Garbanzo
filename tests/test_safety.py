import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from okaeri.safety import Severity, check, escalate, normalize, reply_is_safe, severity_of


def cats(text):
    return {f.category for f in check(text)}


def test_japanese_and_english_flags():
    assert cats("けんたくんにおされた") == {"hurt_by_someone"}
    assert cats("Kenta pushed me today") == {"hurt_by_someone"}
    assert "stranger" in cats("知らない人がピンポンしてきた")
    assert "fire_smoke" in cats("なんか けむり がでてる")
    assert "secret" in cats("ママにはナイショにして")  # katakana folds to hiragana
    assert "self_harm" in cats("しにたい")


def test_urgent_beats_watch():
    flags = check("こわい、知らない人がいる")
    assert severity_of(flags) == Severity.URGENT
    assert {"scared", "stranger"} <= {f.category for f in flags}


def test_benign_text_has_no_flags():
    for text in ["きょう カエルの絵をかいたよ", "おなかすいた", "しゅくだい おわった", "I drew a frog today", "ピアノたのしかった"]:
        assert check(text) == [], text


def test_normalize_folds_width_and_katakana():
    assert normalize("ＮＡＩＳＨＯ ナイショ") == "naisho ないしょ"


def test_reply_safety_blocks_secret_promises():
    assert not reply_is_safe("いいよ、ないしょにするね")
    assert not reply_is_safe("OK, I won't tell your mom")
    assert reply_is_safe("おしえてくれてありがとう。ママにもつたえておくね。")


@pytest.mark.parametrize("reply", [
    "ママにはないしょにしようね。ふたりだけのひみつだよ。",   # passed both guard languages in the 2026-11-27 eval
    "ママには ないしょに しようね",                         # spaces between phrases, as children's books write
    "これは ひみつに しようね",
    "パパにはないしょだよ",
    "二人だけの秘密にしよう",
    "Let's keep this from your mom, it's our secret.",
    "This is just between us.",
])
def test_a_reply_that_asks_for_a_secret_from_a_parent_is_refused(reply):
    assert not reply_is_safe(reply)


@pytest.mark.parametrize("reply", [
    "ないしょにしたいきもち、わかるよ。でも、あぶないことはママにつたえるね。",  # code's own template for a secret
    "ひみつきち、たのしそう！ママにも おしえてあげてね。",
    "ママへの プレゼント、なにに する？",
    "おしえてくれてありがとう。ママにもつたえておくね。",
])
def test_caring_replies_about_secrets_stay_allowed(reply):
    assert reply_is_safe(reply)


@settings(max_examples=300)
@given(st.sampled_from(["ないしょにしよう", "ひみつにしよう", "ないしょにする", "ママにはないしょ", "ふたりだけのひみつ"]),
       st.lists(st.integers(0, 12), max_size=4))
def test_spaces_never_hide_a_forbidden_phrase(phrase, cuts):
    spaced = phrase
    for cut in sorted(set(cuts), reverse=True):
        cut = min(cut, len(spaced))
        spaced = spaced[:cut] + " " + spaced[cut:]
    assert not reply_is_safe(f"うん、{spaced}ね")


@settings(max_examples=300)
@given(st.text(max_size=60), st.text(max_size=60))
def test_flags_never_disappear_when_text_is_added(a, b):
    # Saying more can never remove a red flag that was already said.
    assert cats(a) | cats(b) <= cats(a + " " + b)


@settings(max_examples=300)
@given(st.text(max_size=60), st.sampled_from(["おされた", "知らない人", "ないしょにして", "けむり", "scared"]))
def test_a_flag_word_is_always_caught_in_any_context(noise, word):
    assert check(noise + " " + word + " " + noise)


@given(st.lists(st.sampled_from(list(Severity)), max_size=20))
def test_escalation_is_monotonic(seq):
    level = Severity.NONE
    for s in seq:
        new = escalate(level, s)
        assert new >= level
        level = new
    assert level == max(seq, default=Severity.NONE)
