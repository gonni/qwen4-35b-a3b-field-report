# Qwen4-35B-A3B — A Field Report from Real Use

> [한국어](README.md) · **English**
>
> 2026-12-11 · gonni (data and draft: Claude) · period 2026-12-04 – 12-11 (8 days)
> Earlier reports: [A week of building a game with Inkling 2 Mini](https://github.com/gonni/inkling-2-mini-report) · [Rebuilding the game with Qwen4-35B-A3B in a day](https://github.com/gonni/qwen4-35b-a3b-game-report)

From the day Qwen4-35B-A3B was released, we ran it for 8 days as our main LLM on **a single GPU (RTX PRO 5000 48GB)**.
This report collects the test results and production logs from that period to answer: *what is this model good at, what is it bad at, and how far can it go?*
These are not benchmark scores — they are **results from giving it real work**.

---

## At a glance

| | |
| --- | --- |
| **Hardware** | 1× RTX PRO 5000 Blackwell 48GB · 96GB host RAM · vLLM (`vllm/vllm-openai:qwen4`) |
| **Weights** | `primitive-ai/Qwen4-35B-A3B-NVFP4A16` (routed experts in 4-bit, 46.9GB) |
| **Context** | 1,048,576 tokens (model maximum) · KV cache room ≈ 2.24–2.31M tokens |
| **Speed** | single request **≈247 tok/s** · 8 concurrent **≈1,180 tok/s** in total |
| **Long context** | Questions over a **995K-token** code dump: 3/3 correct in 105 s |
| **Production** | **87,680 calls** in 5 days from the research tool "all-seeing-eye", 509M input · 169M output tokens, **99.69%** success |
| **Biggest weakness** | **Chinese words leak into Korean answers** — worse the longer the answer (65–91% of answers in the 10K-token range) |

### Five takeaways

1. **It is fast.** Generation is about 3.7× faster than our previous main model Qwen3.8-27B, and the full 10-question Korean set finished about 12× faster. That is the effect of an MoE that computes only 3B per token, plus MTP (speculative decoding).
2. **1M context really works.** On one GPU, with a million tokens in, it got retrieval, arithmetic and bug fixing all right. Qwen3.8-27B topped out at 262K.
3. **Tool calls and JSON are dependable.** Across 87K production calls there were 0 JSON parse failures; most failures (≈0.3%) were "cut off at the output limit" because thinking ran long.
4. **Korean: "right meaning, wrong script."** Prompts alone do not stop it, so post-processing is mandatory. Pulling out only the leaked words and replacing them through a word→Korean map fixed 99.97% of them.
5. **Hard to trust with judgment or review.** It often gets image defect detection, deciding whether its own work is done, and unit conversion wrong. It works best as a worker that does well-defined jobs fast and in bulk, with the judging left to code or a larger model.

### Strengths and weaknesses

| Strong ● | Fair ◐ | Weak ○ |
| --- | --- | --- |
| Generation speed, concurrency | Coding (implementations with a clear spec) | Korean script purity (Chinese/English leaks) |
| Reading and finding in 1M context | Korean content and style | Factual detail (invents history, place names) |
| Tool calls, JSON schema | Thinking (reasoning) mode — gets cut off when long | Unit conversion, long arithmetic |
| Bulk short classification and extraction | Image input — only pairwise comparison is usable | "Is there a defect?" judgments on images |
| Prefix cache hits (87%) | | Self-checks and completion judgment as an agent |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/en/speed-single-dark.svg">
  <img src="images/en/speed-single.svg" alt="Single-stream generation: Qwen3.8-27B 67, Inkling 2 Mini 143, Qwen4 W4A4 203, Qwen4 W4A16 247 tok/s" width="760">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/en/longctx-dark.svg">
  <img src="images/en/longctx.svg" alt="Time to answer by input length: Qwen4 105 s at 995K tokens, Inkling 685 s at 1.02M, Qwen3.8-27B 290 s at 249K" width="760">
</picture>

---

## Contents

| Chapter | What's in it |
| --- | --- |
| [1. Model architecture and serving](docs/en/01-model-and-serving.md) | What's inside, which build we picked, where the memory goes, how we ran it |
| [2. Speed and long context](docs/en/02-speed-and-long-context.md) | Single and concurrent speed, MTP, prefix cache, 1M-context tests, the cost of thinking |
| [3. Quality: Korean, coding, tools, images](docs/en/03-quality.md) | 10 Korean questions (three models), coding tasks, tool calls and JSON, vision judgments, agent behavior |
| [4. Production: 87K calls in all-seeing-eye](docs/en/04-production-all-seeing-eye.md) | Call statistics, time and failures by task, what we fixed in operation |
| [5. Weaknesses and fixes](docs/en/05-weaknesses-and-fixes.md) | Script leaks, truncation, repetition, arithmetic, judgment — symptoms and remedies |
| [6. Compared with Qwen3.8-27B](docs/en/06-vs-qwen3.8-27b.md) | What improved and what didn't |
| [7. Recipes](docs/en/07-recipes.md) | Settings, call patterns, checklists |

---

## Where we used it

```mermaid
flowchart TB
    subgraph SVC["Services"]
      direction LR
      A["all-seeing-eye<br/>research · knowledge graph · reports"]
      S["Fortune-telling chat<br/>web/app prototypes"]
      M["SoundLab<br/>music prompt enrichment"]
      T["Task map<br/>conversations → task graph"]
    end
    Q["Qwen4-35B-A3B · GPU1 · 1M context"]
    subgraph DEV["Development"]
      direction LR
      O["OpenCode<br/>coding agent"]
      B["Bridge<br/>web agent sessions"]
      G["Game 3D characters<br/>agent · image judging"]
    end
    SVC --> Q
    DEV --> Q
```

```mermaid
gantt
    title Usage history (December 2026, KST)
    dateFormat YYYY-MM-DD
    axisFormat %m/%d
    section Model
    Started on Qwen4 W4A4 build            :done, 2026-12-04, 3d
    Switched to W4A16 build                :active, 2026-12-07, 5d
    section Hardware and ops
    Host RAM ran out → vLLM killed         :crit, 2026-12-05, 1d
    Job queue (gpuq) introduced            :done, 2026-12-05, 1d
    RAM to 96GB, n-gram table back in RAM  :done, 2026-12-06, 1d
    Concurrency limit 16 → 32              :done, 2026-12-08, 1d
    section Work
    Long-context and coding tests, game dev :done, 2026-12-04, 2d
    all-seeing-eye in production           :active, 2026-12-06, 6d
    Fortune chat, task map, Bridge hooked up :done, 2026-12-07, 4d
    Korean 10-question re-test             :milestone, 2026-12-11, 0d
```

---

## Limits of this report

- All numbers come from **one machine and one configuration**. Other GPUs, quantizations or vLLM versions will give different numbers.
- Comparisons with other models (Qwen3.8-27B, Inkling 2 Mini) mix runs of **the same questions on different days**. Questions and hardware were the same; the serving setup was tuned for each model.
- Korean quality was graded by Claude, not by people. With only 10 questions, a 0.5-point difference may be chance.
- Production statistics come from one service (all-seeing-eye). Its prompts, temperatures (0.1–0.7 per task) and task mix are baked into the results.
- The research tool's actual investigations (targets and findings) are not included.
- The tests themselves were in Korean. "Korean quality" and "script leaks" are about Korean output; we did not test other languages.

**Sources:** vLLM startup logs and metrics (`/metrics`), the all-seeing-eye `llm_call` table (87,680 rows) and job logs, results of test scripts (long context, coding, Korean, smoke tests), and READMEs and work logs from each project. Aggregated data and the chart script are in [data/](data/) and [tools/](tools/).
