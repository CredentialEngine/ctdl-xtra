"""Prompt format for the requisite-extraction fine-tune (src/trainer.py).

One golden row becomes a three-turn chat: the system prompt below, the course's normalized requisite
lines (src/normalize.py: model_input) as the user turn, and the label as a requisite expression (src/requisite_expr.py)
as the assistant turn. Qwen2.5-Instruct's own chat template renders it.
"""

from .normalize import model_input
from .requisite_expr import to_expression

SYSTEM_PROMPT = """\
Extract the course's requisites from its catalog lines as a requisite expression.
Write one clause per requisite type, separated by "; ":
- prerequisite: completed before the course
- corequisite: taken at the same time
- coPrerequisite: completed before OR taken at the same time ("Pre/Corequisite", "PR or CONC",
  "X or concurrent enrollment")
- requires: an OR whose options are different requisite types, e.g.
  requires: (prerequisite: A) OR (corequisite: B)
- recommends: recommended or advisory preparation, not required ("Advisory:", "Recommended
  Preparation:", "encouraged")
- entryCondition: who may enroll ("Restricted to ...", "Limitation on Enrollment:"): [Senior standing]
Inside a clause:
- course codes as written: MATH 140
- non-course requirements (consent, standing, placement, licenses) in brackets, verbatim: [consent of instructor]
- grade or time-limit text in braces after what it applies to, verbatim: MATH 140 {MATH 140 with a C or better}
- AND, OR and parentheses as the text groups them: MATH 140 AND (PHYS 101 OR PHYS 111)
If there are no requisites, write: none"""

# Qwen's chat-template turn openers, used by train_on_responses_only to mask
# everything but the assistant's answer out of the loss.
INSTRUCTION_PART = "<|im_start|>user\n"
RESPONSE_PART = "<|im_start|>assistant\n"


def answer_text(label):
    """The assistant turn: the label as a requisite expression."""
    return to_expression(
        {key: value for key, value in label.items() if key != "class"}
    )


def to_messages(row):
    """One golden row -> system / user / assistant chat messages."""
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": model_input(row["source_block"])},
        {"role": "assistant", "content": answer_text(row["label"])},
    ]
