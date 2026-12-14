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
