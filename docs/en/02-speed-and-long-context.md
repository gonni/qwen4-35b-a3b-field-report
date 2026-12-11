# 2. Speed and Long Context

[← 1. Model and serving](01-model-and-serving.md) · [Home](../../README.en.md) · [3. Quality →](03-quality.md) · [한국어](../02-speed-and-long-context.md)

## 2.1 Single-request speed

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../images/en/speed-single-dark.svg">
  <img src="../../images/en/speed-single.svg" alt="Single-request generation speed comparison" width="760">
</picture>

| Model | Single-request generation | How measured |
| --- | ---: | --- |
| Qwen3.8-27B (NVFP4) | 66.7 tok/s | mean of 4 runs × 1,024 tokens, CUDA graphs on (≈19 with them off) |
| Inkling 2 Mini (NVFP4) | ≈143 tok/s | 1,024 tokens, CUDA graphs on |
| Qwen4 W4A4 | 202.8 tok/s | wall-clock time for 1,024 generated tokens |
| **Qwen4 W4A16** | **246.8 tok/s** | same |

- All on the same GPU (one RTX PRO 5000 48GB). The scripts differ slightly (whether time-to-first-token is included), but the difference is a few percent and doesn't change the ranking.
- Real work runs a bit slower. In a game-development run (OpenCode, 1,389 turns) the median generation speed was **≈168 tok/s**, and it barely changed past 600K tokens of context (182 at 0–100K → 168 above 600K). Inkling dropped from 122 to 52 over the same range.

## 2.2 Concurrency

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../images/en/speed-concurrent-dark.svg">
  <img src="../../images/en/speed-concurrent.svg" alt="Aggregate speed with 8 concurrent requests: Inkling 340, Qwen4 W4A4 1,025, W4A16 1,178" width="760">
</picture>

- With 8 at once: **1,178 tok/s** in total, 152 tok/s per request — 60% of the solo speed (247).
- In all-seeing-eye production the highest hourly mean output was **1,413 tok/s** (including thinking tokens). That hour also had 2,358 input tok/s and 1,164 calls.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../images/en/ase-hourly-dark.svg">
  <img src="../../images/en/ase-hourly.svg" alt="Hourly mean output rate over 5 days of production; peak 1,413 tok/s" width="760">
</picture>

## 2.3 MTP speculative decoding

The MTP layer drafts the next 3 tokens and the main model checks them in one pass. Every accepted draft is a free token.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../images/en/mtp-accept-dark.svg">
  <img src="../../images/en/mtp-accept.svg" alt="MTP acceptance by position: 1st 84.1%, 2nd 43.6%, 3rd 15.2%" width="760">
</picture>

- Cumulative over production traffic (14.47M draft tokens): **2.43 tokens per forward pass** on average.
- The 3rd draft is accepted only 15% of the time. Dropping to 2 drafts would probably cost little, but we didn't measure it.
- First drafts are likely accepted most on formatted output such as Korean prose or JSON (a guess — we didn't break it down by task).

## 2.4 Prefix cache

We prepend long fixed prompts to many calls, so the cache wins big.

| Metric (cumulative since the 12-10 restart) | Value |
| --- | ---: |
| Input tokens | 366.84M |
| Of which served from cache | 320.84M (**87.5%**) |
| Preemptions | 38 |
| KV usage (at the time we looked) | 7% |

- If the structure is "same instructions + different document", just **pin the instructions at the front** and put the changing part after; most of the prefill work disappears.
- Raw prefill without the cache ran at roughly 13K–17K tok/s (measured during job-queue tests).

## 2.5 1M-context test

We concatenated real open-source code into one dump, hid 8 fake billing-module files at different depths, and asked three questions at the end.
These are **the same questions** we gave Qwen3.8-27B and Inkling 2 Mini.

- **Q1 trace a value:** you only get the right answer (261.03) by linking three files spread across the 12%, 55% and 90% marks
- **Q2 fix a bug:** fix a function at the 30% mark, then actually run it on 4 cases
- **Q3 find call sites:** list all 3 calling files at the 5%, 45% and 95% marks

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../images/en/longctx-dark.svg">
  <img src="../../images/en/longctx.svg" alt="Time to answer by input length" width="760">
</picture>

| Model | Input | Score | Thinking tokens | Time |
| --- | ---: | :---: | ---: | ---: |
| Qwen3.8-27B | 34K | 3/3 | 2,379 | 2 min 36 s |
| Qwen3.8-27B | 249K (near its limit) | 3/3 | — | 4 min 50 s |
| Inkling 2 Mini | 1.02M | 3/3 | — | 11 min 25 s |
| **Qwen4** | 34K | 3/3 | 411 | **6 s** |
| **Qwen4** | 807K | 3/3 | 530 | **65 s** |
| **Qwen4** | 995K | 3/3 | 4,806 | **105 s** |

**One 926K-token request through OpenCode** (890K code dump + instructions and tool descriptions)
- Retrieval questions 3/3, arithmetic 2/3. Once it computed 296.625 × 0.88 as 263.03 (correct: 261.03). **Finding things in a long context is exact; arithmetic on what it found occasionally slips.**
- OpenCode by default compacts the conversation at 85% of the context (≈890K). Set `compaction.buffer: 48000` to send close to 1M as-is.

## 2.6 The cost of thinking

Thinking is toggled with `chat_template_kwargs.enable_thinking`. Turning it on sometimes improves quality, but time grows a lot, and thinking can eat the entire output budget.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../images/en/think-latency-dark.svg">
  <img src="../../images/en/think-latency.svg" alt="Median: thinking off 3.5 s, thinking on 83.7 s" width="760">
</picture>

| | Calls | Median response time | Mean output |
| --- | ---: | ---: | ---: |
| Thinking off | 80,648 | 3.5 s | 1,338 tokens |
| Thinking on | 6,763 | 83.7 s | 8,387 tokens |

- Thinking-on calls are mostly long tasks by nature (planning, strategy, analysis), so task type is mixed into this comparison.
- Even on short Korean questions, thinking length swings widely: 7,241 thinking tokens (70 s) for one spelling-correction item, 140 tokens (1.8 s) for a three-sentence summary.
- Still far shorter than Qwen3.8-27B: on the same email item, Qwen3.8-27B thought for 16,254 tokens (14 min); Qwen4 for 1,030 tokens (8 s).

[Next: 3. Quality →](03-quality.md)
