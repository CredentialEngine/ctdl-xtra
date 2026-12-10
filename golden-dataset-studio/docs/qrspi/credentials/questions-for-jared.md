# Credential: questions for Jared

Written 2026-12-08 while drafting the first Credential rules for AVC, CCSF, Marshall, UALR, WVU and UARK.

## Settled in review (2026-12-08)

**A credential belongs to a catalog only if that institution issues it.** A course that prepares for someone else's
credential is a course. Examples from AVC's catalog:

| AVC course page | The page says | Who issues the credential |
|---|---|---|
| ELTE 254 Radio Telephone License | "knowledge required to pass the FCC Radio Telephone operator's license exam" | the FCC |
| LAC 931 Level 1 Tutor Certification | "may be certified through a professional tutoring association" | a tutoring association |
| WDTO 120 Water Treatment I | "Grades 1 & 2 Operator Certification, Drinking Water Program, State of California" | the State of California |
| WELD 901 Welding Certification Exam | "the Structural Steel welding certification exam in accordance with AWS D1.1" | the American Welding Society |

This rule is now part of what the Studio tells Claude when it writes or improves Credential rules
(`classes.py`, `CREDENTIAL_SCOPE`). AVC's Credential page rule now claims program pages only (197 credentials).

Please confirm the edge cases below, which follow from it.

## Also settled (2026-12-08)

- UARK's Pharmacy Technician and Phlebotomy prep courses are not credentials. A Marshall "Certificate/Licensure"
  program is Marshall's certificate; the license is the state's.
- `ceterms:isPreparationFor` on courses is out of scope for Phase 1.

## Questions

1. **Dual and accelerated degrees.** "Biomedical Research, M.D./Ph.D." and Marshall's 51 "Accelerated Graduate Degree"
   pages each name two awards. In the Registry, is that two credentials, or one with two types? This decides whether
   the Studio needs a way to split one name into two records (about 36 credentials today, plus the 51).
2. **Recognition badges.** Marshall's Dean's List e-badge: is a recognition a credential? Default: no.
3. **UARK.** There the credential is the course itself, and its title carries no award word, so 20 of 24 types are
   blank. Default: keep "type from the name only" and pick those 20 by hand.
