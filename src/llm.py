"""LLM generation and voice rules.

Wraps the Anthropic SDK (migrated from the deprecated ``openai.ChatCompletion``)
and centralizes the "voice" of generated replies: the system persona, the task
instruction, and the post-generation HTML/reference formatting that shapes the
final discussion reply.
"""
from __future__ import annotations

import re
import time

import anthropic
from bs4 import BeautifulSoup

from src import config

# --------------------------------------------------------------------------- #
# Voice rules — the persona and task instruction, no longer buried in-function
# --------------------------------------------------------------------------- #
SYSTEM_PROMPT = (
    "You are a professor of {role}. You are replying to students' posts on a "
    "course discussion board. Write in a warm, professional, and encouraging "
    "academic voice. Provide useful information on the topic, incorporate "
    "related concepts, and end with a question that invites further discussion. "
    "Keep the reply to a few short paragraphs. Do not add a greeting line, a "
    "signature, or a references section."
)

USER_TEMPLATE = (
    "Respond to the following student's discussion post.\n\n"
    "{student_name}'s post:\n{student_response}"
)


# --------------------------------------------------------------------------- #
# Anthropic client + retry
# --------------------------------------------------------------------------- #
def get_client(api_key: str | None = None) -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=api_key or config.anthropic_key())


def call_claude_with_retry(client, **kwargs):
    """Call ``client.messages.create`` with up to 3 attempts, backing off on
    transient overload errors (529) and rate limits (429)."""
    max_attempts = 3
    backoffs = [10, 30]  # seconds before attempts 2 and 3
    last_err: Exception | None = None
    for attempt in range(max_attempts):
        try:
            return client.messages.create(**kwargs)
        except (anthropic.APIStatusError, anthropic.APIConnectionError) as e:
            status = getattr(e, "status_code", None)
            transient = status in (429, 529) or isinstance(e, anthropic.APIConnectionError)
            last_err = e
            if not transient or attempt == max_attempts - 1:
                raise
            wait = backoffs[attempt]
            print(f"    {status or 'connection'} error, retrying in {wait}s "
                  f"(attempt {attempt + 2}/{max_attempts})")
            time.sleep(wait)
    raise last_err  # pragma: no cover


def generate_reply(student_name: str, student_response: str, role: str, *,
                   client=None, model: str | None = None,
                   max_tokens: int = 1024) -> str:
    """Generate a discussion reply for a student's post using Anthropic."""
    client = client or get_client()
    resp = call_claude_with_retry(
        client,
        model=model or config.model(),
        max_tokens=max_tokens,
        system=SYSTEM_PROMPT.format(role=role),
        messages=[{
            "role": "user",
            "content": USER_TEMPLATE.format(
                student_name=student_name, student_response=student_response
            ),
        }],
    )
    return "".join(
        block.text for block in resp.content
        if getattr(block, "type", None) == "text"
    )


# --------------------------------------------------------------------------- #
# Input extraction + output formatting (voice post-processing)
# --------------------------------------------------------------------------- #
def get_formatted_response(s: str) -> str:
    """Extract the plain-text body of a student's HTML discussion post."""
    soup = BeautifulSoup(s, "html.parser")
    student_post = soup.select("p")
    all_text = [sp.text for sp in student_post]
    return "\n\n".join(all_text)


def response_html(s: str, course_text: str, signature: str = "Dr Cosley") -> str:
    """Format a generated reply as Canvas-ready HTML.

    Trims a trailing name/professor line, weaves an in-text course reference
    into the first substantial paragraph, and appends a signature and a
    references section built from ``course_text``.
    """
    reply_lines = s.splitlines()
    if reply_lines and "[your name]" in reply_lines[-1].lower():
        reply_lines = reply_lines[:-1]
    if reply_lines and "professor" in reply_lines[-1].lower():
        reply_lines = reply_lines[:-1]

    # Build the in-text course reference, e.g. "(Aronson et al., 2019)."
    year_match = re.search(r"20[0-9][0-9]", course_text)
    year = year_match.group(0) if year_match else ""
    course_ref = "(" + course_text.split(",")[0] + " et al."
    course_ref = course_ref.replace("<p>", "") + ", " + year + ")."

    # Weave the reference into the first substantial paragraph, if one exists.
    candidates = [(i, r) for i, r in enumerate(reply_lines) if len(r) > 100 and i > 0]
    if candidates:
        idx, para = candidates[0]
        sentences = para.split(".")
        if len(sentences) >= 2:
            last_sentence = sentences[-2]
            sentences = sentences[:-2] + [last_sentence + " " + course_ref]
            woven = ". ".join(sentences)
        else:
            # Single-sentence paragraph: append the reference directly.
            woven = para.rstrip() + " " + course_ref
        reply_lines = reply_lines[:idx] + [woven] + reply_lines[idx + 1:]

    # Wrap each paragraph in <p>; render blank lines as <p><br></p> so the
    # spacing is visible in Streamlit, Quill, and Canvas (empty <p></p>
    # collapses to zero height in most renderers).
    blank = "<p><br></p>"
    body = [("<p>" + x + "</p>") if x.strip() else blank for x in reply_lines]
    reply_html = "".join(body)
    reply_html += blank                       # space before signature
    reply_html += f"<p>{signature}</p>"
    reply_html += blank
    reply_html += "<p>References</p>"
    reply_html += blank
    reply_html += course_text
    return reply_html
