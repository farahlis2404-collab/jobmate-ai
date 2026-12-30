from src.ui.answer_format import clean_final_answer


def test_plain_text_is_unchanged():
    assert clean_final_answer("Strong fit for the role.") == "Strong fit for the role."


def test_code_fence_is_removed():
    text = "```markdown\n**Match score:** 0.73\n- Strength one\n```"

    assert clean_final_answer(text) == "**Match score:** 0.73\n- Strength one"


def test_json_final_answer_is_unwrapped():
    text = '{"final_answer": "The candidate is a good fit."}'

    assert clean_final_answer(text) == "The candidate is a good fit."


def test_json_without_final_answer_is_left_alone():
    text = '{"other": 1}'

    assert clean_final_answer(text) == text


def test_empty_input_returns_empty_string():
    assert clean_final_answer("") == ""
