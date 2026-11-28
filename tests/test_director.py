from hypothesis import given
from hypothesis import strategies as st

from okaeri.director import EMOTIONS, INTENSITIES, decide
from okaeri.safety import Severity

anything = st.one_of(st.none(), st.text(max_size=20), st.sampled_from(EMOTIONS))
soft = st.one_of(st.none(), st.fixed_dictionaries({}, optional={"face": st.sampled_from(["smile", "frown"]), "voice": st.sampled_from(["tired", "ok"])}))


@given(anything, anything, soft)
def test_concern_always_gets_a_caring_face(emotion, intensity, signals):
    for sev in (Severity.WATCH, Severity.URGENT):
        d = decide(emotion, intensity, sev, signals)
        assert d.emotion == "caring"
        assert d.audio_tag == "[warmly]"
        assert d.lean_in


@given(anything, anything, st.sampled_from(list(Severity)), soft)
def test_only_allowed_emotions_reach_the_avatar(emotion, intensity, sev, signals):
    d = decide(emotion, intensity, sev, signals)
    assert d.emotion in EMOTIONS
    assert d.intensity in INTENSITIES


def test_soft_signals_only_soften():
    d = decide("excitement", "high", Severity.NONE, {"voice": "tired"})
    assert d.intensity == "low"
    assert d.emotion == "caring"
