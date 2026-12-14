# Original prompt (Seth, 2026-12-11, voice)

> Let's start a QRSPI session. We need to add a new class to the Golden Data Studio. The new class is called
> assessmentProfile. There's a Google sheet that describes the assessment profile. Go out and find it. There is a,
> maybe it's in the same sheet, maybe it's a separate sheet that describes how you would extract an assessment profile
> from a page. That would be what we would consider, I guess, the page rules. We're going to start with just the
> required properties on assessment profile. I'm not exactly sure what they are, but reach out to the CTDL schema and
> you should be able to find the required properties.
>
> […] we wanted to go find the properties in the Google Sheets. And we want to focus on phase one properties. If
> there's any phase two properties, it's fine to show those properties in the records view, but we don't really want
> to go generate a bunch of rules for them yet because that's just wasted effort and we don't know if that's going to
> follow us in bad ways. I personally would like to know an example of an assessment profile. Also, the name of the
> catalog that we're interested in is called Microsoft Learn, which has been crawled allegedly, but I've personally
> never seen it. So I'd like some evidence that that's there. And we need to bring that into the UI as well. There's no
> easy one click way to bring a catalog into the UI at this moment. So that's got to be registered. And as part of
> that, it's always nice when there's an icon that represents the catalog. So go find whatever that is. Go find
> whatever the most appropriate icon or logo would be for Microsoft Learn. That's it.

One passage of the dictation was garbled speech-to-text (mixed English and Arabic with no recoverable meaning) and is
left out above as […].

## Sources read before writing Q

- The sheet "xTRA Benchmarking Classes + Properties" (the one `properties.py` syncs from), tab **Assessment
  Profile**, saved here as [`assessment-profile-properties-2026-12-11.csv`](assessment-profile-properties-2026-12-11.csv).
- CE's Registry Minimum Data Policy, §4.1 Assessment Profile, and the Registry Assistant API's
  `AssessmentRequest.cs`: [`research/required-properties.md`](research/required-properties.md).
- The Microsoft Learn crawl in `xtra-cli-output`: [`research/microsoft-learn-crawl.md`](research/microsoft-learn-crawl.md).
- The Studio: `classes.py` (`CREDENTIAL_REQUIRED`, `COMPETENCY_FRAMEWORK_REQUIRED`), `catalogs.py` (`CATALOGS`,
  `KNOWN`), `crawls.py` and the Add a catalog picker, `web/public/logos/`.
- The Competency and Credential QRSPIs ([`../competencies/`](../competencies/), [`../credentials/`](../credentials/)) for
  the shape of these documents.
