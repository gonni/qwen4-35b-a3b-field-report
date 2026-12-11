# 4. Production: 87K Calls in all-seeing-eye

[← 3. Quality](03-quality.md) · [Home](../../README.en.md) · [5. Weaknesses and fixes →](05-weaknesses-and-fixes.md) · [한국어](../04-production-all-seeing-eye.md)

**all-seeing-eye** is a personal research tool. It collects public material (news, regulatory filings, blogs, social media), builds a knowledge graph, looks for connections worth following, traces them again, and writes reports — in Korean.
**All judgment is done by Qwen4.** The larger model (Claude) only handled debugging and structural changes.
Numbers in this chapter come from the tool's call log (`llm_call` table, 2026-12-06 06:00 – 12-11 09:00 KST).

## 4.1 Architecture

```mermaid
flowchart LR
    subgraph COL["Collection (no LLM)"]
      C["Site crawling<br/>search · market data"]
    end
    subgraph QW["What Qwen4 does"]
      P["plan"]
      T["triage"]
      E["extract<br/>entities · relations · claims"]
      D["director<br/>strategy review"]
      A["analyze"]
      R["report"]
      DP["Deep analysis<br/>research agents + tools"]
      QA["Q&A<br/>(graph RAG, tool calls)"]
    end
    EMB["Embeddings<br/>Qwen3-Embedding-4B (GPU0)"]
    G[("Postgres + Neo4j<br/>knowledge graph")]
    P --> C --> T --> E --> G
    E --> EMB --> G
    G --> D --> P
    G --> A --> R
    G --> DP
    G --> QA
```

- One worker sends up to **24 concurrent** LLM jobs to Qwen4 (out of vLLM's limit of 32).
- When Qwen4 is down, LLM jobs are **deferred, not failed**, and resume on their own when it comes back. Over 5 days it logged "Qwen4 unreachable" 11 times and "reachable again" 90 times.

## 4.2 Five days in numbers

| Item | Value |
| --- | ---: |
| Call records | **87,680** (≈12K–23K per day) |
| Input tokens | **509.51M** |
| Output tokens (incl. thinking) | **168.85M** |
| Success rate | **99.69%** |
| Highest hourly mean output | 1,413 tok/s |
| Longest input | 177,703 tokens (deep analysis "find") |

| Date | Calls | Input (M) | Output (M) | Success |
| --- | ---: | ---: | ---: | ---: |
| 12-06 | 22,643 | 83.9 | 47.4 | 99.66% |
| 12-07 | 21,223 | 103.4 | 41.4 | 99.80% |
| 12-08 | 12,298 | 67.4 | 29.5 | 99.21% |
| 12-09 | 12,575 | 96.6 | 20.8 | 99.81% |
| 12-10 | 12,991 | 119.3 | 20.6 | 99.83% |
| 12-11 (to 09:00) | 5,952 | 38.9 | 9.2 | 99.87% |

## 4.3 By task

| Task | Calls | Thinking | Median | p95 | Mean input | Mean output |
| --- | ---: | :---: | ---: | ---: | ---: | ---: |
| extract | 40,033 | off | 22.7 s | 83.6 s | 6,476 | 2,469 |
| triage | 17,654 | off | 1.9 s | 18.2 s | 3,640 | 315 |
| Korean fix-ups (all `:ko_fix`) | ≈20,900 | off | 0.2–0.4 s | — | ≈400 | ≈25 |
| filing review | 1,870 | on | 138 s | 393 s | 11,229 | 11,180 |
| deep-research agent (tools) | 1,754 | on | 5.8 s | 69.1 s | 44,616 | 953 |
| dive | 825 | on | 86 s | 363 s | 4,032 | 8,154 |
| director | 790 | on | 144 s | 531 s | 17,131 | 15,752 |
| analyze | 445 | on | 214 s | 610 s | 32,808 | 24,575 |
| deep analysis "find" | 212 | off | 58.6 s | 95.7 s | 78,992 | 4,962 |
| deep analysis outline | 8 | on | 131 s | 160 s | 96,437 | 27,755 |
| Q&A (tools) | 90 | on | 2.3 s | 27.8 s | 23,338 | 614 |

- **66% of all calls are extract and triage**: short instructions + one document → JSON. Bulk work with thinking off is where this model paid off most.
- **Thinking-on tasks are 8% of calls but most of the time.** One director pass takes 2–9 minutes.
- Jobs with inputs above 100K tokens (deep-analysis outline and review) also ran without failures.

## 4.4 Where failures came from

About 280 of the 87,680 records (0.32%) are "calls that returned no usable answer".

```mermaid
pie showData
    title Calls without a usable answer (count)
    "Cut off at output limit" : 258
    "Connection dropped (restarts)" : 20
    "Timeout" : 4
```

| Where truncated | Thinking | Count |
| --- | :---: | ---: |
| filing review | on | 163 |
| extract | off | 59 |
| director, analyze, report, agents, etc. | on | 36 |

- **92% of failures are output-limit truncation**, mostly **long tasks with thinking on**. In one case all 16,000 output tokens were used and the actual answer was only about 2,000 characters — thinking ate the rest.
- Fix: raise per-step limits (plan 24k · director 24k · analyze 32k · report 32k · extract 16k), and on truncation retry with a 1.8× limit. Turn thinking off where it isn't needed.
- **JSON parse failures: 0.** Parse failures are logged separately and retried, and none appeared in 5 days. Schema enforcement (`json_schema`) was accepted throughout.
- The record count includes 247 duplicate rows that only mark truncations. They barely affect the rates.

## 4.5 Korean fix-ups: 20,677 answers, 40,319 spots

This is where the tool needed the most care.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../images/en/mix-rate-dark.svg">
  <img src="../../images/en/mix-rate.svg" alt="Foreign-script leak rate by task: triage 6%, agent 10%, extract 41%, dive 69%, filing review 65%, director 91%, analyze 68%" width="760">
</picture>

- **The longer the output, the more leaks.** 300-token triage: 6%. Director passes of 10K+ tokens: 91%.
- Of **40,319 leaked spots, only 11 were left unfixed** (99.97%).
- The fix-ups took about 21K calls, but at 0.3 s each on average they add almost nothing to total time.

Most frequent leaked words (out of 34,746 map entries logged):

| Leaked word | Replaced with | Meaning | Count |
| --- | --- | --- | ---: |
| 同日 | 같은 날 | same day | 1,028 |
| 法人 | 법인 | corporation | 553 |
| 无任何 | 어떤 것도 없는 | without any | 394 |
| 值得关注 | 주목할 만하다 | noteworthy | 360 |
| 本人的 | 본인의 | one's own | 347 |
| 同年 | 같은 해 | same year | 313 |
| 是否存在 | 존재하는지 여부 | whether it exists | 255 |
| 参考价值 | 참고 가치 | reference value | 245 |
| 何时 | 언제 | when | 227 |
| として (Japanese) | 로서 | as | 140 |

**Pattern:** mostly words that also exist in Korean as Sino-Korean vocabulary (same day, corporation, motive, measure) written in Chinese characters instead of Hangul. Occasionally Japanese particles or Russian words ("закрыт"). From 12-09 we also fix English words wedged into Korean ("급Expansion", "그러나 meanwhile") — 1,106 answers, 1,238 spots.

How to fix them is in [chapter 5](05-weaknesses-and-fixes.md#51-script-leaks).

## 4.6 What we fixed in operation

| Symptom | Cause | Fix |
| --- | --- | --- |
| Thinking-on steps truncated | Thinking eats the output limit | Higher per-step limits; retry with 1.8× on truncation |
| All 8 "deleted social post" verdicts wrong | Reason field said "match", ID field empty, confidence 0 | Reason first; code rejects contradictions between fields |
| Correct figures judged "wrong" | Got "120,863 million won = 120.863 billion won" wrong | Also give the passage where the figure appears **verbatim**; never trust its arithmetic in prose |
| Relevant documents dropped as "irrelevant" | Marked even "doesn't directly cover the core deal" as irrelevant | Narrowed the prompt's meaning to "filter out namesakes" |
| Different entities merged as one | Tries to merge whenever names look alike | Thinking on for this + a second code filter (rejects when Korean name similarity, numbers or places differ) |
| Names transliterated wrongly | Free-form transliteration of foreign names | "Copy the spelling as written" in the prompt |
| Says "I'll answer again" and never does | Promise without action | Built a follow-up mechanism in code that actually runs it |
| Qwen4 idle while jobs pile up | Extract jobs waiting on embeddings (GPU0) | Jobs waiting on embeddings release their LLM slot so the next job can run |

[Next: 5. Weaknesses and fixes →](05-weaknesses-and-fixes.md)
