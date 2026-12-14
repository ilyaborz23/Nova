from services.assistant_service import split_buttons


def test_buttons_line_becomes_buttons():
    text, buttons = split_buttons("Basic is 249 ₪.\n\nWhat fits you?\n[[buttons: A website | No website | A shop]]")
    assert text == "Basic is 249 ₪.\n\nWhat fits you?"
    assert buttons == ["A website", "No website", "A shop"]


def test_no_line_no_buttons():
    assert split_buttons("Hello") == ("Hello", [])


def test_one_option_is_not_buttons_but_the_line_is_hidden():
    assert split_buttons("Ok [[buttons: yes]]") == ("Ok", [])


def test_at_most_four_and_no_repeats():
    _, buttons = split_buttons("? [[Buttons: a | b | a | c | d | e]]")
    assert buttons == ["a", "b", "c", "d"]


def test_clean_text_drops_junk_and_keeps_hebrew():
    from services.assistant_service import clean_text
    assert clean_text("לעסק\ue000\U000f0001 עם אתר") == "לעסק עם אתר"
    assert clean_text("ס" + "\u0301" * 12 + "ל") == "ס" + "\u0301" * 3 + "ל"
    assert clean_text("שָׁלוֹם 249 ₪ 👋\nשורה") == "שָׁלוֹם 249 ₪ 👋\nשורה"


def test_thai_inside_hebrew_is_found_and_cut():
    from services.assistant_service import allowed_scripts, drop_foreign_letters, foreign_letters
    history = [{"role": "user", "content": "כמה זה עולה?"}]
    scripts = allowed_scripts("he", history)
    text = "לס\u0e18\u0e38\u0e23\u0e01 עם אתר, מסלול **בסיסי** (Start) ב-249 ₪ 👋"
    assert foreign_letters(text, scripts)
    assert drop_foreign_letters(text, scripts) == "לס עם אתר, מסלול **בסיסי** (Start) ב-249 ₪ 👋"
    assert not foreign_letters("שָׁלוֹם Nova 249 ₪", scripts)
    # A customer writing Russian in a Hebrew chat gets Russian
    assert not foreign_letters("Привет", allowed_scripts("he", [{"role": "user", "content": "Привет"}]))


def test_wrong_alphabet_is_rewritten_once(dal, business):
    from services.assistant_service import AssistantService

    class FakeLLM:
        def __init__(self):
            self.calls = 0

        def get_reply(self, history, prompt, tools=None):
            self.calls += 1
            return "לס\u0e18\u0e38\u0e23\u0e01 עם אתר" if self.calls == 1 else "לעסק עם אתר"

        def embed(self, *a, **k):
            return []

    llm = FakeLLM()
    assistant = AssistantService(dal, llm=llm)
    assistant.knowledge.search = lambda *a, **k: []
    business = dict(business, widget_language="he")
    reply, _ = assistant.answer(business, None, [{"role": "user", "content": "כמה זה עולה?"}])
    assert reply == "לעסק עם אתר" and llm.calls == 2
