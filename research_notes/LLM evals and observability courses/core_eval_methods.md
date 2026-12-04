# Core methods for evaluating LLM applications, and the statistics behind them (state as of 4 December 2026)

Scope note: research done 4 December 2026 with about 19 search and fetch calls. Primary sources were Hamel Husain's evals FAQ (a long page, read in two parts) and his LLM-judge post, Anthropic's two eval pieces, Evan Miller's error-bars paper, the judgy README, Zheng et al. (MT-Bench), Shankar et al. (EvalGen), Bowyer et al. (CLT position paper), Yao et al. (tau-bench), Eugene Yan's two posts, and OpenAI's eval best-practices page. Formulas marked "standard" are textbook formulas, given so a course author can teach them. Worked numbers marked "(inference)" were computed by the researcher and are not quoted from a source.

## 1. Error analysis: open coding, axial coding, failure taxonomies, how many traces, benevolent dictator

### Takeaway
The practitioner consensus (Husain and Shankar, Yan, Anthropic) is to read real traces before writing any metric. First read about 100 diverse traces and write free-form notes on them (open coding). Then group those notes into a small failure taxonomy (axial coding). Keep reading until no new failure types appear (theoretical saturation). One domain expert, the "benevolent dictator", makes the pass/fail calls.

### Cited Findings
- The error analysis steps in the FAQ are: create a dataset, open coding, axial coding, then iterative refinement. Start with about **100 diverse traces**, annotate **at least the first 30 yourself** before using an agent, and keep going until **theoretical saturation** (no new failure types appear). [Hamel Husain and Shreya Shankar, LLM Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- Re-run error analysis on **at least 100 fresh traces per cycle**, with cycles usually **every 2 to 4 weeks**. Between cycles, review **10 to 20 traces a week**, focusing on outliers. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- Minimum viable setup: "Spend 30 minutes manually reviewing 20-50 LLM outputs" whenever you make a significant change, with one domain expert as the decision maker. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- Time budget: the authors "spent 60-80% of our development time on error analysis and evaluation." [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- Who annotates: usually **one domain expert as a "benevolent dictator"**. Use Cohen's kappa when there are several annotators. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- Critique Shadowing begins by finding the "principal domain expert": one or two people whose judgement defines success. Founders can fill the role but should check their assumptions against real user feedback. [Hamel Husain, Using LLM-as-a-Judge (Critique Shadowing), 29 Oct 2024](https://hamel.dev/blog/posts/llm-judge/)
- Multi-turn traces: at first, annotate **only the first failure**, since later failures often cascade from it. Use "N-1 testing" (replay the first N-1 turns of a real conversation and test the next response), and reproduce each failure with the simplest single-turn case that still fails. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- Agents, **transition failure matrix**: rows are the last successful state and columns are where the first failure happened. In a text-to-SQL example, GenSQL to ExecSQL caused 12 failures and DecideTool to PlanCal caused 2. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- Custom annotation tools let teams "iterate ~10x faster". Off-the-shelf tools suit dozens of distributed annotators who need enterprise access controls. Make traces easier to review by showing intermediate outputs (extracted facts with source links) and progress ("45 of 100 examples reviewed"). [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- Sampling for review: keep some random traces in every batch, and use targeted sampling to find rare failures. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- **Criteria drift** (Shankar et al.): "users need criteria to grade outputs, but grading outputs helps users define criteria." Some criteria depend on the outputs users have actually seen, which challenges the idea that evaluation criteria can be fixed before looking at outputs. EvalGen is a mixed-initiative tool. It proposes candidate assertions (Python functions and LLM grader prompts), asks the user to grade some outputs, and keeps the assertions that best match those grades. [Shankar, Zamfirescu-Pereira, Hartmann, Parameswaran, Arawjo, "Who Validates the Validators?", arXiv 2404.12272, April 2024](https://arxiv.org/abs/2404.12272)
- Anthropic: read transcripts from many trials to tell real agent mistakes from grader bugs. Their example: Opus 4.5 first scored **42% on CORE-Bench**, which rose to **95%** after grading and task bugs were fixed. [Anthropic, Demystifying evals for AI agents, 9 Jan 2026](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- Platforms should standardise "error analysis, sampling, and evaluator validation, not generic metrics." [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)

### Inferences
- A teachable procedure: (1) sample 100 traces, mostly random plus some targeted; (2) write a free-text note on the first failure in each; (3) group the notes into 5 to 10 named failure modes; (4) count each mode with a pivot table; (5) fix the cheap, obvious ones; (6) build evaluators only for the modes that persist. Steps 1 to 3 and 6 are in the FAQ. The pivot-table counting is a common presentation; I did not fetch a page that names it.
- Criteria drift explains why taxonomies are built from data rather than written up front.

### Gaps
- I did not fetch a page with a step-by-step worked open-coding example (for example, column names of an annotation sheet). Husain and Shankar's course materials likely have one but were not read here.
- The number of participants in the EvalGen user study is not on the abstract page.

## 2. Golden sets and eval datasets: sources, synthetic generation, size, representativeness, versioning

### Takeaway
Build eval sets from real production traces and from failures found in error analysis. Fill the gaps with structured synthetic data: list the dimensions, write about 20 tuples by hand, then turn each tuple into a natural query. Start with 20 to 50 tasks and grow past 100. Retire or downgrade items once they always pass.

### Cited Findings
- Synthetic data: define the **dimensions** (for example features, scenarios, personas), **hand-write about 20 tuples**, then generate in two steps (an LLM makes more tuples, then each tuple becomes a natural-language query). Aim for a pool of about **100 traces**. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- In Critique Shadowing, build the dataset across features, scenarios and personas, mixing real interactions with synthetic inputs. Generate until no new failure modes appear. The taxonomy is not universal and should fit the use case. [Hamel Husain, LLM-as-a-Judge](https://hamel.dev/blog/posts/llm-judge/)
- Anthropic: start with **20 to 50 simple tasks** drawn from real failures ("a great start"). Use manual checks you already run and failures users reported in the bug tracker or support queue. A good task is one where **two domain experts would independently reach the same pass/fail verdict**. Write a **reference solution** for every task. A 0% pass rate over many trials usually means a broken task or grader. [Anthropic, Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- **Balanced sets**: test both cases where a behaviour should happen and cases where it should not. Otherwise you get one-sided optimisation, such as an agent that searches for almost everything. [Anthropic, Demystifying evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- A repeatable eval set often grows to **100 or more examples**. Code-based evals need Pass and Fail examples for every condition. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- Eugene Yan: aim for **at least 50 to 100 fail cases in a dataset of 200+ samples**. Prefer organic failures (from production or from smaller models) to synthetic defects, which often do not match real errors. Active learning can help find likely failures. [Eugene Yan, Product Evals in Three Simple Steps, 23 Nov 2025](https://eugeneyan.com/writing/product-evals/)
- OpenAI: mix production data, expert-written cases, historical logs and synthetic examples, covering typical, edge and adversarial cases. Edge cases to cover include multilingual input, other formats (JSON, XML, CSV), multiple intents, typos, very short requests, long conversations, ambiguous tool outputs, circular agent handoffs, jailbreaks, and conflicts between user and system prompts. Log everything during development so you can mine the logs for cases. [OpenAI, Evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices)
- Hamel's Rechat example: an LLM wrote 50 instructions a real-estate agent might give to create contacts, each paired with a follow-up lookup. The test checks the CRM returns exactly one result. Rechat had "hundreds" of assertion tests, updated as new failures appeared. [Hamel Husain, Your AI Product Needs Evals, 29 Mar 2024](https://hamel.dev/blog/posts/evals/)
- Abstention: use a roughly balanced set of answerable and unanswerable questions, scored pass/fail. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- RAG: make synthetic queries by extracting facts from documents and generating questions they answer. Evaluate retrieval with Recall@k, Precision@k and MRR. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- Staleness: if everything keeps passing, run the eval less often or retire it. Phase out expensive LLM-judge evals more aggressively than cheap ones. Add representative production failures to the CI dataset. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- **Saturation**: SWE-bench Verified went from about 30% to above 80% within a year. A saturated eval makes big capability gains look like small score changes. Capability evals that reach high pass rates can "graduate" into regression suites. [Anthropic, Demystifying evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)

### Inferences
- Size guidance fits together as follows: 20 to 50 tasks to start (Anthropic, Hamel), about 100 for a working set (Hamel), and 200+ with 50 to 100 failures once you need tight pass-rate estimates (Yan). Section 5 shows why: at n = 100 a 95% interval is about plus or minus 9 points near a 50% pass rate.

### Gaps
- No source fetched gives concrete **versioning** practice for eval datasets (naming, hashing, tying a dataset version to a prompt version). Vendor docs (LangSmith, Braintrust datasets) probably cover it but were not read. Treat it as a gap or as the author's own engineering choice.

## 3. Code-based assertions vs LLM-as-judge; unit-test-style evals

### Takeaway
Use deterministic code checks first and wherever they work: they are cheap, objective and run on every change. Add an LLM judge only for a failure mode that is subjective and persistent, and only after checking it against human labels. Assertions fit naturally into pytest.

### Cited Findings
- Three levels: **Level 1** unit tests (pytest-style assertions, cheapest, run on every code change); **Level 2** human and model evaluation (trace review plus LLM grading, run on a schedule); **Level 3** A/B testing (the most expensive, after major product changes, mostly for mature products). "The cost of Level 3 > Level 2 > Level 1." [Hamel Husain, Your AI Product Needs Evals](https://hamel.dev/blog/posts/evals/)
- Assertion examples from Rechat: one matching listing should give `len(listing_array) == 1`, several matches `> 1`, no match `== 0`. A generic regex test checks that no UUIDs appear in the response. [Your AI Product Needs Evals](https://hamel.dev/blog/posts/evals/)
- Build expensive LLM-judge evaluators only for persistent failures, and start with cheap code-based checks. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- Anthropic's grader types:
  - **Code-based** (string match, unit tests, static analysis, tool-call and state checks): fast, cheap, objective, reproducible, but brittle to valid variations.
  - **Model-based** (rubrics, natural-language assertions, pairwise, multi-judge consensus): flexible, but non-deterministic, costlier, and in need of calibration.
  - **Human**: the gold standard and used to calibrate the others, but slow.

  Rule: "deterministic graders where possible, LLM graders where needed, human graders for validation." [Anthropic, Demystifying evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- **Grade outcomes, not paths**: check the final environment state (is the reservation in the database?) rather than an exact step sequence. Give partial credit for multi-part tasks, run each trial in a clean, isolated environment, and make graders resistant to bypasses. In one case an agent read git history left by earlier trials. [Anthropic, Demystifying evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- Agents: Phase 1 measures end-to-end task success. Phase 2 runs step-level diagnostics: tool choice, parameter extraction, error handling, context retention, efficiency (steps, seconds, tokens). Check tool name, arguments, result and resulting state as separate checks. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- Combining evals: report a **"pass all" rate**. For example, 80 of 100 examples passing every check is 80%. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- Similarity metrics (BLEU and the like) are generally not useful for LLM outputs but can help in search and retrieval. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/). OpenAI lists relying only on generic metrics such as perplexity or BLEU as an anti-pattern. [OpenAI, Evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices)
- OpenAI tip: convert questions to multiple choice where possible to simplify automated grading. [OpenAI, Evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices)

### Inferences
- A pytest layout follows from the above: one parametrised test per failure mode, fed from a JSONL golden file, with deterministic assertions marked to run on every commit and LLM-judge tests behind a marker (for example `@pytest.mark.judge`) that runs nightly. This is a design suggestion, not a quoted practice.

### Gaps
- None of the fetched pages gives a canonical pytest example for LLM-judge tests.

## 4. LLM-as-judge in depth: formats, biases, calibration, splits, agreement metrics, correcting the pass rate

### Takeaway
Prefer **binary pass/fail with a written critique** over Likert scales. Use pairwise comparison (judged in both orders) for subjective comparisons, and give the judge a reference answer where correctness can be checked. Build one judge per failure mode. Use the expert's critiques as few-shot examples, tune on a dev set, and report **TPR and TNR** on a held-out test set. Then correct the judge's raw pass rate for its known error rates (Rogan-Gladen, as implemented in judgy), with a bootstrap interval.

### Cited Findings
**Formats**
- Zheng et al. define three formats: **pairwise comparison** (pick the better of two answers, or tie), **single-answer grading** (score one answer), and **reference-guided grading** (judge against a reference solution, used for math). [Zheng et al., Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena, NeurIPS 2023 D&B, arXiv 2306.05685](https://arxiv.org/html/2306.05685v4)
- Eugene Yan's rules: for objective criteria (factuality, toxicity, instruction following) use direct scoring; for subjective ones (tone, persuasiveness) use pairwise. Faithfulness is absolute, so pairwise fits it poorly. Measure binary direct scoring with precision, recall or Cohen's kappa; Likert direct scoring with Spearman or Kendall; pairwise with Cohen's kappa. For production guardrails that need low latency, consider a fine-tuned classifier or reward model. [Eugene Yan, Evaluating the Effectiveness of LLM-Evaluators, 18 Aug 2024](https://eugeneyan.com/writing/llm-evaluators/)
- **Binary vs Likert**: a score of 3 versus 4 is not actionable, evaluators read uncalibrated scales differently, and multi-dimension numeric scores often do not match expert judgement. [Hamel Husain, LLM-as-a-Judge](https://hamel.dev/blog/posts/llm-judge/). "Numeric labels are advanced and usually not necessary." [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/). Yan agrees: avoid 1 to 5 scales, and use win/lose/tie for subjective comparisons. [Product Evals](https://eugeneyan.com/writing/product-evals/)
- OpenAI: prefer pairwise or pass/fail; control for position and verbosity bias; use the most capable judge model available; have the judge reason before scoring; write clear, detailed rubrics; scale up only after the judge consistently agrees with human labels. "LLMs discriminate between options better than they generate open-ended output." For human rubrics on 1 to 5 or 1 to 10 scales, give anchor examples (for example at levels 1, 3 and 8). [OpenAI, Evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices)
- Anthropic: give LLM judges an **"Unknown" option** to cut hallucinated verdicts, and grade each dimension with a **separate judge** rather than one judge for everything. [Anthropic, Demystifying evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents). Yan: one evaluator per dimension, combined with simple rules. [Product Evals](https://eugeneyan.com/writing/product-evals/)

**Critique Shadowing (Husain), step by step** [LLM-as-a-Judge](https://hamel.dev/blog/posts/llm-judge/)
1. Find the principal domain expert.
2. Build a dataset across dimensions.
3. The expert gives pass/fail plus a critique detailed enough for a new employee to follow. Start with about 30 examples and go on until no new failure modes appear.
4. Fix the obvious errors first.
5. Write the judge prompt with the critiques as few-shot examples and iterate with the expert. In the Honeycomb case, **three iterations reached over 90% agreement**. Report TPR and TNR separately, because agreement misleads on imbalanced data.
6. Run the judge on unseen data and compute failure rates by dimension.
7. Build specialised judges only if needed. Repeat after material changes such as a model update.

**Biases (with numbers, from Zheng et al.)** [arXiv 2306.05685 v4](https://arxiv.org/html/2306.05685v4)
- **Position bias**, with the answer order swapped under the default prompt: Claude-v1 was consistent 23.8% of the time (75.0% biased to the first position); GPT-3.5 46.2% (50.0%); GPT-4 65.0% (30.0%).
- **Verbosity bias**, "repetitive list" attack (the answer padded with rephrased repeats): failure rates were 91.3% for Claude-v1 and GPT-3.5, 8.7% for GPT-4.
- **Self-enhancement**: GPT-4 favoured itself with about 10% higher win rate than humans gave it, Claude-v1 about 25%. The authors say the data is too limited to confirm the bias.
- **Limited reasoning** (judge accepts wrong math answers): 70% failure (14/20) with the default prompt, 30% with chain of thought, **15% with reference-guided grading**.
- **Mitigations**: judge both orders and count a win only if the verdict agrees in both, else a tie. Few-shot examples raised GPT-4 consistency from 65.0% to 77.5%, at about 4x the cost.
- **Agreement**: on MT-Bench, GPT-4 pairwise agreed with humans **85%** without ties versus **81% human-human**, and 66% when ties count as disagreement. The abstract states "over 80% agreement, the same level of agreement between humans." [arXiv 2306.05685](https://arxiv.org/abs/2306.05685)

**Other evidence on judge reliability (as summarised by Yan)** [Eugene Yan, LLM-Evaluators](https://eugeneyan.com/writing/llm-evaluators/)
- Factual inconsistency: judges caught over 95% of consistent summaries but only 30 to 60% of inconsistent ones.
- "Judging the Judges": GPT-4 kappa 0.84 versus 0.97 human-human, and a simple "contains" baseline beat half the evaluators.
- PoLL: a panel of smaller models beat GPT-4 alone at one-seventh of the cost.
- These are secondary summaries of cited papers. Check the original papers before quoting the exact numbers in a lesson.

**Calibration, splits, how many labels**
- Label **100 to 200 examples per failure mode** for an LLM judge. Split them **10 to 20% train** (few-shot pool), **40 to 45% dev** (prompt iteration) and **40 to 45% test**, with **30 to 50 Pass and 30 to 50 Fail** in both dev and test where possible. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/); same split, with "freeze the prompt before running the test set once", in [LLM-as-a-Judge](https://hamel.dev/blog/posts/llm-judge/)
- Aim for about 100 examples per failure mode. "Below 60 examples, the confidence intervals are often too wide to be useful." [LLM-as-a-Judge](https://hamel.dev/blog/posts/llm-judge/)
- If the judge will not agree with reviewers, collect "at least 50 passing and 50 failing examples" to compare against. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- Yan uses a different split: about **75% dev, 25% held-out test**. Prioritise recall on the fail class. Run pairwise in both orders and call it a tie if the verdict flips. [Product Evals](https://eugeneyan.com/writing/product-evals/)
- **Trust metrics**: TPR is the share of real failures caught (8 of 10 is 80%); TNR is the share of good outputs passed (95 of 100 is 95%). [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/). Note that the FAQ treats "failure" as the positive class here, while judgy treats "pass" as positive. A lesson must fix one convention.
- **Cohen's kappa thresholds conflict between sources.** Yan's 2024 article cites the Landis-Koch-style bands, 0.21 to 0.40 fair and 0.41 to 0.60 moderate ([LLM-Evaluators](https://eugeneyan.com/writing/llm-evaluators/)). His 2025 post calls 0.4 to 0.6 "substantial" and above 0.7 "excellent", and notes human-human kappa is often only 0.2 to 0.3 and humans can miss up to 50% of defects ([Product Evals](https://eugeneyan.com/writing/product-evals/)). Flag this inconsistency if teaching kappa bands.

**Correcting a measured pass rate for judge error (judgy)** [judgy on GitHub](https://github.com/ai-evals-course/judgy)
- Inputs: `test_labels` (human 0/1 on a labelled test set), `test_preds` (judge 0/1 on the same set), `unlabeled_preds` (judge 0/1 on the data you want to score).
- Formula (Rogan-Gladen): **theta_hat = (p_obs + TNR - 1) / (TPR + TNR - 1)**, where p_obs is the judge's observed pass rate.
- The confidence interval comes from bootstrap resampling. The API is `estimate_success_rate(test_labels, test_preds, unlabeled_preds, bootstrap_iterations=20000, confidence_level=0.95)`, which returns `(theta_hat, lower_bound, upper_bound)`.
- It requires TPR + TNR > 1 (the judge must be better than chance). Install with `pip install judgy`.
- The README gives no guidance on how many labels are needed.
- The FAQ recommends the same move for RAG: measure the judge's TPR and TNR against human labels, then correct its estimates. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)

### Inferences
- Worked example (inference): a judge passes 80% of 1,000 production traces. On the test set it has TPR = 0.90 and TNR = 0.95 (pass is positive). Then theta_hat = (0.80 + 0.95 - 1) / (0.90 + 0.95 - 1) = 0.75 / 0.85 = 0.882. The true pass rate is about 88%: this judge is stricter than the human, so its raw score understates quality.
- Why the bootstrap matters (inference): TPR and TNR come from only about 30 to 50 examples per class, so their uncertainty usually dominates the interval. The usual approach resamples the labelled test set and the unlabelled predictions on each iteration. I did not confirm judgy's exact resampling scheme, because the README does not describe it.
- Teaching point (inference): with imbalanced data, raw percent agreement can look high while TNR (or TPR, depending on the convention) is poor. That is why both Husain and Yan report per-class rates.

### Gaps
- Mitigation numbers for **self-preference** beyond MT-Bench were not fetched (for example, later work on judges favouring their own model family). Treat self-preference as plausible but weakly evidenced in the sources read.
- I found no 2026 primary source that changes the binary-first, TPR/TNR consensus. Anthropic's January 2026 piece is consistent with it.

## 5. Statistical rigour: sample sizes, confidence intervals, paired comparisons, non-determinism, pass@k vs pass^k

### Takeaway
Treat an eval as an experiment: its questions are a sample from a universe of possible questions. Report a confidence interval, and with fewer than a few hundred items use Wilson or Beta-posterior intervals rather than mean plus or minus 1.96 SE. Cluster standard errors when questions share a source. Compare two systems with a **paired** test on the same items. Average repeated samples per item to cut within-item noise. Use a power analysis to size the eval. For agents, report pass^k (all k trials succeed) when consistency matters.

### Cited Findings
**Miller, "Adding Error Bars to Evals" (Anthropic)** [Anthropic research page](https://www.anthropic.com/research/statistical-approach-to-model-evals); [Evan Miller, arXiv 2411.00640, 1 Nov 2024](https://arxiv.org/abs/2411.00640)
1. **CLT and SEM.** Questions are draws from an unseen "question universe". Report the 95% CI as mean plus or minus 1.96 x SEM.
2. **Clustered standard errors.** When questions share a passage or other unit, cluster on the unit of randomisation. On popular evals, clustered SEs were **more than 3x** the naive SEs.
3. **Reduce within-question variance.** Each score is the question's mean plus a random component (law of total variance). For chain-of-thought evals, resample each question several times and average; Inspect's `epochs` parameter does this. Without chain of thought, use the next-token probability of the correct answer, which can remove the random component entirely.
4. **Paired differences.** Do not run a two-sample test on two independent SEMs. A paired test on per-question differences removes question-difficulty variance, and it gains more as the correlation between the two models' scores rises. Frontier models correlate at **0.3 to 0.7** on popular evals. Report the mean difference, its SE, the CI and the correlation.
5. **Power analysis.** State a hypothesis (for example, A beats B by 3 percentage points) against a null of a tie, and compute the number of questions needed. Also use it to choose resample counts and subsample sizes, and to decide whether an eval is worth running at all.
- The exact formulas are in the paper PDF; the web page states them only in words.

**Small-n intervals** [Bowyer, Aitchison, Ivanova, "Position: Don't Use the CLT in LLM Evals With Fewer Than a Few Hundred Datapoints", ICML 2025 (spotlight), arXiv 2503.01747](https://arxiv.org/pdf/2503.01747); [PMLR v267](https://proceedings.mlr.press/v267/bowyer25a.html)
- CLT intervals "dramatically" underestimate uncertainty on small benchmarks: they come out too narrow.
- Recommended instead: the **Wilson score interval** or a **Beta-Bernoulli posterior**. With a uniform prior, S successes out of N give the posterior Beta(1+S, 1+N-S). Clopper-Pearson is the exact alternative.
- Library: `bayes_evals`. The paper's appendix has a scipy snippet for Wilson, Clopper-Pearson and Beta intervals.

**Worked sample-size example (Yan)** [Product Evals](https://eugeneyan.com/writing/product-evals/)
- Requirement: defect rate under 5%. With 200 samples showing 3% defects, the 95% CI is about **3% plus or minus 2.4%**, which is inconclusive. With 400 samples it is **plus or minus 1.7%**, which clears the requirement.
- Halving the margin of error needs 4x the samples (SE goes as 1/sqrt(n)).
- Check (inference): 1.96 x sqrt(0.03 x 0.97 / 200) = 0.0236 and 1.96 x sqrt(0.03 x 0.97 / 400) = 0.0167. Both match his figures, which are normal-approximation intervals.

**Repeated trials and pass@k vs pass^k**
- Anthropic definitions: **pass@k** is the probability of at least one success in k attempts, and rises with k. **pass^k** is the probability that all k trials succeed, and falls with k. Example: a 75% per-trial success rate gives pass^3 = 0.75^3, about 42%. At k = 1 the two are equal. Use pass^k for customer-facing agents where consistency matters. [Anthropic, Demystifying evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- pass^k was introduced by **tau-bench** (Yao et al., 2024; ICLR 2025). Its unbiased estimator: for each task with n trials and c successes, compute **C(c,k) / C(n,k)**, then average over tasks. gpt-4o with function calling scored about 61% pass^1 on tau-retail, falling to about 25% at pass^8. tau-retail has 115 tasks and tau-airline 50. [Yao et al., arXiv 2406.12045](https://arxiv.org/pdf/2406.12045)
- The unbiased **pass@k estimator** (Chen et al. 2021, Codex paper) is **1 - C(n-c,k) / C(n,k)**, with n >= k samples of which c are correct. Estimating it as 1 - (1 - pass@1)^k is biased. It reduces to c/n at k = 1. For numerical stability use the product form 1 - prod over i of (1 - k/(n-c+i)), or log space. Attribution here rests on secondary sources: [Pass@K Policy Optimization, arXiv 2505.15201](https://arxiv.org/html/2505.15201v4); [Lee Hanchung blog](https://leehanchung.github.io/blogs/2025/09/08/pass-at-k). I did not fetch the original Chen et al. paper (arXiv 2107.03374).
- Run multiple trials per task "because outputs vary." [Anthropic, Demystifying evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- Hamel suggests a 70% pass rate may be more informative than 100% (an eval at 100% has no headroom). [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- There is a 2025 Bayesian alternative to pass@k ("Don't Pass@k", [arXiv 2510.04265](https://arxiv.org/pdf/2510.04265)), which reports that Beta(1,1) posteriors are well calibrated below a few hundred items. It was seen in search only and not read in full.

**Standard formulas (textbook, for teaching)**
- Wilson 95% interval for p_hat = S/N with z = 1.96: centre = (p_hat + z^2/(2N)) / (1 + z^2/N); half-width = z x sqrt(p_hat(1-p_hat)/N + z^2/(4N^2)) / (1 + z^2/N). Standard formula; Bowyer et al. recommend this interval.
- Paired difference: Var(mean of d) = (Var(a) + Var(b) - 2 Cov(a,b)) / n, so positive correlation shrinks the SE. This is the mechanism behind Miller's point 4. Standard formula.
- McNemar's test is the classical paired test for two binary-scored systems on the same items. Standard; not named in the sources read.

### Inferences
- Worked example (inference): 45 of 50 passing gives a Wilson 95% interval of about [78.6%, 95.7%], while the normal approximation gives [81.7%, 98.3%]. The CLT interval is shifted and too narrow near the boundary, which is Bowyer's point.
- Rule of thumb (inference): at n = 100 and p = 0.5, the half-width is about 9.8 points. So two prompts that differ by 5 points on a 100-item set cannot be told apart without pairing or more items.
- Temperature: none of the sources read gives a numeric recommendation. The principled options are (a) evaluate at the production temperature with k repeats and average per item (Miller), or (b) report pass^k (tau-bench). Evaluating at temperature 0 only hides the variance users will see. That last point is an inference, not quoted.

### Gaps
- I did not extract Miller's exact power-analysis formula. It is in the arXiv PDF and should be checked before teaching numbers from it.
- No source read gives a recommended number of repeats per item. Anthropic and Miller say "several" or "multiple".

## 6. Regression gates in CI: thresholds, flaky evals, cost, caching and replay

### Takeaway
CI runs a small, cheap, mostly deterministic suite on every change (often 100+ examples). Regression evals should sit near 100%, and capability evals are the "hill to climb". Expensive judges run nightly or before release, saturated evals less often. Gate on confidence bounds, not point estimates.

### Cited Findings
- CI datasets are small ("in many cases 100+ examples") and run often, so each test's cost matters: favour deterministic checks over LLM judges. Add representative production failures to the CI set. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- Cadence depends on three factors: cost, saturation and the business value of catching the error. Illustrative schedules: a saturated medium-cost judge every 2 weeks; a cheaper judge that still catches errors nightly; a very cheap code assertion on every change. For high-stakes errors, run before each release and make the eval harder. Before adding an eval for a hypothetical error, red-team the app until it triggers at least once. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- Production metrics: track confidence intervals, and investigate if the lower bound crosses your threshold. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- **Regression evals** should sit near 100% and catch backsliding; **capability evals** start low. Practice eval-driven development: define the capability as an eval before the agent can meet it. Treat suites as living artifacts with clear owners. [Anthropic, Demystifying evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- Run continuous evaluation on every change and grow the eval set over time. [OpenAI, Evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices)
- Yan: connect the eval harness to the experiment pipeline so every config change (prompt, retrieval, model) is generated and evaluated immediately, with evaluators run in parallel within rate limits and results in a single shareable row. [Product Evals](https://eugeneyan.com/writing/product-evals/)

### Inferences
- Gate design (inference, built from the sources): (1) deterministic assertions must pass 100% (regression); (2) a judge-scored metric must have its Wilson or bootstrap lower bound above the threshold, or a paired comparison against the main branch must not show a significant drop; (3) handle a flaky item by re-running it k times and gating on the per-item mean or on pass^k, not on a single sample.
- Caching (inference): key cached model outputs on (model id, prompt hash, input hash, parameters) so CI re-runs only what changed. Record and replay tool or HTTP responses so agent evals are deterministic. These are common engineering patterns; I found no primary practitioner source in this session that prescribes them.

### Gaps
- I found **no source in this session on recorded and replayed outputs or caching** for LLM eval CI (for example VCR-style cassettes, promptfoo or Braintrust caching). Research this further if a chapter depends on it.
- No numeric guidance on flaky-eval thresholds was found.

## 7. Online evaluation: guardrails, sampling production, user feedback, A/B tests, cost and latency

### Takeaway
Online evaluation splits into fast inline **guardrails** (milliseconds, very low false-positive rate) and asynchronous **evaluators** (LLM judges on sampled production traces, reference-free, tracked with confidence intervals). A/B tests are the most expensive level and are kept for major changes in mature products. Cost, latency, steps and tokens are eval dimensions in their own right.

### Cited Findings
- Guardrails run inline with "a few milliseconds of latency budget". Evaluators run after the response, async or in batch, and can use LLM judges. A slow judge can serve as a guardrail only in a cascade on "the minority of borderline cases". Most guardrails need "a very low false positive rate". Slow, non-deterministic judges are "almost never" suitable as synchronous guardrails. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- Production monitoring samples live traces and runs reference-free evaluators asynchronously, tracking CIs. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- For production guardrails (low latency, high throughput), consider a fine-tuned classifier or reward model instead of an API judge. [Eugene Yan, LLM-Evaluators](https://eugeneyan.com/writing/llm-evaluators/)
- A/B testing is Level 3: the most expensive, after major product changes, usually for mature products. [Your AI Product Needs Evals](https://hamel.dev/blog/posts/evals/). Anthropic lists A/B tests under human graders. [Demystifying evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- OpenAI's example targets combine offline and user signals: "over 70% positively rated answers" alongside context recall of at least 0.85. Monitor production for new nondeterminism. [OpenAI, Evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices)
- Efficiency as an eval dimension: steps, seconds and tokens in agent step-level diagnostics. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- Vendors seen most often: LangSmith, Arize, Braintrust. Choose on support quality more than features. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)

### Inferences
- The judgy correction applies directly to online monitoring (inference): judge a random sample of production traces, then correct the pass rate with the TPR and TNR measured offline.
- User feedback (thumbs, edits, retries, abandonment) is a sparse, biased signal (inference). It is best used to *find* traces for error analysis, as Husain says of generic metrics, rather than as the quality metric itself.

### Gaps
- No primary source read gives numbers on **user-feedback rates** (for example, what share of users click thumbs) or on A/B test design specifics for LLM features (metrics, test length, novelty effects). This needs separate research if a chapter covers it.
- The FAQ's text on sampling production traces for judges is thin: random plus targeted sampling, and a nightly sample.

## 8. Common failure modes: unrepresentative sets, unvalidated judges, Goodhart, overfitting prompts, generic metrics

### Takeaway
The recurring failures are: eval data unlike production; off-the-shelf "helpfulness" or "hallucination" scores taken as truth; judges never checked against human labels; prompts tuned on the same items used to report results; saturated or one-sided suites; and grader bugs mistaken for model weakness.

### Cited Findings
- Should you use ready-to-use metrics? "No." Generic metrics can help find traces to inspect but do not measure quality on their own. The author "strongly advise[s] against" generic metrics such as helpfulness or coherence. [Evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
- OpenAI's anti-patterns: relying only on generic metrics (perplexity, BLEU); datasets that do not reflect real production traffic; vibe-based checks, or delaying evals until after shipping; skipping human calibration of automated scores. [OpenAI, Evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices)
- **Overfitting the judge prompt**: hold out a test set and freeze the prompt before running it once. [LLM-as-a-Judge](https://hamel.dev/blog/posts/llm-judge/). Yan's 75/25 dev/test split "guards against overfitting to the development samples." [Product Evals](https://eugeneyan.com/writing/product-evals/)
- **Unvalidated judges** fail in measurable ways:
  - Factual-inconsistency judges caught only 30 to 60% of inconsistent summaries.
  - GPT-4-turbo failed to score perturbed answers lower more than 50% of the time.
  - A "contains" baseline beat half of the LLM evaluators in "Judging the Judges".

  [Eugene Yan, LLM-Evaluators](https://eugeneyan.com/writing/llm-evaluators/)
- **Grader bugs**: CORE-Bench went from 42% to 95% once grading and task bugs were fixed. Don't trust scores until someone has read the details. [Anthropic, Demystifying evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- **Reward hacking or bypass**: an agent read git history from earlier trials. Graders must be resistant to bypasses. One-sided sets produce one-sided optimisation. [Anthropic, Demystifying evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- **Saturation** hides progress (SWE-bench Verified went from 30% to over 80% in a year). [Anthropic, Demystifying evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- **Ignoring clustering** understates error bars by more than 3x on popular evals. [Anthropic, Error bars](https://www.anthropic.com/research/statistical-approach-to-model-evals). **CLT intervals at small n** are too narrow. [Bowyer et al.](https://arxiv.org/pdf/2503.01747)
- **Criteria drift**: criteria written before looking at outputs are incomplete. [Shankar et al.](https://arxiv.org/abs/2404.12272)

### Inferences
- Goodhart's law ("when a measure becomes a target, it ceases to be a good measure") ties these together. Each of the following is the eval-world form of Goodhart: tuning prompts until a fixed golden set passes, letting the judge's own preferences (verbosity, position, self-preference) become the target, and agents exploiting grader loopholes. The remedies in the sources are held-out test sets, rotating in fresh production traces every 2 to 4 weeks, outcome-based graders, and periodic human re-labelling. The Goodhart framing is the researcher's; none of the sources read cites Goodhart by name.

### Gaps
- No source read quantifies how much prompt overfitting to an eval set inflates scores in practice.
- Chip Huyen's *AI Engineering* (O'Reilly, 2025) evaluation chapters were not fetched (a book, not freely fetchable). Its specific recommendations are not represented here.
- Google and Microsoft guidance (Vertex AI Gen AI evaluation, Azure AI Foundry evaluators) was not fetched. Both ship off-the-shelf metrics such as groundedness and coherence, which the practitioners above warn against using unvalidated. This last point is the researcher's characterisation and has not been verified against their current docs.
