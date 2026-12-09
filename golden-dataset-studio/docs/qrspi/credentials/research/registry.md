# Registry research: how our institutions' credentials are typed

This is section 6 of the Credential research. Sections 1-5 (the CTDL classes) are in [ctdl.md](ctdl.md).

The Credential Engine Registry holds what institutions, or Credential Engine on their behalf, have actually
published. It shows how Credential Engine classifies real awards in practice.

Fetched 2026-12-07 with public, read-only GETs. No API key was used.

## Method

This reuses the approach in `xtra-explorer/tools/fetch_registry.py` (in `~/repos/ctdl-xtra-local`). `xtra-cli`'s
`registry.py` uses the keyed assistant search, so it was not used. Three public endpoints:

| Endpoint | Used for |
|---|---|
| `https://credentialengineregistry.org/ce-registry/search?fts={name}&envelope_ctdl_type=ceterms:CredentialOrganization` | Finding each organization's CTID by name |
| `https://credentialengineregistry.org/ce-registry/search?owned_by={org CTID}&per_page=200&page=N` | Every record the organization **owns**. The `X-Total` response header gives the count. |
| `https://credentialengineregistry.org/resources/{ctid}` | One record's CTDL JSON-LD (one example per type, saved) |
| `https://apps.credentialengine.org/finderAPI/organization/{org CTID}` | Credential Finder's `Connections` count ("Owns/Offers N Credential(s)"). It covers credentials the organization owns **or offers**, which the Registry search cannot filter on. |

The search has no working `offeredBy` filter (`ceterms:offeredBy={ctid}` returned 0 even for UALR, which offers 189).
So an organization's "offers only" credentials are visible only through the Finder count.

Raw files, all under `research/registry-raw/`:

| File(s) | Content |
|---|---|
| `{org}-owned-p{N}.json` | Raw `owned_by` search pages, unchanged (envelopes with `decoded_resource`) |
| `finder-organization/{ctid}.json` | Raw Finder API organization responses |
| `resources/{ctid}.json` | Raw `/resources/{ctid}` for one example of each credential type per organization (32 files) |
| `fts/fts-*.json` | Full-text sweeps for California award names: the first 1,000 hits per phrase, as a **compact extract** (type, name, owner, subjectWebpage, isNonCredit, degreeMinor/Concentration). Full pages were about 2 MB each and were not kept. |
| `fts/org-names.json` | Owner CTID to name and state, resolved from `/resources/{owner}` |
| `ca-college-type-counts.json` | Exact counts per credential class for five California colleges (`owned_by` + `envelope_ctdl_type`, `X-Total`) |
| `fts/fts-minor-concentration-emphasis.json` | Searches for minors, concentrations and emphases (see below) |

---

## 6a. The six organizations

### Summary

| Organization | Org CTID | Credentials owned (Registry) | Finder: "Owns/Offers N Credential(s)" |
|---|---|---|---|
| Antelope Valley College (CA) | `ce-c67bf86a-7ed0-4ea0-9d0e-049a7f18c345` | **0** | no connections |
| Antelope Valley Community College District (CA) | `ce-f20746b5-3837-4c2b-9dc6-b26ce48ee5bf` | **0** | no connections |
| City College of San Francisco (CA) | `ce-bc50c9a0-01ee-4baf-9a2b-bafc29ca9082` | **0** | no connections |
| Marshall University (WV) | `ce-6e3b9fd7-10f5-4acd-800d-4fe4e3aadee5` | 37 | 37 (and 42 learning opportunities) |
| Marshall University Research Corporation (RCBI) | `ce-5b02907c-a9ec-4fe4-a86a-dd013756ca4f` | 0 (3 LearningPrograms) | - |
| University of Arkansas at Little Rock | `ce-e439cfc7-6db2-46b3-9a21-5ec5de0f2988` | 189 | 189 |
| West Virginia University | `ce-3cc4e2c2-9e8d-4097-8674-5938ffc6c6d4` | **0** | no connections |
| University of Arkansas, Fayetteville | `ce-57603921-78ce-455c-88b5-00506fb33701` | 414 (299 academic + 115 training.uark.edu) | 414 |
| University of Arkansas Global Campus (offers the training.uark.edu certificates) | `ce-6009ea00-52ac-4e03-b45c-2315755cd8b3` | 0 owned | 115 (offered) |

"No connections" means the Finder response has `"Connections": null`. Each of these four organizations has only its
own organization record in the Registry. A search for "West Virginia University" restricted to
`ceterms:BachelorOfScienceDegree` also returned 0.

**There is no separate Registry organization for UArk Professional and Workforce Development.** Searches for
"Professional and Workforce Development" and "training.uark.edu" found no organization. Its 115 certificates are
**owned by UArk Fayetteville and offered by UArk Global Campus**. Every one has `subjectWebpage`
`https://training.uark.edu/portal/training`, and its `offeredBy` is
`https://credentialengineregistry.org/resources/ce-6009ea00-52ac-4e03-b45c-2315755cd8b3`.

### Marshall University: 37, all `ceterms:MicroCredential`

| @type | Count | Examples (name, CTID) |
|---|---|---|
| `ceterms:MicroCredential` | 37 | "Generative Artificial Intelligence 101 For Mental Health Providers" `ce-5c6d80c8-0f2e-43fe-b38b-d8bb6f005cd1`; "Digital Evidence Collection: [1] Introduction To Digital Evidence" `ce-b71f2857-2a57-44c9-ae14-7e947c3068d6`; "Durable Skills - Resilience" (one of a series) |

All point at `https://www.marshall.edu/microcredentials/`. No Marshall degrees or academic certificates are
published. RCBI owns three LearningPrograms ("Cyber Forensics & Security", "Advertising/Public Relations",
"Manufacturing Fast Track / CNC Operator").

### University of Arkansas at Little Rock: 189

| @type | Count | Examples (name, CTID) |
|---|---|---|
| `PostBaccalaureateCertificate` | 29 | Applied Statistics `ce-09e8959a-1883-4224-be6d-b008ed57f519`; Business Analytics `ce-f4ac8645-7b5c-4649-adc1-8df90d176f8b`; Financial Accounting Analysis `ce-5ff5f681-8a45-44b5-9a16-789e701655bd` |
| `TechnicalLevel1Certificate` | 28 | Applied Design `ce-c27c384f-a15d-4754-b34a-e96fbef522c6`; Chemical Technician `ce-63c6334d-0ce1-43e2-97a1-cdd2f03d4aee`; Law Enforcement Administration `ce-45f8457f-2352-46ca-bc5b-f44aa8aa22bc` |
| `BachelorOfScienceDegree` | 25 | Biology `ce-40522f45-65f0-48ca-ab84-49597c31a4bf`; Mechanical Engineering `ce-43fded59-c34b-4d7b-ad42-0cd6c09ed8ad`; Elementary Education `ce-b76d73c1-d843-4dc9-acd4-b6cc7bd28605` |
| `BachelorOfArtsDegree` | 24 | Anthropology `ce-69fd08c0-d64d-4aea-a133-cf7f04e6967d`; Interdisciplinary Studies `ce-a02a2328-15f8-40c6-9fda-25d95ec59243`; Art `ce-e83bf825-798b-4a49-861b-566774bc540c` |
| `MasterOfScienceDegree` | 15 | Bioinformatics `ce-61dff3bc-85e9-4b43-9fdf-2f256ffafb0a`; Mechanical Engineering `ce-5283e250-ae50-4c4b-ab06-539867a50272` |
| `BachelorDegree` | 14 | Accounting `ce-606fe2fb-82d4-4243-aed6-ee822bdea01b`; Professional Studies `ce-e7ff6b92-4a02-4eac-a145-4fcdf8b0985a`; Music Education `ce-9ca8fd69-9546-4f92-b3c2-7bf454598048` |
| `MasterDegree` | 13 | Business Administration `ce-ce113256-5b50-4097-86c4-7eaabf57945d`; Social Work `ce-12301a0b-a507-465a-ac79-5af989e58d9b` |
| `MasterOfArtsDegree` | 11 | Applied Communication Studies `ce-4b83277c-e009-4dd8-8399-4fdf0fd5808e`; Biology `ce-4c45812b-36e5-4ae9-ade3-275205f00ab0` |
| `TechnicalLevel2Certificate` | 8 | Advanced Software Development `ce-0124aa46-1b69-47f5-a000-284489f3ecc3`; Advanced Cybersecurity `ce-e47ab03f-c7a9-4876-afa4-164301645f63` |
| `AssociateOfScienceDegree` | 6 | Computer Science `ce-f3c91896-c9ee-4ea8-ac59-1838da96a5bd`; Mechanical Engineering Technology `ce-321f6d27-3232-4a88-af1e-c876ac69c484` |
| `ResearchDoctorate` | 6 | Bioinformatics `ce-2b35b5c4-7ac3-4022-a1f6-da6f8c47a037`; Applied Sciences `ce-a610ff58-a6bd-41e0-8f74-f9afcc6cf4e7` |
| `BasicTechnicalCertificate` | 3 | Cyber-Informed Engineering `ce-0ce1ee48-4a7b-4e61-9b9e-428c89350a35`; Digital Forensics `ce-64139f00-42db-4766-9c23-6c3abdd4bb09` |
| `AssociateOfAppliedScienceDegree` | 3 | Nursing `ce-1819db7a-264e-4f10-bd78-3bf25a969098`; Crime Scene Investigation `ce-19b307be-24a6-47a9-bf78-c635016cfb49` |
| `DoctoralDegree` | 2 | Higher Education `ce-357e5e5e-21ba-4c81-b6a4-ba01be8809ed`; Educational Administration `ce-7d89fa34-a9f6-4c0e-bd88-67a3dd5ccc11` |
| `ProfessionalDoctorate` | 1 | Law `ce-0c42461f-c3b7-4d06-ae71-b9e65271bdc7` |
| `AssociateOfArtsDegree` | 1 | General Education `ce-4c414671-2788-49f9-92a7-cb11283fc8e2` |

UALR uses 16 different classes.

### University of Arkansas, Fayetteville: 414

| @type | Count | Examples (name, CTID) |
|---|---|---|
| `CertificateOfCompletion` | 115 | (all training.uark.edu) Accounting Professional Certificate of Completion `ce-3b8855a0-17f2-4909-b55b-d86010b3bcf1`; Advanced Manufacturing Certificate of Completion `ce-bee267d6-69b8-426c-afd6-7404403e785a`; AI for Marketing Certificate of Completion `ce-de25f12c-06a6-472d-b5ca-495777cdbf75` |
| `BachelorOfScienceDegree` | 61 | Earth Science `ce-0442940f-4dce-4a8d-a620-dbbecdc2e507`; Mechanical Engineering `ce-492de3b9-fab1-41bd-9c65-136137637081`; Accounting `ce-deb6ce44-281f-4142-aed2-e1d2ef099ea6` |
| `MasterOfScienceDegree` | 50 | Electrical Engineering `ce-b16b3dc3-a0f1-4114-8d4b-a9362c9f5f39`; Mechanical Engineering `ce-f8f949b5-0f53-4256-b8f3-cc533b6f6e5b` |
| `BachelorOfArtsDegree` | 36 | Economics `ce-e5708c35-d886-47cc-aea8-baceeed34be1`; Drama Education `ce-7759e16b-403e-44a3-9ea7-cf50b70eaccd` |
| `ResearchDoctorate` | 34 | Economics `ce-c96d50eb-8d3b-4c9c-ac99-703d3e691985`; Business Administration `ce-26362211-7823-4ee3-8a9d-18bc4b4740af` |
| `MasterDegree` | 33 | Accounting `ce-7f37a57b-77b4-4e76-92f9-4cb788ab1f10`; Professional Accounting `ce-1cd47773-705b-40fc-a216-bc2053319609`; Business Administration `ce-92962d83-c804-40f4-a67c-26db40f7132a` |
| `PostBaccalaureateCertificate` | 32 | Engineering Management `ce-329c6557-3753-42c4-9271-21d99348cd14`; Business Law `ce-9a96c2fd-d5b4-49a1-8756-44db3caeb4d1` |
| `MasterOfArtsDegree` | 19 | Economics `ce-19482ba4-731e-4211-8a8a-3b7f4d5bd4f4`; English `ce-c26cca71-933c-4182-a979-727766059461` |
| `BachelorDegree` | 11 | Architecture `ce-d7983ce4-ff50-439e-9b72-25fb94bdfb6b`; Graphic Design `ce-72f5e6d3-f66a-4a9d-b0cc-439b7a51a181`; Music `ce-6f3cb9bc-ff55-469d-94a5-4ee7be5eca44` |
| `PostMasterCertificate` | 6 | Family Nurse Practitioner `ce-1a88d19c-bff0-447c-9161-84b0db2e3484`; Educational Statistics & Research Methods `ce-cb76ffca-eded-4fb6-b4b7-236afdbe11df` |
| `TechnicalLevel1Certificate` | 6 | Brewing Science `ce-852dd43d-6b2b-436b-aa16-8e08b1138fd4`; Geospatial Technologies `ce-0a1cdfc2-6f06-4c6a-b441-796b6fba28b5` |
| `DoctoralDegree` | 5 | Educational Leadership `ce-4ea0f10a-4abb-4434-9c50-6a78fea4f5ba`; Higher Education `ce-6800bcf9-ef70-4dcb-a5ca-21da72f76d16` |
| `ProfessionalDoctorate` | 3 | Law `ce-8b409b3e-ab8e-4643-a450-5a4c85ec6f21`; Nursing Practice `ce-3c44582c-ee0d-4746-bd08-a7aa317f7567`; Occupational Therapy `ce-1dfba2d0-4aab-44a3-93db-b8d57b5de025` |
| `SpecialistDegree` | 2 | Educational Leadership `ce-19f125a3-82f1-4cc0-9adf-08a1c4b7743b`; Curriculum & Instruction `ce-92407b24-c53d-4b4a-b9c0-3148819b415c` |
| `TechnicalLevel2Certificate` | 1 | Poultry Science `ce-eefa49a7-2fd7-4b9f-8ac2-c174ef8143f8` |

UArk Fayetteville also owns 59 `LearningProgram` records (all training.uark.edu, for example "Accounting Professional
Program" `ce-8731d485-8c92-4b2d-a450-7d9fecae7177`, the program behind the matching Certificate of Completion) and 54
`Course` records.

### What these records look like

The academic credentials at UALR and UArk (all except the training.uark.edu certificates) share a bulk-published
shape. Example: `resources/ce-8b409b3e-ab8e-4643-a450-5a4c85ec6f21.json` (UArk "Law", `ProfessionalDoctorate`).

- `ceterms:name` is **only the field** ("Law", "Earth Science", "Accounting"). The degree level and kind are carried
  only by `@type`.
- `ceterms:description` is the placeholder "Program descriptions are available on institutional websites".
- `ceterms:subjectWebpage` is a generic page (`https://www.uark.edu/`, `https://ualr.edu/academics/`).
- `ceterms:degreeMajor` holds the field as a `CredentialAlignmentObject` (`targetNodeName` "Law"): 254 of UArk's
  299 academic records and 121 of UALR's 189 have it. `credentialId` (for example "5200"), `instructionalProgramType`
  and `occupationType` (SOC codes) are present, which suggests an IPEDS/CIP-derived load.
- `degreeMinor` and `degreeConcentration`: **none** of the 640 credentials of these three institutions use them.
- `isNonCredit`: **none** set it, including the 115 training.uark.edu Certificates of Completion.

So a Registry record of this kind will **not** contain the catalog's award name ("B.S.M.E.", "Bachelor of Science
in Mechanical Engineering"). Comparing a Studio extraction with it means comparing `@type` plus field name.

### Minors and concentrations at these six

None. No credential owned by Marshall, UALR or UArk has "minor", "concentration", "emphasis", "track" or
"option" in its name, and none uses `degreeMinor` or `degreeConcentration`. UArk graduate certificates
(`PostBaccalaureateCertificate`, for example "Business Law") are separate awards, not minors.

---

## 6b. How California community college awards are typed

None of our California institutions (Antelope Valley, CCSF) has published anything, so other California community
colleges were used.

### Exact counts for five California colleges

From `registry-raw/ca-college-type-counts.json`: one `X-Total` count per (organization, class) pair, over all 48
credential classes plus `LearningProgram` and `Course`. Classes with zero are omitted.

| College | Org CTID | Certificate | CertificateOfCompletion | OpenBadge | AssociateDegree | AssociateOfArtsDegree | AssociateOfScienceDegree | Course |
|---|---|---|---|---|---|---|---|---|
| De Anza College | `ce-3568a5fd-f4be-4766-b4a9-755edbe06396` | 143 | | | | 56 | 23 | 1,761 |
| Chaffey College | `ce-e993c80b-a224-49da-84f0-029835eb0ddd` | 88 | 3 | 102 | | 26 | 58 | 884 |
| East Los Angeles College | `ce-4c8c722a-0874-4dcf-8f32-e84149624504` | 206 | | | 82 | | | |
| Los Angeles Mission College | `ce-8128cb70-2fa5-4219-9070-468e28c76e22` | 95 | | | 54 | | | |
| Los Angeles City College | `ce-7cd3741d-b795-4db5-bd68-e1c8312120fd` | 133 | | | 72 | | | |

**Not one of these colleges uses an `AcademicCertificate` subclass** (no Technical Level, Basic Technical or General
Education certificates). Every for-credit and noncredit certificate is the plain `ceterms:Certificate`. The one
exception is Chaffey's 3 noncredit `CertificateOfCompletion` records.

### By award name (full-text sweeps)

Each sweep is the first 1,000 Registry hits for the phrase, kept only when the record's **name** contains the phrase,
with owners resolved to a state. These are samples (the `X-Total` for each phrase is in the thousands, because the
full-text search matches the words loosely), but the pattern is consistent.

| Award name | Records whose name contains it (of first 1,000 hits) | Of those, California owners | California typing |
|---|---|---|---|
| "Certificate of Achievement" | 867 | 608 (13 colleges: East LA 83, De Anza 75, Chaffey 74, LA Trade-Tech 69, LA City 62...) | **608 of 608 `ceterms:Certificate`** |
| "Certificate of Competency" (CA noncredit) | 77 | 77 (LA Mission 21, LA Southwest 16, West LA 15...) | **77 of 77 `ceterms:Certificate`**; 7 set `isNonCredit` = true |
| "Certificate of Completion" | 901 | 102 | 101 `Certificate`, 1 `CertificateOfCompletion` (a workforce board, not a college) |
| "Certificate of Accomplishment" | 0 | - | The full-text ranking never surfaced one in the first 1,000. **Not found**; no conclusion. |
| "for Transfer" (AA-T / AS-T) | 251 | 250 | 198 `AssociateDegree`, 35 `AssociateOfArtsDegree`, 17 `AssociateOfScienceDegree` |

Examples:

| Name | @type | Owner | CTID |
|---|---|---|---|
| Management - Certificate of Achievement | `Certificate` | Chaffey College | `ce-f1523500-e31b-4047-a3c3-10124d324d8a` |
| Certificate of Achievement in IGETC | `Certificate` | Los Angeles Mission College | `ce-a0fca50b-a799-4da6-952c-f415c112e7c9` |
| Certificate of Achievement in IGETC | `Certificate` | East Los Angeles College | `ce-2537ce83-9835-4613-89b1-937bb230f0f7` |
| Certificate of Competency in Robotics | `Certificate` | Los Angeles Mission College | `ce-1069ad78-9581-4c3e-b2c8-e458ae54fbe9` |
| Certificate of Competency in ESL Civics | `Certificate` | Los Angeles Harbor College | `ce-beeaa6f5-5cb3-4480-b144-3fa8ae5ae0ba` |
| Certificate of Completion in E-Commerce | `Certificate` | Los Angeles City College | `ce-8a62c3e9-dc11-41d8-a9b5-10bd3615f14f` |
| Phlebotomy Technician - Noncredit Certificate of Completion | `CertificateOfCompletion` | Chaffey College | `ce-b0c90b9d-6932-41c8-b2a6-77d1d218d212` |
| Music for Transfer - AA-T | `AssociateOfArtsDegree` | Chaffey College | `ce-c6a01f1e-fa59-41cb-b0eb-aabdb7123cc8` |
| Physics for Transfer - AS-T | `AssociateOfScienceDegree` | Chaffey College | `ce-a83a76f2-8838-439f-8eb5-084c35981447` |
| Associate in Arts for Transfer (A.A.-T.) Degree in English for Transfer | `AssociateOfArtsDegree` | De Anza College | `ce-2f0c2cd4-723c-4532-ae41-718850006ef2` |
| Associate in Arts in Music for Transfer (AA-T) Degree | `AssociateDegree` | East Los Angeles College | `ce-9d72c8f0-37af-47e4-a091-a5717cdca434` |
| Associate in Arts in Psychology for Transfer (AA-T) | `AssociateDegree` | West Hills CCD | `ce-201d4a13-01fa-498b-a909-8fd7549a2fdd` |

Outside California, the same "Certificate of Achievement" name is also published as `CertificateOfCompletion`,
`LearningProgram`, `LearningOpportunityProfile`, `Certification` and `License`, for example
"Accounting - Certificate of Achievement" `ce-60ce0215-06e8-4e32-9b7c-22be3ce72e1c` (`CertificateOfCompletion`). The
same award name does not reliably give the same class across publishers.

---

## 6c. Minors, concentrations and emphases elsewhere in the Registry

None of our six organizations publishes any, so the whole Registry was searched. Method: full-text search for the
word, restricted to one class at a time (`fts={word}&envelope_ctdl_type=ceterms:{Class}`). Only the first page (up
to 100) was read, and a record counts only if its **name** contains the word. File:
`registry-raw/fts/fts-minor-concentration-emphasis.json`.

| Word in name | Credential classes it appears in (name hits on first page) | LearningProgram |
|---|---|---|
| "minor" | `Certificate` 1 real minor ("Minor in Geography", University of Colorado, `ce-0b22c27f-eaee-4a56-8d16-5f214a97d139`; the other 2 hits are "Minor Repair" trade certificates); `BachelorDegree` 3, `BachelorOfArtsDegree` 2, `BachelorOfScienceDegree` 1, all "degree **with** a minor" variants | 3 ("Music Minor", Wingate `ce-bf2bd2fe-73dd-4d77-88ea-780729716e54`) |
| "concentration" | `BachelorDegree` 98, `BachelorOfScienceDegree` 50, `BachelorOfArtsDegree` 6, `AssociateDegree` 100 (page full), `MasterDegree` 100 (page full), `Certificate` 37 (mostly technical-college "Pipe Welding Concentration" style) | 11 ("Music Industry Concentration", Wingate `ce-54c3aa5b-1fec-4cdc-98c6-69d7244278be`) |
| "emphasis" | `BachelorOfScienceDegree` 77, `AssociateDegree` 48, `BachelorDegree` 44, `MasterDegree` 18, `Certificate` 28, `CertificateOfCompletion` 2, `BachelorOfArtsDegree` 1 | 17 ("Performance Emphasis", Wingate `ce-e43b3a8d-65fc-4073-99bc-f9c7fb26db70`) |

`degreeMinor` was not set on any of the name hits.

Examples of the common pattern, **one Degree record per degree + concentration**:

| Name | @type | CTID |
|---|---|---|
| MBA--Finance Concentration (Ohio University) | `MasterDegree` | `ce-51e0b650-98ed-4848-b1ba-630e4aba89f5` |
| Bachelor of Science in Marine Science with a Concentration in Biology (Kutztown) | `BachelorOfScienceDegree` | `ce-7faca6c6-fd9d-427c-99c0-7cbd94649445` |
| Biology - Human Biology Concentration (Southern Maine) | `BachelorDegree` | `ce-19db6866-8f7c-44c2-a4dc-27f52f0610af` |
| Art - Studio Emphasis (Akron) | `BachelorDegree` | `ce-9307f152-148d-4c1d-a054-826907273658` |
| Bachelor of Science, IT - Software Emphasis (WGU) | `BachelorOfScienceDegree` | `ce-c08d7d82-402e-4e6b-a7ad-1ab813d0b056` |
| Bachelor of Arts in Geography with a Minor in General Geography (Kutztown) | `BachelorOfArtsDegree` | `ce-2b701e62-0a04-4c83-849c-016b89204aa3` |

**What publishers do, compared with the CTDL reading in [ctdl.md](ctdl.md) section 2:**

- **Concentrations, emphases and options** are commonly published as **separate Degree records**, one per variant,
  named "Degree - X Concentration". CTDL's handbook models them as one degree with alternative conditions. Publishers
  don't. A catalog listing "B.S. Biology, Ecology concentration" can therefore legitimately yield a Credential
  candidate, typed as the degree.
- **Stand-alone minors are almost never Credentials.** Among the first-page hits there was 1 `Certificate`; the rest
  are LearningPrograms or "degree with minor" variants. This supports keeping minors out of the Credential list.


---

## What this means for the shared-rules question

1. **Credential Engine's own publishing is coarse for community colleges and fine-grained for universities.**
   California colleges use the plain `Certificate` and either `AssociateDegree` or AA/AS. The Arkansas universities
   use 14-16 classes, including the IPEDS-banded Technical Level certificates and the four doctorate/specialist
   classes.
2. **Both levels of detail are valid CTDL** (the parent-class fallback, [ctdl.md](ctdl.md) section 1). A
   golden-set rule that demands `TechnicalLevel1Certificate` will disagree with every California Registry record. A
   rule that accepts the parent class will agree with both.
3. **The Registry rarely records the award name.** University records name only the field. California records do
   include "Certificate of Achievement", "AA-T" and so on in `name`. The class is the stable signal.
4. **Minors are not published as Credentials, and concentrations are published as degree variants.** At our
   institutions neither appears, and `degreeMinor` / `degreeConcentration` are unused. Elsewhere, "Degree - X
   Concentration/Emphasis" is commonly its own Degree record (section 6c), while minors are LearningPrograms or
   nothing.
5. **Four of our six organizations (Antelope Valley, CCSF, WVU, and PWD as its own organization) have no Registry
   credentials.** Golden values for them cannot be checked against the Registry.
