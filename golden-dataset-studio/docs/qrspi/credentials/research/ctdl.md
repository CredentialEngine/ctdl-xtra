# CTDL research: Credential subclasses

Research for adding `ceterms:Credential` to Golden Dataset Studio. The question behind it: can the Credential
subclasses (Bachelor of Science Degree, Digital Badge, License and so on) share one set of extraction rules?

Written 2026-12-07. Registry findings (how real institutions' credentials are typed) are in
[registry.md](registry.md).

## Sources and how far to trust them

| Source | What it is | Date |
|---|---|---|
| `~/repos/xtra-mockup/reference/ctdl/ctdl-schema.json` | The CTDL schema as JSON-LD (`@graph`, 1,031 nodes, 139 classes). Classes carry `rdfs:subClassOf` and `meta:domainFor`; properties carry `schema:domainIncludes`. | File saved 2026-10-07 |
| `~/repos/xtra-mockup/reference/ctdl/handbook.txt` | Text of https://credreg.net/ctdl/handbook | Page says "Last Updated on 2/20/2024" (line 61); saved 2026-10-07 |
| `~/repos/xtra-mockup/reference/ctdl/minimum-data-policy.txt` | Text of https://credreg.net/registry/policy | Page says "Last Updated on 2/3/2025" (line 62); saved 2026-10-07 |
| `credential-properties-2026-12-07.csv` (this folder) | Jared's properties sheet, row "Credential Type", column "Controlled Vocabulary" | 2026-12-07 |

**Blocker: the live credreg.net pages could not be read.** On 2026-12-07 every request to
`credreg.net/ctdl/handbook`, `credreg.net/ctdl/terms/*`, `credreg.net/registry/policy` and
`credreg.net/ctdl/schema/encoding/json` returned HTTP 403 to an automated fetcher. Every fact below comes from the
local copies dated 2026-10-07. The credreg.net links are given so a person with a browser can check them. Anything
added to CTDL between 2026-10-07 and today is not reflected here.

Line numbers below (for example `handbook.txt:216`) point into the local files.

---

## 1. The subclass tree under `ceterms:Credential`

**Answer: 48 classes sit under `ceterms:Credential`** (8 direct subclasses, 40 deeper). They are computed from
`rdfs:subClassOf` in `ctdl-schema.json`. The handbook's "Credential Classes" list (`handbook.txt:216-364`) and the
Minimum Data Policy's "Credential Type" list (`minimum-data-policy.txt:1453-1501`) name the same 48, and the policy
adds `ceterms:Credential` itself.

`ceterms:Credential` is not meant to be used on its own. Its description says:

> "The ceterms:Credential class is broadly defined to encompass credentials used across domains and communities of
> practice. The class should be used only when speaking of credentials in general. Subclasses of ceterms:Credential as
> defined by Credential Engine (or other communities) should be used when referencing specific types of credentials."
> (`ctdl-schema.json`, `ceterms:Credential` `dct:description`; https://credreg.net/ctdl/terms/Credential)

> "In the Credential Registry, individual credentials must be assigned the appropriate Credential Class. The general
> Credential superclass should not be used by itself in published CTDL records." (`handbook.txt:213`)

When nothing specific fits, use the nearest parent:

> "Where a specific subclass does not exist for the type of credential being described, the nearest parent class
> should be used. For example, a "Bachelor of Architecture" is neither a Bachelor of Science nor a Bachelor of Arts and
> so should be described as a Bachelor Degree." (`handbook.txt:216`)

> "We do not have "Other not elsewhere defined" classes. If there is no specific subtype for the thing being described,
> any broader type can be used. So there is no "Other Degree" class; you should use "Degree" if the degree you are
> describing doesn't fit into any of the subclasses we have." (`handbook.txt:139`)

The schema also marks each term's status. 22 of the 48 are `vs:stable`. The other 26 are `vs:unstable`: `AcademicCertificate` and its 11
subclasses, the eight named Associate/Bachelor/Master "of Arts/of Science" degrees, `SpecialistDegree`, and most
other Certificate subclasses. "Unstable" is CTDL's maturity flag; the terms are still
published and used in the Registry.

### Full tree with definitions (quoted from `ctdl-schema.json`)

Definitions are `rdfs:comment`; *Description* is `dct:description`; *Usage note* is `vann:usageNote`.

| # | Class (indent = subclass) | Label | Status | Definition (rdfs:comment), quoted |
|---|---|---|---|---|
| 1 | [`ceterms:Badge`](https://credreg.net/ctdl/terms/Badge) | Badge | stable | Recognition designed to be displayed as a marker of accomplishment, activity, achievement, skill, interest, association, or identity. |
| 2 | &nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:DigitalBadge`](https://credreg.net/ctdl/terms/DigitalBadge) | Digital Badge | stable | Badge offered in digital form. |
| 3 | &nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:OpenBadge`](https://credreg.net/ctdl/terms/OpenBadge) | Open Badge | stable | Visual symbol containing verifiable claims in accordance with the Open Badges specification and delivered digitally. |
| 4 | [`ceterms:Certificate`](https://credreg.net/ctdl/terms/Certificate) | Certificate | stable | Credential which designates participation in, completion of, or demonstration of requisite knowledge and skills for a formal academic or training program, an occupation, or non-formal learning. <br>*Description:* Distinct from degrees of higher education and typically non-renewable. For degrees of higher education use an appropriate type from the Degree hierarchy. |
| 5 | &nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:AcademicCertificate`](https://credreg.net/ctdl/terms/AcademicCertificate) | Academic Certificate | unstable | Credential awarded for successful completion of a formal education program, demonstrating requisite knowledge and skills. <br>*Description:* Formal education programs include academic, career, technical programs with defined completion requirements and often require approvals by provincial or federal government. |
| 6 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:BasicTechnicalCertificate`](https://credreg.net/ctdl/terms/BasicTechnicalCertificate) | Basic Technical Certificate | unstable | Credential awarded at a postsecondary level for successful completion of a formal education program that is completed within one semester, demonstrating competencies within a specific occupational area, indicating job readiness. <br>*Description:* Typically equivalent to a United States IPEDS level 1a that specifies postsecondary certificates of less than 300 clock hours, or less than 9 semester or trimester credit hours, or less than 13 quarter credit hours and UNESCO ISCED 2011 Levels 3 or 4. |
| 7 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:GeneralEducationLevel1Certificate`](https://credreg.net/ctdl/terms/GeneralEducationLevel1Certificate) | General Education Level 1 Certificate | unstable | Credential award at a postsecondary level for successful completion of general education courses that cover a broad range of foundational academic skills and takes less than 1 year. <br>*Description:* Can lead to a General Education Certificate Level 2 or a degree. Equivalent to a United States IPEDS Award Level 1b that specifies postsecondary certificates of 300-899 clock hours, or 9-29 semester or trimester credit hours, or 13-44 quarter credit hours and UNESCO ISCED 2011 Level 4. <br>*Usage note:* If the competencies are related to a specific subject area or occupational area use the Technical Level 1 or use a Higher Education Certificate. |
| 8 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:GeneralEducationLevel2Certificate`](https://credreg.net/ctdl/terms/GeneralEducationLevel2Certificate) | General Education Level 2 Certificate | unstable | Credential award at a postsecondary level for successful completion of general education courses that takes at least 1 year that cover a broad range of foundational academic skills and takes less than 2 years to complete. <br>*Description:* Can lead to a degree. Equivalent to a United States IPEDS Award Level 2 that specifies postsecondary certificates of at least 900 but less than 1,800 clock hours, or at least 30 but less than 60 semester or trimester credit hours, or at least 45 but less than 90 quarter credit hours and UNESCO ISCED 2011 Level 4. <br>*Usage note:* If the competencies are related to a specific subject area or occupational area use the Technical Level 2 or use a Higher Education Certificate. |
| 9 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:HigherEducationLevel1Certificate`](https://credreg.net/ctdl/terms/HigherEducationLevel1Certificate) | Higher Education Level 1 Certificate | unstable | Credential awarded at the postsecondary level for successful completion of a formal higher education program that takes about one year in a specific subject. <br>*Description:* Typically equivalent to 60 ECTS Credits at Level 5 in the European Qualifications Framework or UNESCO ISCED 2011 Level 5. |
| 10 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:HigherEducationLevel2Certificate`](https://credreg.net/ctdl/terms/HigherEducationLevel2Certificate) | Higher Education Level 2 Certificate | unstable | Credential awarded at the postsecondary level for successful completion of a formal higher education program that takes about two years in a specific subject. <br>*Description:* Typically equivalent to 120 ECTS Credits at Level 5 in the European Qualifications Framework and the Short Cycle in the Qualifications Framework of the European Higher Education Area, or UNESCO ISCED 2011 Level 5. |
| 11 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:PostBaccalaureateCertificate`](https://credreg.net/ctdl/terms/PostBaccalaureateCertificate) | Post-Baccalaureate Certificate | unstable | Credential award that requires completion of an organized program of study at a level beyond that of a bachelor's degree, which is designed for persons who have completed a baccalaureate degree but does not meet the requirements of a master's degree. <br>*Description:* This may include certificates that are for specialties within an occupational field or occupational program of study. Equivalent to a United States IPEDS Award Level 6 and UNESCO ISCED 2011 Level 7. |
| 12 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:PostMasterCertificate`](https://credreg.net/ctdl/terms/PostMasterCertificate) | Post-Master Certificate | unstable | Credential award that requires completion of an organized program of study beyond that of a master's degree, which is designed for persons who have completed a master's degree but does not meet the requirements of a doctor's degree. <br>*Description:* This may include certificates that are for specialties within an occupational field or occupational program of study and can include post-doctoral first professional certificates such as healthcare and law. Equivalent to a United States IPEDS Award Level 7 or 17, 18, and 19, and UNESCO ISCED 2011 Level 8. |
| 13 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:SecondaryEducationCertificate`](https://credreg.net/ctdl/terms/SecondaryEducationCertificate) | Secondary Education Certificate | unstable | Credential for successful completion of a formal secondary-level education program that is less than a diploma and does not indicate completion of secondary education graduation requirements. <br>*Usage note:* Use Diploma or General Education Development to indicate completion of secondary education graduation requirements. |
| 14 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:TechnicalLevel1Certificate`](https://credreg.net/ctdl/terms/TechnicalLevel1Certificate) | Technical Level 1 Certificate | unstable | Credential award at a postsecondary level for successful completion of a formal education program that is more than one semester and less than 1 year, demonstrating competencies within a specific subject area or an occupational area indicating job readiness. <br>*Description:* Can lead to a Technical Certificate Level 2 or a degree. Equivalent to a United States IPEDS Award Level 1b that specifies postsecondary certificates of 300-899 clock hours, or 9-29 semester or trimester credit hours, or 13-44 quarter credit hours and UNESCO ISCED 2011 Level 4. |
| 15 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:TechnicalLevel2Certificate`](https://credreg.net/ctdl/terms/TechnicalLevel2Certificate) | Technical Level 2 Certificate | unstable | Credential award at a postsecondary level for successful completion of a formal education program that is at least 1 year but less than 2 years, demonstrating competencies within a specific subject area or in an occupational area indicating job readiness. <br>*Description:* Can lead to a degree. Equivalent to a United States IPEDS Award Level 2 that specifies postsecondary certificates of at least 900 but less than 1,800 clock hours, or at least 30 but less than 60 semester or trimester credit hours, or at least 45 but less than 90 quarter credit hours and UNESCO ISCED 2011 Level 4. |
| 16 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:TechnicalLevel3Certificate`](https://credreg.net/ctdl/terms/TechnicalLevel3Certificate) | Technical Level 3 Certificate | unstable | Credential award at a postsecondary level for successful completion of a formal education program that is at least 2 years but less than 4 years, demonstrating competencies within specific occupational areas indicating job readiness. <br>*Description:* Can lead to a degree. Equivalent to a United States IPEDS Award Level 4 that specifies certificates of 1,800 or more clock hours, or 60 or more semester or trimester credit hours, or 90 or more quarter credit hours and UNESCO ISCED 2011 Level 5. |
| 17 | &nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:CertificateOfCompletion`](https://credreg.net/ctdl/terms/CertificateOfCompletion) | Certificate of Completion | stable | Credential that acknowledges completion of an assignment, training or other activity. <br>*Description:* A record of the activity may or may not exist, and the credential may or may not be designed as preparation for another resource such as a credential, assessment, or learning opportunity. |
| 18 | &nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:CertificateOfParticipation`](https://credreg.net/ctdl/terms/CertificateOfParticipation) | Certificate of Participation | unstable | Credential that acknowledges attendance and/or engagement in an activity. <br>*Description:* These certificates do not imply completion, or mastery of specific skills, or that a grade has been awarded, but recognize the individual's active participation with an activity. A record of the activity may or may not exist, and the credential may or may not be designed as preparation for another resource such as a credential, assessment, or learning opportunity. |
| 19 | &nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:ProfessionalCertificate`](https://credreg.net/ctdl/terms/ProfessionalCertificate) | Professional Certificate | unstable | Credential awarded for demonstrating competencies in a profession or particular occupational field, including job readiness. <br>*Description:* These certificates validate competency in tasks, tools, software, or procedures within a particular industry and are often awarded by training centers, career and technical education, industry organizations, or businesses. |
| 20 | &nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:ProficiencyCertificate`](https://credreg.net/ctdl/terms/ProficiencyCertificate) | Proficiency Certificate | unstable | Credential awarded after assessment of skills in a specific area defined by a recognized body of experts, without regard for how the skills were learned. <br>*Description:* Examples of specific areas include language, typing, music, and dance. |
| 21 | &nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:WorkBasedLearningCertificate`](https://credreg.net/ctdl/terms/WorkBasedLearningCertificate) | Work-Based Learning Certificate | unstable | Credential awarded for work-based learning and earn-and-learn models that meet standards and are applicable to industry, trades, occupations, and professions. <br>*Description:* Work-based learning includes many types of skills training that are occupation specific including, but not limited to apprenticeships. |
| 22 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:ApprenticeshipCertificate`](https://credreg.net/ctdl/terms/ApprenticeshipCertificate) | Apprentice Certificate | stable | Credential awarded at the Apprentice level for successful completion of an apprenticeship program in industry trades and professions. |
| 23 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:JourneymanCertificate`](https://credreg.net/ctdl/terms/JourneymanCertificate) | Journeyman Certificate | stable | Credential awarded at the Journeyman level for successful completion of an apprenticeship program in industry trades and professions. |
| 24 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:MasterCertificate`](https://credreg.net/ctdl/terms/MasterCertificate) | Master Trade Certificate | stable | Credential awarded at the Master level for demonstration of the highest level of skills and performance in industry trades and professions. |
| 25 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:PreApprenticeshipCertificate`](https://credreg.net/ctdl/terms/PreApprenticeshipCertificate) | Pre-Apprenticeship Certificate | unstable | Credential awarded to indicate readiness for an apprentice-level program. |
| 26 | [`ceterms:Certification`](https://credreg.net/ctdl/terms/Certification) | Certification | stable | Time-limited, revocable, renewable credential awarded by an authoritative body for demonstrating the knowledge, skills, and abilities to perform specific tasks or an occupation. <br>*Description:* Certifications can typically be revoked if not renewed, for a violation of a code of ethics (if applicable) or proven incompetence after due process. Description of revocation criteria for a specific Certification should be defined using Revocation Profile. |
| 27 | [`ceterms:Degree`](https://credreg.net/ctdl/terms/Degree) | Degree | stable | Academic credential conferred upon completion of a program or course of study, typically over multiple years at a college or university. |
| 28 | &nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:AssociateDegree`](https://credreg.net/ctdl/terms/AssociateDegree) | Associate Degree | stable | College/university award for students typically completing the first two years of full-time postsecondary school education. <br>*Description:* Equivalent to an award at UNESCO ISCED 2011, Level 5, and United States IPEDS Award Level 3. <br>*Usage note:* Use this class for types of Associate Degrees that are not covered by more specific subtypes. |
| 29 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:AssociateOfAppliedArtsDegree`](https://credreg.net/ctdl/terms/AssociateOfAppliedArtsDegree) | Associate of Applied Arts Degree | unstable | College/university award for students typically completing two years of full-time postsecondary school education in a technical, professional, or vocational program with an emphasis on direct employment in the arts and social sciences fields. <br>*Description:* Equivalent to an award at UNESCO ISCED 2011, Level 5, and United States IPEDS Award Level 3. <br>*Usage note:* Use the name property to capture local variations on what this class covers. |
| 30 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:AssociateOfAppliedScienceDegree`](https://credreg.net/ctdl/terms/AssociateOfAppliedScienceDegree) | Associate of Applied Science Degree | unstable | College/university award for students typically completing two years of full-time postsecondary school education in a technical, professional, or vocational program with an emphasis on direct employment in applied scientific and technological fields. <br>*Description:* Equivalent to an award at UNESCO ISCED 2011, Level 5, and United States IPEDS Award Level 3. <br>*Usage note:* Use the name property to capture local variations on what this class covers. |
| 31 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:AssociateOfArtsDegree`](https://credreg.net/ctdl/terms/AssociateOfArtsDegree) | Associate of Arts Degree | unstable | College/university award for students typically completing the first two years of full-time postsecondary school education with an emphasis in the liberal arts and sciences such as the humanities and social science fields. <br>*Description:* Equivalent to an award at UNESCO ISCED 2011, Level 5, and United States IPEDS Award Level 3. <br>*Usage note:* Use the name property to capture local variations on what this class covers. |
| 32 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:AssociateOfScienceDegree`](https://credreg.net/ctdl/terms/AssociateOfScienceDegree) | Associate of Science Degree | unstable | College/university award for students typically completing the first two years of full-time postsecondary school education with an emphasis in scientific and technical fields and professional fields of study. <br>*Description:* Equivalent to an award at UNESCO ISCED 2011, Level 5, and United States IPEDS Award Level 3. <br>*Usage note:* Use the name property to capture local variations on what this class covers. |
| 33 | &nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:BachelorDegree`](https://credreg.net/ctdl/terms/BachelorDegree) | Bachelor's Degree | stable | College/university award for students typically completing three to five years of education where course work and activities advance skills beyond those of the first one to two years of college/university study. <br>*Description:* Equivalent to an award at UNESCO ISCED 2011, Level 6, and United States IPEDS Award Level 5. <br>*Usage note:* Use for 5-year cooperative (work-study) programs. A cooperative plan provides for alternate class attendance and employment in business, industry, or government; thus, it allows students to combine actual work experience with their college studies. Also includes bachelor's degrees in which the normal 4 years of work are completed in 3 years. |
| 34 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:BachelorOfArtsDegree`](https://credreg.net/ctdl/terms/BachelorOfArtsDegree) | Bachelor of Arts Degree | unstable | College/university award for students typically completing three to five years of education where course work and activities advance skills beyond those of the first one to two years of college/university study, with an emphasis in the liberal arts and sciences such as the humanities and social science fields. <br>*Description:* Equivalent to an award at UNESCO ISCED 2011, Level 6, and United States IPEDS Award Level 5. <br>*Usage note:* Use the name property to capture local variations on what this class covers. |
| 35 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:BachelorOfScienceDegree`](https://credreg.net/ctdl/terms/BachelorOfScienceDegree) | Bachelor of Science Degree | unstable | College/university award for students typically completing three to five years of education where course work and activities advance skills beyond those of the first one to two years of college/university study, with an emphasis in scientific and technical fields and professional fields of study. <br>*Description:* Equivalent to an award at UNESCO ISCED 2011, Level 6, and United States IPEDS Award Level 5. <br>*Usage note:* Use the name property to capture local variations on what this class covers. |
| 36 | &nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:DoctoralDegree`](https://credreg.net/ctdl/terms/DoctoralDegree) | Doctoral Degree | stable | Highest credential award for students who have completed both a bachelor's degree and a master's degree or their equivalent as well as independent research and/or a significant project or paper. <br>*Description:* Equivalent to UNESCO ISCED, Level 8 and United States IPEDS Award Levels 17, 18, and 19. <br>*Usage note:* Use the name property to capture local variations on what this class covers. |
| 37 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:ProfessionalDoctorate`](https://credreg.net/ctdl/terms/ProfessionalDoctorate) | Professional Doctorate | stable | Doctoral degree conferred upon completion of a program providing the knowledge and skills for the recognition, credential, or license required for professional practice. <br>*Description:* Equivalent to UNESCO ISCED, Level 8 and United States IPEDS Award Level 18. <br>*Usage note:* Use the name property to capture local variations on what this class covers. |
| 38 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:ResearchDoctorate`](https://credreg.net/ctdl/terms/ResearchDoctorate) | Research Doctorate | stable | Doctoral degree conferred for advanced work beyond the master level, including the preparation and defense of a thesis or dissertation based on original research, or the planning and execution of an original project demonstrating substantial artistic or scholarly achievement. <br>*Description:* Equivalent to UNESCO ISCED, Level 8 and United States IPEDS Award Level 17. <br>*Usage note:* Use the name property to capture local variations on what this class covers. |
| 39 | &nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:MasterDegree`](https://credreg.net/ctdl/terms/MasterDegree) | Master's Degree | stable | Credential awarded for a graduate level course of study where course work and activities advance skills beyond those of the bachelor's degree or its equivalent. <br>*Description:* Equivalent to an award at UNESCO ISCED 2011, Level 7, and United States IPEDS Award Level 7. |
| 40 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:MasterOfArtsDegree`](https://credreg.net/ctdl/terms/MasterOfArtsDegree) | Master of Arts Degree | unstable | Credential awarded for a graduate level course of study where course work and activities advance skills beyond those of the bachelor's degree or its equivalent, with an emphasis in the liberal arts and sciences such as the humanities and social science fields. <br>*Description:* Equivalent to an award at UNESCO ISCED 2011, Level 7, and United States IPEDS Award Level 7. <br>*Usage note:* Use the name property to capture local variations on what this class covers. |
| 41 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:MasterOfScienceDegree`](https://credreg.net/ctdl/terms/MasterOfScienceDegree) | Master of Science Degree | unstable | Credential awarded for a graduate level course of study where course work and activities advance skills beyond those of the bachelor's degree or its equivalent, with an emphasis in scientific and technical fields and professional fields of study. <br>*Description:* Equivalent to an award at UNESCO ISCED 2011, Level 7, and United States IPEDS Award Level 7. <br>*Usage note:* Use the name property to capture local variations on what this class covers. |
| 42 | &nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:SpecialistDegree`](https://credreg.net/ctdl/terms/SpecialistDegree) | Specialist Degree | unstable | Credential awarded for a graduate level course of study where course work and activities advance skills beyond those of the master’s degree and less than a doctoral degree and provide specific preparation for advanced careers in a specialist field. <br>*Description:* Equivalent to UNESCO ISCED, Level 8, and United States IPEDS Award Level 8. <br>*Usage note:* Use the name property to capture local variations on what this class covers. |
| 43 | [`ceterms:Diploma`](https://credreg.net/ctdl/terms/Diploma) | Diploma | stable | Credential awarded by educational institutions for successful completion of a course of study or its equivalent. |
| 44 | &nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:GeneralEducationDevelopment`](https://credreg.net/ctdl/terms/GeneralEducationDevelopment) | General Education Development (GED) | stable | Credential awarded by examination that demonstrates that an individual has acquired secondary school-level academic skills. <br>*Description:* Equivalent to a secondary school diploma, based on passing a state- or province-selected examination such as GED, HiSET, or TASC; or to an award at UNESCO ISCED 2011 Levels 2 or 3. |
| 45 | &nbsp;&nbsp;&nbsp;&nbsp;└ [`ceterms:SecondarySchoolDiploma`](https://credreg.net/ctdl/terms/SecondarySchoolDiploma) | Secondary School Diploma | stable | Diploma awarded by secondary education institutions for successful completion of a secondary school program of study. <br>*Description:* Equivalent to an award at UNESCO ISCED 2011 Levels 2 or 3. |
| 46 | [`ceterms:License`](https://credreg.net/ctdl/terms/License) | License | stable | Credential awarded by a government agency or other authorized organization that constitutes legal authority to do a specific job and/or utilize a specific item, system or infrastructure and are typically earned through some combination of degree or certificate attainment, certifications, assessments, work experience, and/or fees, and are time-limited and must be renewed periodically. |
| 47 | [`ceterms:MicroCredential`](https://credreg.net/ctdl/terms/MicroCredential) | Micro-Credential | stable | Credential that addresses a subset of field-specific knowledge, skills, or competencies; often developmental with relationships to other micro-credentials and field credentials. |
| 48 | [`ceterms:QualityAssuranceCredential`](https://credreg.net/ctdl/terms/QualityAssuranceCredential) | Quality Assurance Credential | stable | Credential assuring that an organization, program, or awarded credential meets prescribed requirements and may include development and administration of qualifying examinations. |

### Diff against Jared's 46-value "Credential Type" list

Jared's list has 46 values. It is the CTDL list minus 2 classes, and some names are spelled differently.

**CTDL classes Jared left out (2):**

| Class | Definition | Likely reason |
|---|---|---|
| `ceterms:Degree` | "Academic credential conferred upon completion of a program or course of study, typically over multiple years at a college or university." | It is the parent class. But CTDL says to use it when no subclass fits (`handbook.txt:139`). Without it, there is no fallback for a degree whose level is unclear. |
| `ceterms:QualityAssuranceCredential` | "Credential assuring that an organization, program, or awarded credential meets prescribed requirements and may include development and administration of qualifying examinations." | This is for accreditation-style credentials, not awards to students, so it is out of scope for catalogs. |

**Values whose name differs from the CTDL label (7 values, all resolvable):**

| Jared's value | CTDL class | CTDL `rdfs:label` | Note |
|---|---|---|---|
| Higher EducationLevel 1 Certificate | `ceterms:HigherEducationLevel1Certificate` | Higher Education Level 1 Certificate | missing space |
| Higher EducationLevel 2 Certificate | `ceterms:HigherEducationLevel2Certificate` | Higher Education Level 2 Certificate | missing space |
| PreApprenticeship Certificate | `ceterms:PreApprenticeshipCertificate` | Pre-Apprenticeship Certificate | hyphen |
| Apprenticeship Certificate | `ceterms:ApprenticeshipCertificate` | **Apprentice** Certificate | Jared's value matches the URI, not the label |
| Associate's Degree | `ceterms:AssociateDegree` | Associate Degree | |
| Professional Doctorate Degree | `ceterms:ProfessionalDoctorate` | Professional Doctorate | extra "Degree" |
| Research Doctorate Degree | `ceterms:ResearchDoctorate` | Research Doctorate | extra "Degree" |

**"Master Trade Certificate" is correct as a label.** It is the `rdfs:label` of `ceterms:MasterCertificate`
("Credential awarded at the Master level for demonstration of the highest level of skills and performance in industry
trades and professions."). The URI and the label differ in CTDL itself. Do not confuse it with Master's Degree
(`ceterms:MasterDegree`). A tool that stores the label must map "Master Trade Certificate" to
`ceterms:MasterCertificate`.

The other 39 values match a CTDL label exactly, apart from trailing spaces in the sheet cell (for example
`"Certificate "`). Every one of the 46 maps to exactly one CTDL class.

---

## 2. Are minors, concentrations, emphases, tracks or specializations Credentials?

**Answer: no. CTDL has no Credential subclass for any of them.** It models majors, minors and concentrations as
**properties of a Degree**, and it models a concentration's requirements as alternative conditions inside the
degree. CTDL says nothing at all about "emphasis" or "track" as program structures.

Searching the schema labels, definitions, descriptions and usage notes, and the handbook, for "minor",
"concentration", "emphasis", "major", "specialization" and "track" finds:

**Three Degree-only properties** (`ctdl-schema.json`; their `schema:domainIncludes` lists only `ceterms:Degree` and
its subclasses, never `ceterms:Credential`):

| Property | Definition (quoted) | Range |
|---|---|---|
| [`ceterms:degreeMajor`](https://credreg.net/ctdl/terms/degreeMajor) | "Primary field of study of a degree-seeking student." | `ceterms:CredentialAlignmentObject` |
| [`ceterms:degreeMinor`](https://credreg.net/ctdl/terms/degreeMinor) | "Optional, secondary field of study of a degree-seeking student." | `ceterms:CredentialAlignmentObject` |
| [`ceterms:degreeConcentration`](https://credreg.net/ctdl/terms/degreeConcentration) | "Focused plan of study within a college or university degree such as a concentration in Aerospace Engineering within an Engineering degree." | `ceterms:CredentialAlignmentObject` |

All three have the same usage note: "Where possible, values should be taken from published frameworks defining
degree majors, minors, and concentrations such as the U.S. National Center for Education Statistics' (NCES)
Classification of Instructional Programs (CIP)."

So a minor is described as "secondary field of study of a degree-seeking student", attached to a degree, with its
value an alignment object (a label, or ideally a CIP code). It is not a resource with its own CTID.

**The handbook's "Degree with Concentrations" pattern** (`handbook.txt:1227-1230`):

> "Degrees frequently provide more than one prescribed path to earning the degree. These options, while variously
> named, are referred to in CTDL as concentrations. The following figure illustrates a Bachelor of Science in Data
> Science that provides a choice of concentrations, one in Business Analytics the other in Geographic Information
> Systems (GUS). The common set of courses that all students take is represented in the Condition Profile by a single
> Learning Opportunity Profile (in reality there may be several of these). The optional courses for each concentration
> are shown as alternativeConditions, each with an array of learning opportunities."

"These options, while variously named, are referred to in CTDL as concentrations" is the closest CTDL comes to
emphasis, track or option. Read literally, an emphasis or track that is a prescribed path within one degree is a
concentration: one Degree record, with `degreeConcentration` and/or alternative `ConditionProfile`s, not a separate
Credential.

**"Specialization"** appears only as `ceterms:hasSpecialization` / `ceterms:isSpecializationOf`, which relate
occupations and industries ("More specialized profession, trade, career field, or industry that is encompassed by the
one being described."). They are not about academic programs (`handbook.txt:458, 465-466`).

**"Emphasis"** appears only inside degree definitions ("with an emphasis in the liberal arts and sciences..."), where
it describes what separates a BA from a BS. **"Track"** does not appear at all.

**LearningProgram.** [`ceterms:LearningProgram`](https://credreg.net/ctdl/terms/LearningProgram) is "Set of
learning opportunities that leads to an outcome, usually a credential like a degree or certificate." The handbook
adds that "a Learning Program is a learning opportunity that comprises several other learning opportunities
(typically courses, maybe work placements and other opportunities)" (`handbook.txt:392-398`). CTDL nowhere says
"publish a minor as a LearningProgram", but a minor that awards nothing on its own (it appears only on the transcript
of a degree) fits the LearningProgram definition better than any Credential definition. That is an inference, not a
CTDL rule. Section 6 in [registry.md](registry.md) shows what publishers actually do.

**Implication for Studio:** "Minor in X", "Concentration in Y", "Emphasis in Z" and "Track" entries in a catalog are
not Credential candidates under CTDL. They are either a `degreeMinor`/`degreeConcentration` value on a degree, or a
LearningProgram. A stand-alone certificate that happens to be named "...Specialization" is still a Certificate.

**Registry practice differs for concentrations.** Many publishers put out one Degree record per degree +
concentration (for example "MBA--Finance Concentration", `MasterDegree`), rather than one degree with alternative
conditions. Stand-alone minors are almost never published as Credentials. Details in [registry.md](registry.md)
section 6c.

---

## 3. California community college awards

California community colleges award several kinds of certificates and transfer degrees. CTDL has no
California-specific class. The handbook says to use the class whose definition fits, and to fall back to a parent
class when none does (`handbook.txt:139, 216`).

The `AcademicCertificate` subclasses are keyed to IPEDS award levels by length, which is what decides the most
specific class:

| CTDL class | Length in its definition (quoted from `dct:description`) |
|---|---|
| `BasicTechnicalCertificate` | "less than 300 clock hours, or less than 9 semester or trimester credit hours, or less than 13 quarter credit hours" (IPEDS 1a) |
| `TechnicalLevel1Certificate` | "300-899 clock hours, or 9-29 semester or trimester credit hours, or 13-44 quarter credit hours" (IPEDS 1b) |
| `TechnicalLevel2Certificate` | "at least 30 but less than 60 semester or trimester credit hours, or at least 45 but less than 90 quarter credit hours" (IPEDS 2) |
| `TechnicalLevel3Certificate` | "60 or more semester or trimester credit hours, or 90 or more quarter credit hours" (IPEDS 4) |
| `GeneralEducationLevel1Certificate` / `Level2` | Same hour bands as Technical Level 1 / 2, but "general education courses that cover a broad range of foundational academic skills" |

The Technical classes also require that the program be "demonstrating competencies within a specific subject area or
an occupational area". The usage note on `GeneralEducationLevel1Certificate` says: "If the competencies are related
to a specific subject area or occupational area use the Technical Level 1 or use a Higher Education Certificate."

**A plain `ceterms:Certificate` is usable as a blanket class.** Its definition covers everything a community college
certificate can be: "Credential which designates participation in, completion of, or demonstration of requisite
knowledge and skills for a formal academic or training program, an occupation, or non-formal learning." It is
`vs:stable` and in the policy's list of allowed types. `ceterms:AcademicCertificate` is a narrower fallback for
for-credit, formal-program certificates: "Credential awarded for successful completion of a formal education program
... Formal education programs include academic, career, technical programs with defined completion requirements and
often require approvals by provincial or federal government."

| Award | Most specific defensible class | Fallback | Reasoning |
|---|---|---|---|
| Certificate of Achievement (credit, state-approved) | `TechnicalLevel1Certificate` (9-29 semester units) or `TechnicalLevel2Certificate` (30-59 units) for an occupational program; `GeneralEducationLevel1Certificate` for a general-education certificate (for example CSU GE / IGETC certificates of achievement) | `AcademicCertificate`, then `Certificate` | The class depends on the unit count, which the catalog usually prints. Without units, AcademicCertificate is the honest choice. |
| Certificate of Accomplishment (credit, usually locally approved and shorter) | `BasicTechnicalCertificate` if under 9 semester units, else `TechnicalLevel1Certificate` | `AcademicCertificate`, then `Certificate` | The same unit bands apply. |
| Certificate of Competency (noncredit) | `Certificate`, with `isNonCredit` = true | `Certificate` | The Technical and General Education classes are defined as postsecondary "formal education program" awards with credit-hour bands, and they do not list `isNonCredit` in their domain (section 5). `ProficiencyCertificate` ("after assessment of skills ... without regard for how the skills were learned") does not fit a course sequence. `CertificateOfCompletion` is arguable. |
| Certificate of Completion (noncredit) | `CertificateOfCompletion`, with `isNonCredit` = true | `Certificate` | The definition matches the name: "Credential that acknowledges completion of an assignment, training or other activity." |
| Other noncredit certificates | `CertificateOfCompletion` or `Certificate`, with `isNonCredit` = true | `Certificate` | `isNonCredit` exists for exactly this: "Resource carries or confers no official academic credit according to the provider of the resource." |
| Associate in Arts for Transfer (AA-T) | `AssociateOfArtsDegree` | `AssociateDegree` | Fits the definition: "...first two years of full-time postsecondary school education with an emphasis in the liberal arts and sciences..." Usage note: "Use the name property to capture local variations on what this class covers." |
| Associate in Science for Transfer (AS-T) | `AssociateOfScienceDegree` | `AssociateDegree` | Same reasoning, "with an emphasis in scientific and technical fields". |

The California descriptions of each award (credit or noncredit, state- or locally-approved) are general knowledge of
California's system, not CTDL text. Check them against the catalog page before relying on them. Section 6 in
[registry.md](registry.md) shows that Registry publishers mostly use the plain `ceterms:Certificate` for California
Certificates of Achievement.

---

## 4. Other award forms in our catalogs

| Award | Most specific class | Reasoning |
|---|---|---|
| Graduate Certificate | `PostBaccalaureateCertificate` | "Credential award that requires completion of an organized program of study at a level beyond that of a bachelor's degree, which is designed for persons who have completed a baccalaureate degree but does not meet the requirements of a master's degree." Use `PostMasterCertificate` when admission requires a master's (for example post-master's nurse practitioner certificates). UArk and UALR publish their graduate certificates as PostBaccalaureate ([registry.md](registry.md)). |
| Undergraduate Certificate | `TechnicalLevel1Certificate` / `TechnicalLevel2Certificate` / `BasicTechnicalCertificate`, chosen by credit hours (table in section 3) | The fallback is `AcademicCertificate`. UALR uses all three; UArk uses Technical Level 1/2. |
| B.B.A. | `BachelorDegree` | It is neither a BA nor a BS. This is exactly the handbook's Bachelor of Architecture case (`handbook.txt:216`). |
| B.S.M.E. | `BachelorOfScienceDegree` | A Bachelor of Science "with an emphasis in scientific and technical fields". The field (Mechanical Engineering) belongs in `name` / `degreeMajor`. |
| M.Acc. | `MasterDegree` | It is neither an MA nor an MS. UArk publishes its accounting master's degrees ("Accounting", "Professional Accounting") as `MasterDegree`. |
| Accelerated Graduate Degree (combined bachelor's + master's track) | Not a class of its own. It is **two credentials**: the bachelor's (for example `BachelorOfScienceDegree`) and the master's (for example `MasterOfScienceDegree`). | CTDL has no combined-degree class. Its nearest pattern is "Dependent Dual Degrees": "Dual degrees are described in CTDL as two separate degrees and mutually related through an instance of ConditionProfile" (`handbook.txt:1235-1236`). The accelerated path itself (shared credits) is a relationship or a LearningProgram, not a Credential. |
| Regents Bachelor of Arts (WV) | `BachelorOfArtsDegree` | It is a Bachelor of Arts by name. The class usage note says: "Use the name property to capture local variations on what this class covers." If a reviewer judges it a general-studies degree rather than a liberal-arts BA, the fallback is `BachelorDegree`. |
| Ph.D. | `ResearchDoctorate` | "Doctoral degree conferred for advanced work beyond the master level, including the preparation and defense of a thesis or dissertation based on original research..." (IPEDS 17) |
| J.D. | `ProfessionalDoctorate` | "Doctoral degree conferred upon completion of a program providing the knowledge and skills for the recognition, credential, or license required for professional practice." (IPEDS 18). UArk and UALR publish "Law" as `ProfessionalDoctorate`. |
| Ed.S. | `SpecialistDegree` | "Credential awarded for a graduate level course of study where course work and activities advance skills beyond those of the master's degree and less than a doctoral degree and provide specific preparation for advanced careers in a specialist field." UArk publishes its Ed.S. programs (Educational Leadership, Curriculum & Instruction) as `SpecialistDegree`. |

Note also: an Ed.D. that is neither clearly research nor professional practice is published by UArk and UALR as the
parent `DoctoralDegree`. That is the CTDL fallback in action.

---

## 5. Subclass-specific properties and minimum data requirements

### Properties whose domain is a subclass, not `ceterms:Credential`

`ceterms:Credential` is in the domain of 112 properties (`meta:domainFor`). All 48 subclasses have those 112.
Six properties are listed only on some subclasses (computed by comparing each class's `meta:domainFor` with
Credential's, and checked against each property's `schema:domainIncludes`):

| Property | Definition (quoted) | Domain (subclasses only) |
|---|---|---|
| `ceterms:degreeMajor` | "Primary field of study of a degree-seeking student." | `Degree`, `AssociateDegree` (+ its 4 subclasses), `BachelorDegree` (+ BA, BS), `MasterDegree` (+ MA, MS), `DoctoralDegree`: 13 classes |
| `ceterms:degreeMinor` | "Optional, secondary field of study of a degree-seeking student." | same 13 |
| `ceterms:degreeConcentration` | "Focused plan of study within a college or university degree..." | same 13 |
| `ceterms:isNonCredit` | "Resource carries or confers no official academic credit according to the provider of the resource." | `Certificate`, `AcademicCertificate`, `BasicTechnicalCertificate`, `SecondaryEducationCertificate`, `CertificateOfCompletion`, `CertificateOfParticipation`, `ProfessionalCertificate`, `ProficiencyCertificate`, `WorkBasedLearningCertificate` and its 4 subclasses, `Badge`, `DigitalBadge`, `OpenBadge`, `Certification`, `License`, `Diploma`, `MicroCredential` (22 classes) |
| `ceterms:isRegisteredApprenticeship` | "The resource is registered with a governmental agency or other authorized organization because it has been vetted, approved and validated to meet specific criteria." | `WorkBasedLearningCertificate`, `ApprenticeshipCertificate`, `JourneymanCertificate`, `MasterCertificate`, `PreApprenticeshipCertificate` |
| `ceterms:registeredBy` | "Agent with which the resource is registered because it has been vetted, approved and validated to meet specific criteria." | `ApprenticeshipCertificate`, `JourneymanCertificate`, `MasterCertificate`, `PreApprenticeshipCertificate` |

Two quirks in the listing:

- `ProfessionalDoctorate`, `ResearchDoctorate` and `SpecialistDegree` are **not** listed in the domain of
  `degreeMajor`/`Minor`/`Concentration`, even though the first two are subclasses of `DoctoralDegree`. The handbook
  says the hierarchy is taxonomic ("Anything described as an Associate Degree or a Bachelor's Degree is also a Degree
  and a Credential", `handbook.txt:138`), and the Registry does use `degreeMajor` on ProfessionalDoctorate records
  (UArk "Law", `ce-8b409b3e-ab8e-4643-a450-5a4c85ec6f21`). Treat the gap as a listing omission.
- `isNonCredit` is **not** listed for the length-banded AcademicCertificate subclasses (General Education 1/2, Higher
  Education 1/2, Technical 1/2/3, Post-Baccalaureate, Post-Master), or for the Degree family, GED, Secondary School
  Diploma and Quality Assurance Credential. This matches their definitions, which describe credit-bearing formal
  programs. In practice it means a noncredit certificate should not be given a Technical Level class.

**So for extraction:** every subclass shares the same 112 Credential properties. The only subclass-specific fields
that matter for college catalogs are `degreeMajor` / `degreeMinor` / `degreeConcentration` (Degrees only) and
`isNonCredit` (Certificates and similar, not Degrees). The apprenticeship pair is irrelevant to catalogs.

### Minimum Data Policy for credentials

Source: `minimum-data-policy.txt:1416-1513` (https://credreg.net/registry/policy, "Last Updated on 2/3/2025"). There
is **one** "Credential" section, and it applies to every subclass. There are no per-subclass required properties.

Required: "These terms must be included to publish to the registry. If you do not include information for these
descriptors, you will get an error."

| Required data | CTDL term(s) | Policy wording |
|---|---|---|
| Name | `ceterms:name` | "Name or title of the resource." |
| Description | `ceterms:description` | "Statement, characterization or account of the entity." |
| Credential Status Type | `ceterms:credentialStatusType` | "Type of official status of the credential; select from an enumeration of such types." |
| Subject Webpage | `ceterms:subjectWebpage` | "Webpage that describes this entity." |
| CTID | `ceterms:ctid` | (identifier) |
| In Language | `ceterms:inLanguage` | "The primary language or languages of the entity, even if it makes use of other languages." |
| Owned or Offered By | `ceterms:ownedBy` **or** `ceterms:offeredBy` | "The organization that owns and/or offers the credential." |
| Credential Type | one of 49 class URIs | "The type of credential being described, including, but not limited to, certificate, certification, degree, and badge." The list is the 48 subclasses **plus `ceterms:Credential` itself**, which contradicts the handbook's "should not be used by itself" (`handbook.txt:213`). |

So: **subjectWebpage is required, credentialStatusType is required, and ownedBy is required only in the sense that
one of ownedBy or offeredBy must be present.** The requirements are the same for every subclass.

Recommended Benchmark properties are where subclasses differ, and only slightly (`minimum-data-policy.txt:1514-1709`).
The policy text still says "of the 31 subclasses of Credential", a count left over from before the 2023-2024
additions:

| Recommended for | Properties |
|---|---|
| `Badge`, `DigitalBadge`, `OpenBadge` | `image` |
| `Certification`, `License` | `renewal`, `renewedBy`, `renewalFrequency`, `revocation`, `revokedBy`, `commonConditions`, `revocationProcess`, `maintenanceProcess` |
| 13 classes (Certification, License, Certificate, Degree, Associate/Bachelor/Master/Doctoral Degree, Professional/Research Doctorate, Apprenticeship/Journeyman/Master Certificate) | `financialAssistance` |
| All credentials | keyword, jurisdiction, audienceLevelType, dateEffective, estimatedCost, estimatedDuration, industryType, occupationType, requires, aggregateData, recommends, the advanced-standing / preparation / required-for relations, hasPart, isPartOf, corequisite, subject, the four QA relations, availableAt / availabilityListing / availableOnlineAt |

`degreeMajor`, `degreeMinor`, `degreeConcentration`, `isNonCredit`, `isRegisteredApprenticeship` and `registeredBy`
are all **Optional** in the policy (Optional block from `minimum-data-policy.txt:1710`; for example `degreeMajor` at
line 1813, `isNonCredit` at 1893, `registeredBy` at 2008). The Optional block also has conditional rows: `image` is
optional for the 28 classes where it is not recommended, and `financialAssistance` for 18 (lines 2081, 2088).

### Bottom line for the shared-rules question

From the CTDL side, the subclasses can share one set of extraction rules. They share one definition of required
data, and all but six properties. The subclass is a single classification decision (the "Credential Type" value).
Two small conditional fields follow from it:

- `degreeMajor` / `degreeMinor` / `degreeConcentration`, which apply only when the type is in the Degree family.
- `isNonCredit`, which applies only to Certificates and similar, never to Degrees.

The hard part is not the properties. It is choosing the class. Certificate subtypes need the credit hours, and
minors and concentrations must be kept out of the Credential list.
