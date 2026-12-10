# V0.1 End-to-End Experiment

## Question
What changed from 2026-06-13 through 2026-12-10 in China's AI infrastructure market across domestic GPU procurement/deployment, inference infrastructure, and hiring demand?

## Subquestions
1. Domestic GPU products, procurement, delivery, production deployment.
2. Major companies' inference/compute infrastructure investments.
3. Hiring for inference systems, kernels, distributed inference, serving.
4. Open-source engines and software-stack maturity.
5. Counter-signals: delays, cancellations, utilization gaps, hiring freezes, failed deployments.

## Procedure
- Round 1: broad bilingual search across all nine configured sources.
- Round 2: expand only entities/events supported by Round 1.
- Round 3: deep-read up to 15 high-value primary/first-hand sources.
- Round 4: verify the 10 most material claims and seek counter-evidence.
- Round 5: resolve material contradictions or stop on saturation.

## Acceptance targets (targets, not guarantees)
- Nine sources configured; actual coverage reported honestly.
- At least five platforms return relevant results where accessible.
- At least 20 independent useful sources; at least 10 atomic claims.
- Counter-search attempted for every material claim.
- Findings link to original URLs; reposts are not independent.

## Baseline
Manual: 45 minutes on the same question. Agent: record wall-clock and tool calls. Compare unique useful discoveries, independent sources, coverage, duplicate rate, verified claims, unresolved questions.

Research efficiency = independently useful, previously unknown findings / researcher time.

## Artifacts
query_ledger.jsonl, source_ledger.jsonl, claims.jsonl, evidence.jsonl, report.md, run_metadata.json.

## Failure conditions
Fabricated/unresolvable sources; snippets represented as full reads; access failures hidden as zero results; material conclusions without traceable evidence; no counter-evidence attempt.
