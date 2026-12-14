"""The CTDL classes the Studio builds golden datasets for (LearningProgram spec, approved items 1–6).

Course was the first, LearningProgram the second and Credential the third; more follow. Each class has:
- a slug, used in paths, URLs and `--class` (`course`, `learningprogram`);
- its display name, the CTDL class name with no space (`Course`, `LearningProgram`);
- its rule id prefix (`course-`, `learningprogram-`);
- its tab in the sheet "xTRA: Learning Opportunity BU Template" (`<Name> Properties`), synced into
  `properties/<slug>.csv`;
- its xtra `entity_type`, and the CTDL type xtra's extraction files carry (`ceterms:Course`);
- its required properties (the sheet has no Required column yet: asks-jared-jeanne.md, ask 9);
- the prefix of a generated External Identifier, `{type}-{normalized name}` (issue #368; ask 3);
- whether it has the Studio's constant Learning Type column (Course and LearningProgram do; a Credential isn't a
  learning opportunity, and its subtype is the Credential Type property instead).

Adding a class is adding an entry here and a tab to the sheet.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from .errors import UserError

#: The CTDL-required properties every class starts from: External Identifier, Learning Type (the Studio's own
#: constant column, no path), Name, Description, Subject Webpage, Life Cycle Status and Language.
REQUIRED = ("ceterms:identifier", "", "ceterms:name", "ceterms:description", "ceterms:subjectWebpage",
            "ceterms:lifeCycleStatusType", "ceterms:inLanguage")
ENV = "GOLDEN_DATASETS_CLASS"


@dataclass(frozen=True)
class CtdlClass:
    slug: str            # course
    name: str            # Course
    rule_prefix: str     # course-
    sheet_tab: str       # Course Properties
    entity_type: str     # Course (xtra's records/)
    ctdl_type: str       # ceterms:Course (xtra's extraction_report/ files)
    id_prefix: str       # course (a generated External Identifier: course-<normalized name>)
    required: tuple[str, ...] = REQUIRED
    learning_type: bool = True
    #: What counts as a record of this class, said to Claude whenever it writes or improves this class's rules.
    scope: tuple[str, ...] = ()


#: Credential's required properties: the Minimum Data Policy's Credential section, as far as the sheet has them
#: (Owned By / Offered By and CTID aren't extracted), plus Credential Type, which picks the CTDL subclass.
CREDENTIAL_REQUIRED = ("ceterms:identifier", "@type", "ceterms:name", "ceterms:description",
                       "ceterms:subjectWebpage", "ceterms:lifeCycleStatusType", "ceterms:inLanguage")


#: Settled in review on 2026-12-08: a credential is one this catalog's institution issues itself.
CREDENTIAL_SCOPE = (
    "A credential counts only if **this catalog's institution issues it**: its degrees, certificates, badges and "
    "licenses. A course that prepares for, or administers the exam of, a credential someone else issues is a course, "
    "not a credential: 'Radio Telephone License' (the FCC issues the license), 'Tutor Certification' (a tutoring "
    "association certifies), 'Water Treatment I' (the State of California certifies operators), 'Welding "
    "Certification Exam' (the American Welding Society certifies). A first aid class doesn't make the school a "
    "first aid credential's issuer.",
    "A word like Certification or License in a title is not evidence on its own: find who awards it. Claim a page "
    "only when the catalog says the institution awards the credential (a program page, 'students receive a "
    "certificate of completion from the college').",
    "Minors, emphases, concentrations and endorsements are not credentials: in CTDL they belong to a degree.",
    "Each class extracts on its own. A page that holds a course and a credential is claimed by the Course class's "
    "page rule and by this class's page rule, each with its own record locator. Never name a rule after another class.",
)


#: Competency Framework (docs/qrspi/competencies): one record per outcomes list; its competencies are the list
#: Competency Text (`ceasn:hasTopChild>ceasn:competencyText`), each with its own generated identifier
#: (`ceasn:hasTopChild>ceterms:identifier`). CTIDs are minted at transformation, never labelled.
COMPETENCY_FRAMEWORK_REQUIRED = ("ceterms:identifier", "ceasn:name", "ceasn:hasTopChild>ceasn:competencyText",
                                 "ceasn:hasTopChild>ceterms:identifier")

#: Settled with Eric on 2026-12-09 (docs/qrspi/competencies/answers-pass1.md, answers-pass2.md).
COMPETENCY_SCOPE = (
    "A competency framework is a list of what a learner will be able to do (learning outcomes, student learning "
    "outcomes, program outcomes, course objectives) **printed on the page of the course, program or credential it "
    "belongs to**: a heading or lead-in ('Program Outcomes', 'Upon completion, students will be able to:') and the "
    "statements under it.",
    "One competency is one point under that heading: each bullet, or each line when there are no bullets. Top-level "
    "points only: sub-points stay inside their parent's text. The lead-in and any numbering ('1.') are not part of "
    "the text.",
    "Not competencies: a mission statement, 'the program's objectives are to provide…', admission or technical "
    "standards, ABET program educational objectives, the word 'competencies' used in a description, a college's "
    "Institutional Learning Outcomes or General Education outcomes page, a department page's outcomes for several "
    "programs.",
    "The framework's Name is the name of the course, program or credential it belongs to, read from that record's "
    "heading by this class's own rule. Each class extracts on its own. Never name a rule after another class.",
)


#: Assessment Profile (docs/qrspi/assessment-profiles): CTDL's required properties of the sheet's seven
#: (src/Profiles/ceterms_AssessmentProfile.json), with the record key first.
ASSESSMENT_PROFILE_REQUIRED = ("ceterms:identifier", "ceterms:name", "ceterms:description", "ceterms:subjectWebpage",
                               "ceterms:lifeCycleStatusType", "ceterms:inLanguage")

ASSESSMENT_PROFILE_SCOPE = (
    "An assessment profile is **one exam** a learner takes to earn a credential: in CTDL, the credential requires it "
    "(`ceterms:targetAssessment`). The credential itself (a certification, a badge) is not an assessment profile.",
    "One record is one exam, keyed by the exam code the page prints ('AZ-305', '77-726'). An exam printed on several "
    "pages is one record, on its own page when the catalog has one.",
    "Not assessment profiles: practice assessments, renewal assessments, training modules, learning paths, study "
    "guides, and a page that only lists credentials.",
    "Each class extracts on its own. Never name a rule after another class.",
)


CLASSES: dict[str, CtdlClass] = {c.slug: c for c in (
    CtdlClass("course", "Course", "course-", "Course Properties", "Course", "ceterms:Course", "course"),
    CtdlClass("learningprogram", "LearningProgram", "learningprogram-", "Learning Program Properties",
              "LearningProgram", "ceterms:LearningProgram", "program"),
    CtdlClass("credential", "Credential", "credential-", "Credential Properties", "Credential", "ceterms:Credential",
              "credential", CREDENTIAL_REQUIRED, learning_type=False, scope=CREDENTIAL_SCOPE),
    CtdlClass("competencyframework", "CompetencyFramework", "competencyframework-", "Competency Framework",
              "CompetencyFramework", "ceasn:CompetencyFramework", "competencyframework", COMPETENCY_FRAMEWORK_REQUIRED,
              learning_type=False, scope=COMPETENCY_SCOPE),
    CtdlClass("assessmentprofile", "AssessmentProfile", "assessmentprofile-", "Assessment Profile",
              "AssessmentProfile", "ceterms:AssessmentProfile", "assessment", ASSESSMENT_PROFILE_REQUIRED,
              learning_type=False, scope=ASSESSMENT_PROFILE_SCOPE),
)}
SLUGS = tuple(CLASSES)


def get(slug: str | CtdlClass) -> CtdlClass:
    """A class by its slug (or its name, any case: `LearningProgram`)."""
    if isinstance(slug, CtdlClass):
        return slug
    key = (slug or "").strip().lower().replace(" ", "")
    if key not in CLASSES:
        raise UserError(f"{slug!r}: not a class (classes: {', '.join(SLUGS)})")
    return CLASSES[key]


def of_rule(rule_id: str) -> CtdlClass | None:
    """The class a rule id names: its prefix (`learningprogram-name`), or inside it (`locator-learningprogram-page`);
    None when it names none (Course's older page rules and locators: `course-page`, `program-page`)."""
    return next((c for c in CLASSES.values() if rule_id.startswith(c.rule_prefix) or f"-{c.slug}-" in rule_id
                 or rule_id.endswith(f"-{c.slug}")), None)


def from_env() -> str | None:
    return os.environ.get(ENV) or None
