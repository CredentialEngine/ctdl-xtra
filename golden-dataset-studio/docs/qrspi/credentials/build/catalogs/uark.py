"""UARK (training.uark.edu, non-credit training portal): one credential per course page that says the course itself
is a certificate or certification, or that it awards a Certificate of Completion."""
from make_rules import external_id, generated, locator, page_rule, prop, shared

#: Words that say the course itself is the credential. `:contains()` is case-sensitive, which matters: "This
#: certification provides ..." is the course; "... eligible for this certification" (lower case) is an outside
#: certification exam that a certification-prep course prepares for.
AWARD_STATEMENTS = ("Certificate of Completion", "This certificat", "In this certificat", "This comprehensive certificat",
                    "directly to this certificat", "ertificate will", "Certification as a")

COURSE_DESCRIPTION = (
    "#long_desc:not(:has(> :is(h1, h2, h3, h4, h5, h6):first-child + :is(h1, h2, h3, h4, h5, h6))) > :is(p, div)"
    ":not(p ~ h1 ~ *):not(p ~ h2 ~ *):not(p ~ h3 ~ *):not(p ~ h4 ~ *):not(p ~ h5 ~ *):not(p ~ h6 ~ *)"
    ":not(:is(ul, ol, table) ~ *), "
    "#long_desc:has(> :is(h1, h2, h3, h4, h5, h6):first-child + :is(h1, h2, h3, h4, h5, h6)) > :is(p, div)"
    ":not(:has(~ :is(h1, h2, h3, h4, h5, h6, ul, ol, table))), "
    "#long_desc:not(:has(> p)):not(:has(> div)), "
    ".part:has(> #long_desc:has(> :is(h1, h2, h3, h4, h5, h6):first-child + :is(h1, h2, h3, h4, h5, h6))) + .part "
    "> #tech_reqs")


def rules() -> list[dict]:
    return [
        page_rule({"url_regex": "[?&]cmd=catalog&course=",
                   "requires_selector": ", ".join(f"#long_desc:contains('{w}')" for w in AWARD_STATEMENTS),
                   "forbids_selector": "#long_desc .placeholder-wave"},
                  "Course pages whose course is itself a certificate or certification, or awards a Certificate of "
                  "Completion.",
                  "Course's page rule (a course URL, a loaded `#long_desc`), plus a description that says so: "
                  "'Certificate of Completion', 'This certificate/certification ...', 'In this certificate', "
                  "'The ... certificate will', 'Certification as a ...'.",
                  "Most UARK courses are certification prep: they prepare for an outside exam (NHA, CompTIA, PTCB) "
                  "whose certification UArk doesn't award ('completing the course alone does not lead to "
                  "certification', About page). Those pages say 'this certification' in lower case, so they don't "
                  "match."),
        locator({}, "One credential per page.", "The whole page is the record.",
                "Each course page describes one course and the one award it gives."),
        external_id({**generated("h1")},
                    "credential- and the normalized course title ('credential-retort-processing-certification').",
                    "The page prints no code for the credential (the URL slug is the course's identifier), so the "
                    "name, generated."),
        prop("credential-name", "ceterms:name", "Name",
             {"rule_type": "css", "selector": "h1", "transforms": ["collapse_ws"]},
             "The course title ('Retort Processing Certification', 'Child Development: The First Three Years').",
             "The page heading, as Course's Name rule.",
             "The credential is the course's own award. The Registry names them '<course> Certificate of "
             "Completion'; the page prints only the course title, and a rule can't add words, so Name is the title "
             "and a title with no award word gives a blank Credential Type for a person to set. The four asphalt "
             "courses also print 'Pavement Maintenance and Rehabilitation Certificate' as a subheading; each page "
             "still says 'The <course> certificate will ...', so each course stays its own credential."),
        prop("credential-description", "ceterms:description", "Description",
             {"rule_type": "css", "selector": COURSE_DESCRIPTION, "join": "\n\n",
              "regex": "\\A\\s*([\\s\\S]*?)(?:\\n[^\\n]*:[ \\t]*|\\n[^\\n.!?:]{1,60})?\\s*\\Z", "group": 1,
              "transforms": ["strip"]},
             "The introduction of the course's long description.",
             "Course's Description rule (v6), word for word."),
        *shared("uark"),
    ]
