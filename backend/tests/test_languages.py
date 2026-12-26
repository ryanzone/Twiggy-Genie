"""Other languages: safety words are still understood, and replies are translated."""

import asyncio

import pytest

from app.agent import decide
from app.agent.genie import Conversation, Turn
from app.agent.llm import LLMError
from app.languages import LANGUAGES, reply_note, translate_messages


@pytest.mark.parametrize("text", ["haan", "Haan ji", "aama", "haudu", "avunu",
                                  "हाँ", "ஆம்", "ಹೌದು", "అవును", "होय"])
def test_yes_in_other_languages(text):
    assert decide.is_yes(text)


@pytest.mark.parametrize("text", ["nahi", "vendam", "beda", "vaddu", "nako",
                                  "नहीं", "வேண்டாம்", "ಬೇಡ", "వద్దు", "नको"])
def test_no_in_other_languages(text):
    assert decide.is_no(text)
    assert not decide.is_yes(text)


@pytest.mark.parametrize("text", ["haan lekin ek aur", "हाँ लेकिन कम तीखा", "aama but no onion"])
def test_yes_with_a_change_is_not_a_yes(text):
    assert not decide.is_yes(text)


@pytest.mark.parametrize("text", [
    "mujhe peanut se allergy hai", "peanuts nahi chahiye", "bina peanut ke kuch",
    "peanut vendam", "peanut beda", "mungfali se allergy hai", "मुझे मूंगफली से एलर्जी है",
    "வேர்க்கடலை வேண்டாம்", "ಕಡಲೆಕಾಯಿ ಬೇಡ", "వేరుశెనగ వద్దు", "शेंगदाणे नको",
])
def test_allergy_in_other_languages(text):
    assert "peanut" in decide.stated_allergens(text)


def test_liking_a_food_is_not_an_allergy():
    assert decide.stated_allergens("mungfali chikki chahiye") == []


def test_every_language_keeps_names_and_yes():
    for code in LANGUAGES:
        assert "'yes'" in reply_note(code)
        assert translate_messages(code, "Total ₹92")[-1]["content"] == "Total ₹92"


def test_replies_are_offered_in_english_and_five_mixes_only():
    assert list(LANGUAGES) == ["en", "hinglish", "tanglish", "kanglish", "tenglish", "minglish"]


class Translator:
    """Stands in for the model: returns one fixed translation, or fails."""

    def __init__(self, words=None):
        self.words = words

    async def stream(self, messages, tools):
        assert tools == []  # translating must not be able to call tools
        if self.words is None:
            raise LLMError("busy")
        yield self.words


def localise(language, llm):
    turn = Turn(Conversation(language=language), None, llm, lambda event: None)
    return asyncio.run(turn.localise("Total ₹92"))


def test_translation_goes_above_the_english_facts():
    assert localise("hinglish", Translator("Kul ₹92")) == "Kul ₹92\n\nTotal ₹92"


def test_english_is_kept_when_translation_fails():
    assert localise("hinglish", Translator()) == "Total ₹92"
    assert localise("en", None) == "Total ₹92"
