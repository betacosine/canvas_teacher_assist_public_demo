from src import canvas, llm


def test_get_formatted_response_extracts_paragraphs():
    html = "<p>First para.</p><p>Second para.</p>"
    out = llm.get_formatted_response(html)
    assert out == "First para.\n\nSecond para."


def test_system_prompt_includes_role():
    prompt = llm.SYSTEM_PROMPT.format(role="Psychology")
    assert "professor of Psychology" in prompt


def test_response_html_adds_reference_and_signature():
    course_text = (
        "<p>Aronson, E., Wilson, T. D. (2019). Social psychology. Pearson.</p>"
    )
    reply = (
        "Opening line.\n"
        "This is a substantial paragraph that is clearly longer than one "
        "hundred characters so that the reference weaving logic has a target "
        "sentence to attach to.\n"
        "Closing thought."
    )
    html = llm.response_html(reply, course_text, signature="Dr Cosley")
    assert "(Aronson et al., 2019)." in html
    assert "<p>Dr Cosley</p>" in html
    assert "<p>References</p>" in html
    assert html.endswith(course_text)


def test_response_html_handles_short_reply_without_crash():
    # No paragraph over 100 chars — must not raise, still appends refs section.
    html = llm.response_html("Thanks!\nGood point.", "<p>Smith (2021).</p>")
    assert "<p>References</p>" in html
    assert html.endswith("<p>Smith (2021).</p>")


def test_response_html_handles_single_sentence_long_paragraph():
    long_para = "y" * 130  # >100 chars, no period
    course_text = "<p>Smith, J. (2021). A title. Publisher.</p>"
    html = llm.response_html("Intro.\n" + long_para + "\nOutro.", course_text)
    assert "(Smith et al., 2021)." in html  # reference appended, no IndexError


def test_response_html_spacing_not_jammed():
    reply = ("Intro paragraph here.\n\n" + ("y" * 130) + "\n\nClosing thought.")
    html = llm.response_html(reply, "<p>Smith, J. (2021). Title. Pub.</p>")
    # Blank line before the signature and before References (not jammed on).
    assert "<p><br></p><p>Dr Cosley</p>" in html
    assert "<p><br></p><p>References</p>" in html
    # Blank paragraphs are visible <br> lines, never collapsed empty <p></p>.
    assert "<p></p>" not in html


def test_response_html_uses_real_fixture_entry():
    # A generated-style reply built around a real mock student post.
    entries = None
    import os
    os.environ["ST_LOCAL_TESTING"] = "1"
    entries = canvas.canvas_get_paginated(canvas.entries_url("uagc", 5, 77), {})
    student_text = llm.get_formatted_response(entries[0]["message"])
    assert "conditioning" in student_text.lower()
