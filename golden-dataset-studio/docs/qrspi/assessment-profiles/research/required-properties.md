# Which Assessment Profile properties are required

Researched 2026-12-11.

## The answer: the CTDL schema's own profile

`CredentialEngine/Schema-Development`, `src/Profiles/ceterms_AssessmentProfile.json`, sorts every property of the class into `required`, `recommendedbenchmark` or `optional`. Its `propertySets` mark two
"one of" groups as `constraintType:RequiresProperty`: location, and Owned or Offered By.

For the sheet's seven Phase 1 properties:

| Property | Schema profile | Multivalue |
|---|---|---|
| Name `ceterms:name` | **required** | no |
| Description `ceterms:description` | **required** | no |
| Subject Webpage `ceterms:subjectWebpage` | **required** | no |
| Life Cycle Status Type `ceterms:lifeCycleStatusType` | **required** | no |
| Language `ceterms:inLanguage` | **required** | yes |
| External Identifier `ceterms:identifier` | optional | yes |
| In Catalog `ceterms:inCatalog` | optional | yes |

The profile also requires three properties that aren't on the sheet's tab: `ceterms:ctid`, one of
`availableAt` / `availableOnlineAt` / `availabilityListing`, and one of `ownedBy` / `offeredBy`.

The Studio still treats External Identifier as required. That isn't because CTDL requires it: it is every class's
record key, the resource ID in golden data (issue #368).

The sections below are the two secondary sources read first. They agree with the profile except on location.

## The class

`CredentialEngine/Schema-Development`, `src/Schema/ctdl/Split/classes/ceterms_AssessmentProfile.jsonld`:

- **Label:** Assessment Profile
- **Definition:** "Entity that describes the key characteristics of an assessment for a credential."
- **Usage note:** "The ceterms:AssessmentProfile is intended for use in describing stand-alone assessments.
  Assessments that are a part of a learning opportunity associated with a credential should be described as part the
  ceterms:LearningOpportunityProfile for that learning opportunity."

## Registry Minimum Data Policy, §4.1.1 Required

<https://credreg.net/registry/policy>, "Last Updated on 2/3/2025". Read in a browser, because the site answers curl
with a Cloudflare 403. The policy says: "These terms must be included to publish to the registry."

| Policy label | Property | Policy status | In the sheet's tab? |
|---|---|---|---|
| Name | `ceterms:name` | Current | yes |
| Description | `ceterms:description` | Current | yes |
| Subject Webpage | `ceterms:subjectWebpage` | Current | yes |
| CTID | `ceterms:ctid` | Current | no (minted at publishing) |
| In Language | `ceterms:inLanguage` | Current | yes |
| Life Cycle Status Type | `ceterms:lifeCycleStatusType` | **Pending** | yes |
| Online or Physical Location (one of) | `ceterms:availableAt` / `availableOnlineAt` / `availabilityListing` | Current | no |
| Owned or Offered By (one of) | `ceterms:ownedBy` / `ceterms:offeredBy` | Current | no |

§4.1.2 lists the recommended (benchmark) properties. Among them are `assessmentMethodType`, `deliveryType`,
`assesses`, `estimatedCost` and `estimatedDuration`. None of them is on the sheet's tab.

## Registry Assistant API

`CredentialEngine/Registry_Assistant`, `src/RA.Models/Input/AssessmentRequest.cs` (commit ac82f7a, 2026-11-18):

- **Marked required:** Name, Description ("REQUIRED and must be a minimum of 15 characters"), CTID and
  LifeCycleStatusType (default `lifeCycle:Active`).
- **In the required region but without the tag:** SubjectWebpage and InLanguage.
- **At least one of:** OwnedBy or OfferedBy.
- **Location:** a comment reads `// 23-11-13 - there is no longer a requirement to have at least one of the
  following` (AvailableOnlineAt, AvailabilityListing, AvailableAt). The policy page, last updated in 2025, still
  lists location as required. The published DP-800 record (below) has no location, which suggests the API's looser
  rule is the one enforced.

## The Microsoft record already in the Registry

It came up through the Credential Finder search (SearchType `assessment`). That search found 173 Microsoft
assessments and 439 that match "Exam DP". The record is
<https://credentialengineregistry.org/resources/ce-e7185207-16c8-4383-8749-47f4417d8cfd>. It is the sheet's own
sample, DP-800. Trimmed:

```json
{
  "@type": "ceterms:AssessmentProfile",
  "ceterms:ctid": "ce-e7185207-16c8-4383-8749-47f4417d8cfd",
  "ceterms:name": {"en-US": "DP-800: Microsoft Certified: SQL AI Developer Associate"},
  "ceterms:description": {"en-US": "As a candidate for this Microsoft Certification, you should have subject matter expertise in designing and developing AI-enabled database solutions across Microsoft SQL platforms, …"},
  "ceterms:subjectWebpage": "https://learn.microsoft.com/en-us/credentials/certifications/developing-ai-enabled-database-solutions/?practice-assessment-type=certification",
  "ceterms:inLanguage": ["en"],
  "ceterms:ownedBy": ["https://credentialengineregistry.org/resources/ce-8f1a526b-3e18-4a4e-829f-05b85197772c"],
  "ceterms:lifeCycleStatusType": {"ceterms:targetNode": "lifeCycle:Active", "ceterms:targetNodeName": {"en-US": "Active"}},
  "ceterms:assessmentMethodType": [{"ceterms:targetNode": "assessMethod:Exam", "ceterms:targetNodeName": {"en-US": "Exam"}}]
}
```

`ownedBy` resolves to the CredentialOrganization "Microsoft". The record has no `ceterms:identifier`: the exam code
is part of the name ("DP-800: …"). The sheet's sample instead puts DP-800 in External Identifier and leaves it out of
the Name.

## What the live page prints

This is the sample's Subject Webpage, fetched on 2026-12-11. It is a **certification** page, not an exam page.

- **Title:** "Microsoft Certified: SQL AI Developer Associate - Certifications | Microsoft Learn". The `<html>` tag
  has `lang="en-us"`.
- **Two descriptions:**
  - The hero summary: "As a candidate for this certification, you should be adept at building AI‑enabled database
    solutions…"
  - The Overview paragraph: "As a candidate for this Microsoft Certification, you should have subject matter
    expertise…". The sheet and the Registry both use this one.
- **"At a glance":** Level Intermediate, Product Azure, Role Developer, Subject Data management, Last Updated
  10/19/2026.
- **DP-800** appears twice in the HTML, in the "Take the exam" section.
