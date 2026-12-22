"""Requisite expressions: the model's output format

Instead of nested JSON, the model writes a boolean expression that follows the catalog text:

    prerequisite: (MATH 140 AND PHYS 101) OR [consent of instructor]; corequisite: CHEM 101L

- one clause per requisite type, separated by "; " (types are ANDed, as in the JSON labels)
- course codes as written; non-course requirements in [brackets]
- description text (grades, time limits) in {braces} after what it applies to: MATH 140 {MATH 140 with a C}
- AND binds tighter than OR; parentheses group
- an OR across requisite types nests typed groups: requires: (prerequisite: A) OR (corequisite: B)
- recommended preparation is `recommends`; enrollment limitations ("Restricted to ...", Limitation on
  Enrollment) are `entryCondition` (decision log 2026-12-15)
- no requisites: none

`to_expression` turns a golden label into its expression; `parse_expression` turns an expression back into
the CTDL-style label that requisite_eval scores. Both directions keep every DNF path and every description.
"""

TYPES = (
    "prerequisite",
    "corequisite",
    "coPrerequisite",
    "requires",
    "recommends",
    "entryCondition",
)
NONE = "none"


class ExpressionError(ValueError):
    """Text that isn't a valid requisite expression."""


# --- label -> expression ----------------------------------------------------------


def _top_level_or(text):
    """Whether text has an OR outside all parentheses, brackets and braces."""
    depth = 0
    for i, ch in enumerate(text):
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif depth == 0 and text.startswith(" OR ", i):
            return True
    return False


def _group(text):
    """Parenthesize an OR so it can sit inside an AND."""
    return f"({text})" if _top_level_or(text) else text


def _factor(profile):
    """Undo the labels' distributed AND-of-OR where every alternative repeats the same nested OR.

    The JSON labels write "(A or B) and (C or D)" as one of (A and one of (C, D)), (B and one of (C, D)),
    because a profile can hold only one alternative list. The expression can say it the way the text does:
    (A OR B) AND (C OR D). Returns (heads, shared) or None when the alternatives don't share a tail.
    """
    alternatives = profile.get("alternativeCondition", [])
    if len(alternatives) < 2 or "description" in profile:
        return None
    tails = [alt.get("alternativeCondition") for alt in alternatives]
    if (
        tails[0] is None
        or any(t != tails[0] for t in tails)
        or any("description" in alt for alt in alternatives)
    ):
        return None
    heads = [
        {k: v for k, v in alt.items() if k != "alternativeCondition"}
        for alt in alternatives
    ]
    if any(not h for h in heads):
        return None
    return heads, {"alternativeCondition": tails[0]}


def _profile(profile):
    """One profile as an AND of its parts; returns (text, number of top-level AND parts)."""
    factored = _factor(profile)
    if factored:
        heads, shared = factored
        own = {
            k: v
            for k, v in profile.items()
            if k not in ("alternativeCondition", "requiredNumber")
        }
        left = (
            _profile({**own, "alternativeCondition": heads})[0]
            if own
            else _profile({"alternativeCondition": heads})[0]
        )
        right = _profile(shared)[0]
        return f"{_group(left)} AND {_group(right)}", 2
    parts = [*profile.get("targetLearningOpportunity", [])]
    parts += [f"[{c}]" for c in profile.get("condition", [])]
    parts += [
        f"({key}: {_profile(profile[key])[0]})"
        for key in TYPES
        if key in profile
    ]
    alternatives = profile.get("alternativeCondition", [])
    if alternatives:
        options = []
        for alt in alternatives:
            text, size = _profile(alt)
            options.append(f"({text})" if size > 1 else text)
        either = " OR ".join(options)
        parts.append(f"({either})" if parts and len(options) > 1 else either)
    text = " AND ".join(parts)
    size = (
        len(parts)
        if not (len(parts) == 1 and alternatives and len(alternatives) > 1)
        else 2
    )
    if "description" in profile:
        text = (
            f"({text}) {{{profile['description']}}}"
            if size > 1
            else f"{text} {{{profile['description']}}}"
        )
        size = 1
    return text, size


def to_expression(label):
    clauses = [
        f"{key}: {_profile(label[key])[0]}" for key in TYPES if key in label
    ]
    return "; ".join(clauses) or NONE


# --- expression -> label ----------------------------------------------------------


class _Parser:
    def __init__(self, text):
        self.text = text
        self.i = 0

    def error(self, message):
        raise ExpressionError(
            f"{message} at character {self.i}: {self.text[self.i : self.i + 30]!r}"
        )

    def skip(self):
        while self.i < len(self.text) and self.text[self.i] == " ":
            self.i += 1

    def peek(self, token):
        self.skip()
        return self.text.startswith(token, self.i)

    def take(self, token):
        if not self.peek(token):
            self.error(f"expected {token!r}")
        self.i += len(token)

    def at_operator(self):
        """An AND / OR starting at the cursor (followed by a space, a group or the end)."""
        for op in (" AND", " OR"):
            end = self.i + len(op)
            if self.text.startswith(op, self.i) and (
                end == len(self.text) or self.text[end] in " ("
            ):
                return True
        return False

    def typed_prefix(self):
        """The requisite type at the cursor ("prerequisite: "), or None."""
        self.skip()
        for key in TYPES:
            if self.text.startswith(f"{key}:", self.i):
                self.i += len(key) + 1
                return key
        return None

    def clauses(self):
        label = {}
        while True:
            key = self.typed_prefix()
            if key is None:
                self.error("expected a requisite type")
            if key in label:
                self.error(f"{key} appears twice")
            label[key] = self.or_expr()
            self.skip()
            if self.i == len(self.text):
                return label
            self.take(";")

    def or_expr(self):
        options = [self.and_expr()]
        while self.peek("OR "):
            self.take("OR ")
            options.append(self.and_expr())
        if len(options) == 1:
            return options[0]
        return {"alternativeCondition": options}

    def and_expr(self):
        profile = self.atom()
        while self.peek("AND "):
            self.take("AND ")
            profile = _and(profile, self.atom())
        return profile

    def atom(self):
        self.skip()
        if self.peek("("):
            self.take("(")
            key = self.typed_prefix()
            inner = self.or_expr()
            self.take(")")
            profile = {key: inner} if key else inner
        elif self.peek("["):
            end = self.text.find("]", self.i)
            if end == -1:
                self.error("unclosed [")
            profile = {"condition": [self.text[self.i + 1 : end].strip()]}
            self.i = end + 1
        else:
            start = self.i
            while (
                self.i < len(self.text)
                and self.text[self.i] not in "(){};["
                and not self.at_operator()
            ):
                self.i += 1
            code = self.text[start : self.i].strip()
            if not code:
                self.error("expected a course, [condition] or (group)")
            profile = {"targetLearningOpportunity": [code]}
        if self.peek("{"):
            end = self.text.find("}", self.i)
            if end == -1:
                self.error("unclosed {")
            description = self.text[self.i + 1 : end].strip()
            self.i = end + 1
            profile = _describe(profile, description)
        return profile


def _describe(profile, description):
    if "description" in profile:  # already described: keep both by nesting
        return {"description": description, "alternativeCondition": [profile]}
    return {"description": description, **profile}


def _and(a, b):
    """One profile requiring both a and b (same DNF paths as a AND b)."""
    a = dict(a)
    simple = "description" not in b and "alternativeCondition" not in b
    if simple:
        for key in ("targetLearningOpportunity", "condition"):
            if key in b:
                a[key] = a.get(key, []) + b[key]
        for key in TYPES:
            if key in b:
                a[key] = _and(a[key], b[key]) if key in a else b[key]
        return a
    if "alternativeCondition" not in a:
        if set(b) <= {"alternativeCondition", "requiredNumber"}:
            a.update(
                b
            )  # b is only an OR: its options become a's, not one option wrapping them
        else:
            a["alternativeCondition"] = [
                b
            ]  # a one-option OR is the same as AND
    else:
        a["alternativeCondition"] = [
            _and(alt, b) for alt in a["alternativeCondition"]
        ]
    return a


_ORDER = (
    "description",
    "requiredNumber",
    "targetLearningOpportunity",
    "condition",
    *TYPES,
    "alternativeCondition",
)


def _tidy(profile):
    """Label conventions: requiredNumber 1 when there are more than two alternatives; key order as labeled."""
    profile = {
        key: _tidy(value) if key in TYPES else value
        for key, value in profile.items()
    }
    if "alternativeCondition" in profile:
        profile["alternativeCondition"] = [
            _tidy(alt) for alt in profile["alternativeCondition"]
        ]
        if len(profile["alternativeCondition"]) > 2:
            profile["requiredNumber"] = 1
    return {key: profile[key] for key in _ORDER if key in profile}


def parse_expression(text):
    """A requisite expression -> label dict (no "class" key). Raises ExpressionError."""
    text = " ".join(text.strip().split())
    if text.lower() in (NONE, ""):
        return {}
    label = _Parser(text).clauses()
    return {key: _tidy(value) for key, value in label.items()}


def parse_or_none(text):
    """parse_expression for scoring: None when the model's output isn't a valid expression."""
    try:
        return parse_expression(text)
    except ExpressionError:
        return None
