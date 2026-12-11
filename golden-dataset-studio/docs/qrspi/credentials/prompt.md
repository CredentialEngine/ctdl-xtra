# Original prompt (Eric, 2026-12-07, voice)

> Alright. I want to start another QRSPI process for beginning to extract credential. One of the big things that
> makes credential different from course and learning program that we've done so far is course didn't really have any
> sibling subtypes of learning opportunity profile, but credential as a superclass has many, has like over 20
> different subclass types. You've got badge, master's degree, bachelor's of science, and license, and several other
> things. So if we have in the master dropdown at the top of the page, if we were to do what we've been doing so far,
> that would mean that we have one drop down area per type. But that in my opinion, would be super tedious and
> annoying for the user. It may be that we have to do that, if these different credential types are just so different
> that they have to use fundamentally different rules, like rule sets, and the rulesets can't be merged. Then if
> that's true, then maybe there's no other way. We have to have our own band/loop for the process of labeling,
> extracting, scoring, and then even eventually training a different ML model for each of these. But that's obviously
> very complex. It's complex to have a whole extra band of human involvement per subtype. It would be better if a lot
> of these subtypes could be similar enough that improving labeling or locating or extracting or ML on any one of the
> credential types can also translate over to the other credential types. So two different approaches: one band per
> subtype, which is the worst case scenario, and one band for all the types, which is the best case scenario, and
> maybe something in between, which would be a band for a few subtypes.
>
> So we're gonna need to do some exploration here. You only need to look at CTDL to know what the different subtypes
> are, what properties they have, and you're going to need to attempt to locate all of those things on all six of the
> catalogs we have so far. The reason is that maybe some catalogs have credential types that other catalogs don't,
> like maybe there's a badge in WVU but not in AVC. To maximize our likelihood of getting as many different subtypes as
> possible in this first exploration, look exhaustively at every single catalog that we have so far. From there, do an
> analysis and figure out how different or how similar these credential types really are, then try to build a set of
> rules and extract them, and audit yourself at multiple points to make sure these are actually correct.
>
> Use these research findings to inform mock-ups: if it's the worst case scenario, the dropdown at the very top that
> shows Course would show one entry per subtype. If it's the best case scenario, we'd only see one thing called
> Credential. Make a recommendation of whether it's the former, the latter, or something in between, and base that
> recommendation on a couple of data visualizations.
>
> First, start the QRSPI process. We're going to spend a lot of time in Q and R. For Q, generate a set of questions
> you want to make sure you answer in the research phase, and surface the questions that need my input, that only I
> can answer.
