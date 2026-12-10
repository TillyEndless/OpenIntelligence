# Open Intelligence V0.1 — First End-to-End Research Report

**Session:** OI-2026-12-10-001  
**Question:** What changed from 2026-06-13 through 2026-12-10 in China's AI infrastructure market across domestic GPU procurement/deployment, inference infrastructure, and hiring demand?  
**Research run:** 2026-12-10; first bounded discovery and verification pass  
**Status:** Research synthesis complete for the first pass; manual baseline comparison remains pending.

## Executive summary

1. **Domestic accelerator deployment has crossed a visible scale milestone, but operational proof remains incomplete.** Moore Threads disclosed delivery of 20,000 MTT S5000 GPUs for one customer-led cluster and said the cluster had been racked and powered on. The filing describes a project-stage milestone, not measured production throughput or utilization.
2. **Procurement signals indicate stronger demand and more compute leasing.** IT4Finance tracked 109 AI-compute procurement notices from 37 financial institutions in the first ten months of 2026, compared with 79 notices from 27 institutions in all of 2025. Its fixed-panel share and rental share also rose. These are procurement notices, not unique delivered projects.
3. **Hyperscaler AI infrastructure is translating into revenue and proprietary silicon deployment.** Alibaba reported 64% YoY external AI Cloud and Compute Services growth for its September quarter, and said M890 supernode instances were commercializing at scale. It placed V900 mass production and cluster rollout in 2027.
4. **The software and systems integration gap is still material.** A field study on a 16-device Ascend 910 system reports twelve source-level patches and disabled high-throughput features to make two demanding workloads reliable. The key bottleneck is not just chip availability; it is operator coverage, numerical correctness, parallelism, observability, and operational stability.
5. **AI Infra hiring is specialized rather than generic.** Sampled postings explicitly ask for kernel engineering, vLLM/SGLang, multi-GPU parallelism, KV-cache transfer, quantization, profiling, compiler stacks, and cluster scheduling. Several listings state multi-position headcounts, but this sample cannot be extrapolated to the national vacancy total.
6. **Z.ai's GLM-5.3 infra-agent case is technically interesting but self-reported.** Z.ai says production inference for GLM-5.3-Flash runs on 100,000+ Chinese-made accelerators and claims roughly 3x end-to-end serving performance in under two weeks. The public blog does not provide absolute throughput, raw logs, or reproducible benchmark scripts. One specific precision fix is corroborated by a merged open-source PR.

## Scope and methodology

- Window: 2026-06-13 to 2026-12-10.
- Topic: domestic GPU supply/deployment, compute procurement, hyperscaler inference infrastructure, software-stack maturity, and hiring.
- Sources tested: Google/Web Search, Reddit, X, Hacker News, GitHub, arXiv, Xiaohongshu, Zhihu, Quora.
- Process: broad discovery; source-access audit; primary-source reads; extraction of atomic claims; counter-evidence and limitations review.
- Search ceilings: 5 rounds, 15 queries per round, 30 deep reads. This first pass did not exhaust the ceiling; subsequent rounds should target unresolved MIIT data, actual cluster utilization, and source-level benchmark evidence.
- Provenance: query and source ledgers are stored alongside this report. Search snippets and AI-generated platform summaries are not treated as primary evidence.

## Platform coverage

| Platform | Result | What actually worked |
|---|---|---|
| Google/Web Search | Success | Broad search and primary company/government/earnings/job sources. |
| Reddit | Partial | Search page and AI summary loaded, but result precision was poor; no substantive claim used. |
| X | Partial | Found an archived mirror of Z.ai's announcement, not a live X search/API. It duplicates the Z.ai blog. |
| Hacker News | Success | Read the GLM inference-infrastructure discussion and comments. |
| GitHub | Success | GitHub Connector fetched vLLM-Ascend repository metadata, DeepEP tag tree, and merged Flash Linear Attention PR #1180. |
| arXiv | Success | Read the Ascend field-study paper. |
| Xiaohongshu | Partial | Read one relevant AI Infra internship post and comments from an existing browser tab; no stable independent search API validated. |
| Zhihu | Partial | Read a signed-in search page and its AI-generated summary; underlying source claims were not independently verified. |
| Quora | Blocked | Search access was blocked by robots.txt. |

## Findings

### 1. Domestic GPU deployment is scaling, but deployment is not yet proof of workload maturity

Moore Threads' December 7 disclosure says 20,000 MTT S5000 cards were delivered for a customer-led cluster, and that the customer reported the cluster had been racked and powered on. The company says the cluster is mainly for LLM training and can also support inference.

The important distinction is between **hardware delivery / cluster power-on** and **stable production workload validation**. The disclosure does not publish training throughput, inference tokens/s, utilization, failure rate, or a sustained run. The accompanying Global Times report quotes an AI systems architect saying efficiency and stability under real training workloads still need to be verified. The filing itself warns this is a project-stage milestone and that future orders are uncertain.

### 2. Procurement is expanding and the build-versus-buy mix is changing

IT4Finance's fixed-panel tracker shows a rise in compute notices relative to all notices, from 0.085% in 2025 to 0.181% in July–October 2026. Its rental/compute-as-a-service share rose from 13% to 24%. It reports 109 AI-compute notices from 37 financial institutions during January 1–October 10, 2026, compared with 79 notices from 27 institutions during all of 2025.

This supports a demand-growth signal, but the unit of analysis is **procurement notice**, not unique project, deployed server, delivered GPU, or active workload. The tracker explicitly notes that amendments and award notices can create multiple notices around a single procurement.

Its September monitor describes a 48-server domestic liquid-cooled AI super-node tender capped at RMB 200 million, and an award for 88 Ascend inference servers at RMB 154.44 million. It also documents failed AI tenders and leasing arrangements. This suggests a market with real buying activity but heterogeneous procurement maturity and supplier availability.

### 3. Hyperscaler investment is shifting from general compute to integrated proprietary stacks

Alibaba's September-quarter 2026 earnings transcript reports 64% year-over-year growth in external AI Cloud and Compute Services revenue and RMB 17.9 billion in quarterly AI-related product revenue. The CEO says Zhenwu M890 supernode instances have ramped up and are commercializing at scale; Qwen is training on T-Head domestic chips and Model Studio is serving inference on domestic chips. V900 mass production and commercial-scale cluster deployment are forward-looking 2027 milestones, not completed 2026 deployments.

This is stronger evidence than product announcements alone because it links infrastructure to external cloud revenue and live internal training/inference workloads. It is still a company-reported earnings statement, not a third-party audit of chip-level performance or utilization.

### 4. Software ecosystem maturity is a first-order constraint

The Ascend field study reports two demanding workloads on a 16-device Ascend 910 system. The authors say reliability required twelve source-level patches to the vendor inference plugin, disabling several high-throughput features, and adding operational safeguards for recurring device-level failures. They group limitations into operator/feature support, fragile parallelism, numerical faults, graph compilation, advanced-feature stability, scalability, observability, and ecosystem fragmentation.

The result is not proof that all Ascend deployments have these issues. It is a bounded field study, and the exact model, stack version, and workload matter. However, it is a useful counterweight to claims based only on accelerator count or peak compute.

GitHub evidence shows the vLLM-Ascend hardware plugin is actively maintained; its README lists v0.30.0.post2 in December 2026 and v0.30.0 in October 2026. A separate merged Flash Linear Attention PR implements a tf32x3 affine-chain precision path for long-context context-parallel KDA. These are positive ecosystem signals, but release activity and an individual correctness fix do not by themselves establish production maturity.

### 5. AI Infra hiring is concentrating around systems-level inference skills

The sample of employer postings includes:
- 10 AI Infra roles at a company adapting its own GPU, asking for framework adaptation, FlashAttention kernels, quantization/compiler support, and DP/PP/TP/EP inference.
- 5 senior inference-engineer roles asking for vLLM/SGLang/TensorRT-LLM source-level work, KV cache, speculative decoding, CUDA kernels, NCCL/HCCL, RDMA, and production debugging.
- 7 LLM inference-optimization roles asking for Prefill/Decode optimization, GPU kernels, multi-node KV transfer, scheduling, speculative decoding, quantization, dynamic batching, and profiling.
- Huawei Cloud's official campus page lists AI operator and inference-engineering positions across multiple cities.

The recurring skill cluster is clear: **kernel + runtime + distributed serving + profiling + production reliability**. The job sample does not establish how many positions remain open today or the overall size of the market. A Xiaohongshu thread provides anecdotal job-seeker sentiment that AI Infra internships can be difficult to obtain without access to a high-performance systems team or real compute resources; this is not a representative survey.

### 6. GLM-5.3's self-optimization case is promising, but needs independent reproducibility

Z.ai's September 17 blog says GLM-5.3-Flash production inference runs on more than 100,000 Chinese-made accelerators. It reports a progression from first successful run to production readiness in under two weeks, with roughly 3x end-to-end serving performance relative to the initial baseline. The blog describes a dense-feedback loop involving correctness tests, traces, microbenchmarks, and end-to-end metrics.

The technical narrative is concrete: the company describes a context-parallel precision issue, a Python GIL / KV-transfer concurrency bottleneck, and kernel-level optimization skeletons. The precision part is partially corroborated by merged Flash Linear Attention PR #1180, which uses tf32x3 in the affine chain to reduce long-context precision loss.

The main limitation is measurement transparency. The public article does not disclose absolute throughput values, raw profiling traces, full benchmark scripts, or a reproducible external comparison. Hacker News comments explicitly question whether the claimed 3x and hardware-efficiency results generalize. The X mirror is the same Z.ai announcement and must not be counted as independent confirmation.

## Atomic claims and verification status

| Claim | Status | Confidence | Interpretation |
|---|---|---:|---|
| 20,000 MTT S5000 delivered and cluster powered on | Supported | 0.96 | Official company filing; stage milestone only. |
| Cluster supports inference | Mixed | 0.90 | Company says yes; no public measured workload results. |
| 2,592 EFLOPS / +146% YoY | Insufficient evidence | 0.62 | Secondary report cites MIIT; primary statistical release still needed. |
| 52 facilities with 10,000+ cards | Insufficient evidence | 0.60 | Secondary report cites MIIT; primary release still needed. |
| Financial-institution compute notices increased | Supported | 0.82 | Specialist tracker; notices are not projects. |
| Compute rental share rose | Supported | 0.80 | Same tracker and methodology. |
| Alibaba AI Cloud external revenue grew 64% | Supported | 0.96 | Company earnings transcript. |
| M890 commercial scale; V900 2027 timeline | Supported | 0.90 | Company earnings transcript; V900 statements are forward-looking. |
| Ascend field study required 12 patches | Supported | 0.83 | One field study, workload-specific. |
| AI Infra job postings require systems/inference skills | Supported | 0.90 | Sampled employer postings, not market-wide census. |
| GLM infra agent 100k+ accelerators / ~3x | Supported as company-reported | 0.72 | No independent performance reproduction. |
| FLA PR corroborates one precision fix | Supported | 0.93 | Merged code artifact validates this narrow implementation detail. |

## Counter-evidence and unresolved risks

- **Scale vs. utilization:** 20,000 cards powered on does not establish sustained useful work, utilization, or cost per token.
- **Nominal capacity vs. effective capacity:** reported EFLOPS may not represent usable model-serving capacity; primary MIIT definitions and utilization data are needed.
- **Procurement counts vs. delivery:** notices can include amendments and awards; do not translate notice counts into delivered accelerators.
- **Domestic stack vs. portability:** the Ascend field study documents workload-specific operator, numerical, and operational gaps. A single study cannot characterize every vendor.
- **Hiring posts vs. market size:** sample postings can expire or be duplicated and cannot estimate total vacancies.
- **Z.ai performance claims:** no public raw logs, absolute throughput values, or independent reproduction were found in this pass.
- **Social-source coverage:** Reddit and Zhihu outputs included AI-generated summaries; X was represented by an archived mirror; Quora was blocked. Social evidence is therefore incomplete.

## Next research actions

1. Find the original MIIT statistical releases and verify the 2,592 EFLOPS / 52-facility figures, definitions, and utilization methodology.
2. Retrieve original procurement notices and awards for the Bank of China and PICC cases; map notice → award → delivery.
3. Search for customer-side or independent operational validation of the 20,000-card MTT cluster.
4. Deep-read the Ascend paper's methodology, software versions, patches, and benchmark tables; compare with current vLLM-Ascend releases.
5. Verify current status of each sampled job posting and expand the hiring sample by employer and role family.
6. Find independent reproduction or benchmark details for the GLM-5.3-Flash 100k-accelerator / 3x claim.
7. Improve direct X, Reddit, Xiaohongshu, Zhihu, and Quora search adapters; do not substitute platform AI summaries for original posts.

## Manual baseline status

**Not yet measured.** The 45-minute manual baseline must be run by a human researcher on the same question and time window. Record:
- time spent;
- unique useful discoveries;
- independent source count;
- platform coverage;
- duplicate/repost rate;
- verified atomic claims;
- unresolved material questions.

Do not compare a simulated baseline or a guessed human time against this agent run. The comparison is pending an actual timed manual run.

## Artifacts

- `query_ledger.jsonl`
- `source_ledger.jsonl`
- `claims.jsonl`
- `evidence.jsonl`
- `run_metadata.json`
- `source_access_audit.md`
