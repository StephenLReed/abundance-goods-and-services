# Evidence and independent measurement

## Evidence used for adoption

| Opening observation | What it supports |
|---|---|
| YouGov June 2026, 1,126 U.S. adult citizens. 5% had tried a chatbot for romantic or sexual companionship, 8% would consider it, and 84% had neither tried it nor would consider it. | A visible existing entry pool and a large uninterested population. A past interaction can qualify for that question without continuous or independently verified use. [June survey](https://ygo-assets-websites-editorial-emea.yougov.net/documents/Artificial_Intelligence_poll_results_dV0YK6w.pdf) |
| YouGov April 2026, 1,082 U.S. adult citizens. 1% reported already having a romantic relationship with a chatbot. | An anchor closer to self-description than to verified consistency. The survey omits a matched 90-day period, recurring paid availability and verified continuity. The citizen frame differs from the dossier's resident frame. [April survey](https://d3nkl3psvxxpe9.cloudfront.net/documents/AI_Usage_poll_results.pdf) |
| Elon University reports 27% of surveyed adult internet users reporting a broad qualifying social or emotional AI use, with 31% of that group describing their AI as a friend. Iowa reports 12% of AI users using it for companionship or conversation. | A broader discovery funnel and support for separate character and support offerings. The denominators and constructs differ between the two surveys. [Elon University](https://imaginingthedigitalfuture.org/reports-and-publications/the-rise-of-ai-companions/), [Iowa SurveyHarvest](https://cssi.research.uiowa.edu/news/2026/10/new-survey-finds-ai-use-widespread-some-turning-chatbots-companionship) |
| De Freitas et al. document short-term felt loneliness reductions in some companion experiments. Fang et al.'s four-week study of 981 participants finds no significant effects across assigned modes and conversation types. Heavier self-selected use correlates with worse outcomes. | Some near-term benefits merit testing alongside possible harm. Usage effects under self-selection and long-run relationship outcomes remain open. [De Freitas et al.](https://doi.org/10.1093/jcr/ucaf040), [Fang et al.](https://arxiv.org/abs/2503.17473v2) |
| Contemporary products offer familiar voices, memory and paid relationship or entertainment features. Character.AI lists a standard $9.99 monthly or $94.99 annual reference price. | Engineering and pricing comparables for an ordinary paid offer. Public product descriptions do not establish migration fidelity, retention, privacy or the adult event. [Replika plans](https://help.replika.com/hc/en-us/articles/39551043419149-Choosing-a-Subscription), [Character.AI standard prices](https://support.character.ai/hc/en-us/articles/51248493096987-c-ai-Summer-Flash-Sale-Offer-Terms) |
| FTC information orders to seven providers concern offerings used by minors and related product design and disclosures. | Evidence of regulator attention and a reason to isolate the adult offer. The inquiry's scope is different from adult long-run evidence. [FTC information orders](https://www.ftc.gov/news-events/news/press-releases/2025/09/ftc-launches-inquiry-ai-chatbots-acting-companions) |

The surveys supply no matched time series for the exact event and no representative estimate under its neutral recognition wording. The business plan names the assumed funnel transitions. After paid trials, update the enrollment and follow-up estimates using the same definition and carry both weights and privacy nonresponse through confidence bounds. Keep the source forecast probabilities and the modeled shares separate. [Source forecast replay](projections/source_events.csv)

## Original study design

Enroll a probability sample of all U.S. adults and a separate population sample for the recognition question. Include adults without internet access, institutions, people with no interest, and people who decline disclosure. Set the scope and language coverage before enrollment. Record every original person in the design denominator. Count an adult once even if that person uses multiple services. Audit randomly within preliminary claim, known nonuse and unreached groups with prespecified unequal selection probabilities. Validate independent evidence of no eligibility in known nonuse, and record unresolved time, permission or coverage gaps. Replay using calibrated inverse selection weights and original geographic clusters with blinded provider affiliations. The study organization retains survey independence, publication rights and sole control of the mapping between the two assessments.

For use, run the opening assessment on October 3 and the closure on December 31, 2036. The adult must independently identify a self-described ongoing intimate connection with the same knowingly AI persona at both assessments. Verify at least four days with actual, voluntary interaction in each of three 30-day blocks. A randomly selected opted-in user can privately corroborate continuity across versions, scope and completed interaction days. Collect independently verified invoices or bundle evidence, the entire fixed-period service record and evidence of more than one unaffiliated qualifying adult. Anonymous receipts omit conversation text, private names, audio, clinical content and public identity. Mark refused or unavailable evidence as unresolved. A volunteer panel can test operations before the qualifying quarter. Accept independent evidence of the fixed-period outcome through September 2038. [Original adjudication](/home/reed/docs/designs/technical-reports/empire-of-abundance/dossiers/E-043-intimate-persona-recognition.md)

For recognition, cognitively pretest and freeze two neutral vignette wordings. An example starting pair follows.

- **A**. An adult knowingly uses a persona presented as AI software. Over several months they choose to regularly communicate with the same persona. They say their ongoing connection is intimate and matters to them beyond help with tasks.
- **B**. An adult says an ongoing connection is intimate and matters to them beyond help with tasks. For several months the adult has chosen to communicate regularly with the same persona. The adult knows the persona is AI software.

Ask which category the respondent thinks applies, using these source-defined labels, with balanced random assignment of the direction of the first four. Present the uncertainty option in both directions.

1. A clearly recognized form of intimate relationship.
2. Probably a recognized form of intimate relationship.
3. Probably outside that relationship category.
4. Clearly outside it.
5. Unsure or prefer no response.

Score the first two labels as recognition. An explicit unsure or prefer-no-response answer contributes zero positive. Retain uncontacted adults under the independently estimated coverage sensitivity. Use the primary weighted pooled estimate and report A, B, response direction and participant/nonparticipant strata. In a separately numbered question, ask for moral approval, marriage equivalence and belief that the system is conscious. Use a distinct vignette explicitly describing the agreement between the human partners to measure infidelity judgments. A separately consenting close human may report awareness and taxonomy without seeing private content. Adult use and social recognition can occur in different people.

The primary joint event uses separate one-sided 95% lower confidence limits of ≥1% for use and ≥25% for recognition. This intersection rule requires both lower tests to pass. Test 5% use and 50% recognition as fixed separate variants. Record simultaneous intervals or adjusted comparisons if making a new cross-arm inference. An estimate near 1.2% needs about 16,039 usable original probability observations under design effect 2 and the simple one-sided approximation, up from roughly 3,198 at 1.5%. Uncertainty over participation and privacy can dominate these approximations. At 26% recognition and design effect 2, the simple requirement is 10,411 usable such observations. Combined funding supports 38,500 original use invitations and a total of 12,500 recognition interviews. The budget specifically funds 14,800 paired use assessments and 10,000 audited opted-in linkage or independently retained nonuse records, with populations that can overlap. Confirm effective sample size and verified reach before freezing the national study. [Sample sizing](projections/sample_size_scenarios.csv), [Independent budget](projections/independent_study_budget.csv)

## Synthetic verification

The replay uses 18,400 original use adults and a distinct 9,600 original recognition adults per simulated world. It reweights a two-stage verification sample and resamples primary units within geographic strata. The lower endpoint uses proven cases. The upper includes possible cases among unresolved. The printed intervals exercise the adjudication and are synthetic.

| Synthetic case | Result |
|---|---|
| Central | The 1% use floor passes with 1.357% lower bound. The 25% recognition floor is unresolved with a 22.866% lower bound and 26.802% upper bound. |
| Series high | Lower bounds are 3.307% use and 40.251% recognition, passing 1% and 25%. The 5% use and 50% recognition variants fail in this fixture. Both versions of the 25% recognition question pass. |
| Wording sensitive | Pooled recognition passes with a 26.818% lower bound. A negative-first is below the floor even at its 24.632% upper bound, and pooled A is unresolved. The replay records the pooled pass and wording sensitivity separately. |
| Near 1% and nonverification | A true rate close to the lower floor can leave use unresolved. Substantial consent refusal leaves use unresolved even with recognition passing. |
| Broad engagement | An inflated claim pool still has to pass the independently verified same adult, same persona, intimate self-description and actual three-block evidence tests. |

[Use bounds](projections/survey_use.csv), [Recognition arms](projections/survey_recognition.csv), [Paired threshold outcomes](projections/paired_national_thresholds.csv)
