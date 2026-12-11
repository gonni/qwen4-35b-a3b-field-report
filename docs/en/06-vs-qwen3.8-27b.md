# 6. Compared with Qwen3.8-27B

[← 5. Weaknesses and fixes](05-weaknesses-and-fixes.md) · [Home](../../README.en.md) · [7. Recipes →](07-recipes.md) · [한국어](../06-vs-qwen3.8-27b.md)

Qwen3.8-27B was the Qwen-family model we ran on the same hardware until November. Only values measured on the same GPU (RTX PRO 5000 48GB) with the same questions are put side by side.

## 6.1 One-page summary

| Item | Qwen3.8-27B | Qwen4-35B-A3B | Change |
| --- | --- | --- | :---: |
| Architecture | Dense 27B, 16 of 64 layers full attention | MoE 35B (3B active), 10 of 40 layers sparse attention + 20B n-gram table | |
| Weights (4-bit) | 20.5GiB | 24.8GiB (+ ≈37GiB host RAM) | ▼ new RAM burden |
| Max context per request | 262,144 | **1,048,576** | ▲ 4× |
| Single-request speed | 66.7 tok/s | **246.8 tok/s** | ▲ 3.7× |
| 8 concurrent, total | not measured | 1,178 tok/s | |
| Same long-context question (34K tokens) | 156 s | **6 s** | ▲ 26× |
| Long-context accuracy | 3/3 up to 249K | **3/3 up to 995K** | ▲ |
| Korean 10 (content) | 9 / 10 | 8.5 / 10 | ≈ |
| Korean script purity | 0 / 10 answers with leaks | **6 / 10** answers with leaks | ▼ |
| Korean 10, total time | 26 min 49 s | **2 min 10 s** | ▲ 12× |
| Thinking length for one email | 16,254 tokens (14 min) | 1,030 tokens (8 s) | ▲ |
| Thought forever, no answer | Spelling item (even at 32K) | none | ▲ |

## 6.2 What improved

```mermaid
flowchart LR
    subgraph OLD["Qwen3.8-27B"]
      A1["262K limit"]
      A2["67 tok/s"]
      A3["Thinks far too long<br/>(14 min for an email)"]
    end
    subgraph NEW["Qwen4-35B-A3B"]
      B1["1M context"]
      B2["247 tok/s<br/>8 concurrent: 1,178"]
      B3["Short thinking that concludes"]
    end
    A1 --> B1
    A2 --> B2
    A3 --> B3
```

1. **Speed.** Active parameters went from 27B to 3B and MTP was added, making a single request 3.7× faster. Concurrency became easy; one card served a service making 20K calls a day.
2. **Context.** From 262K to 1M. Whole code repositories or document bundles can go in at once. Retrieval stayed exact at a million tokens.
3. **Efficient thinking.** Qwen3.8-27B spent thousands to tens of thousands of thinking tokens even on easy items and often hit the output limit. Qwen4 usually finishes in hundreds to a few thousand. Long runs still happen ([5.2](05-weaknesses-and-fixes.md#52-thinking-runs-long--truncated-or-empty)).

## 6.3 Unchanged or worse

1. **Korean script purity — worse.** Qwen3.8-27B's Korean answers had no foreign script. Qwen4 leaked in 6 of the same 10 answers, and in 65–91% of long production answers. If you use this model for a Korean service, **post-processing is mandatory**.
2. **Factual detail — similar or slightly worse.** Both get the big picture and invent details. Qwen3.8-27B added one weakly supported item to Sejong's achievements; Qwen4 invented several place names, general names and achievements from other eras.
3. **Host RAM — a new burden.** Qwen3.8-27B needed only VRAM. Qwen4 pins ≈37GiB of RAM for its n-gram table. On a 64GB server, overlapping with another job got it killed.
4. **Image judgment — never measured on the same set.** Both were weak at "find the anomaly" questions (Qwen3.8-27B 0–3/28; Qwen4 says "yes" even on clean images).

## 6.4 What to use where

| Job | Prefer | Why |
| --- | --- | --- |
| Bulk classification, extraction, summarization (JSON) | **Qwen4** | Fast, strong concurrency. Fix leaks in post-processing |
| Reading whole long documents or code | **Qwen4** | 1M, fast |
| Coding agent (well-specified work) | **Qwen4** | Speed and long context. Judge completion separately |
| Korean text people read directly (no post-processing) | Qwen3.8-27B is cleaner | But slow, with long thinking |
| Knowledge answers where facts matter | Neither is enough | Supply the material and have it answer only from it |

> The Qwen3.8-27B weights were deleted on 12-07 ("Qwen4 is all we need"). We have not re-run both models side by side on the current setup.

[Next: 7. Recipes →](07-recipes.md)
