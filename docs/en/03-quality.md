# 3. Quality: Korean · Coding · Tools · Images

[← 2. Speed and long context](02-speed-and-long-context.md) · [Home](../../README.en.md) · [4. Production →](04-production-all-seeing-eye.md) · [한국어](../03-quality.md)

## 3.1 Ten Korean questions

In November we asked Qwen3.8-27B and Inkling 2 Mini a set of 10 Korean questions. We gave **the same 10 questions** to Qwen4 (W4A16) on 12-11.
Same conditions: temperature 0.6, top_p 0.95, thinking on (default), 8,192-token output limit, graded by Claude.

| Question | Inkling 2 Mini | Qwen3.8-27B | **Qwen4** | Flaws in Qwen4's answer |
| --- | :---: | :---: | :---: | --- |
| Apology email (polite register) | ● | ● | ● | Chinese "客服中心" in the signature, "替换" in the note |
| 3-sentence news summary | ● | ● | ● | — |
| Proverb meanings + workplace examples | ◐ | ● | ● | "别人", "同じ", "workplace" leaked in |
| EN→KO technical translation | ● | ● | ● | Natural, developer-style wording |
| Word problem | ● | ● | ● | One Arabic word in the working; caught and fixed its own mid-step error |
| History (4th king of Joseon) | ○ Munjong | ● | ◐ | Sejong is right. Invented place and general names for the northern frontier campaign, and credited Sejong with other eras' achievements. Several simplified-Chinese words |
| Spelling and spacing correction | ● | ✕ no answer | ◐ | 7 of 8 fixes right. Wrote "몇 일째" instead of the correct "며칠째". Some explanations wrong |
| Explain a code snippet | ● | ● | ● | — |
| Dialogue → meeting minutes | ● | ● | ● | "本次会议" leaked; added something nobody said |
| Acrostic poem on "단풍잎" | ○ | ● | ◐ | The "풍" line starts with "바람이…" — breaks the acrostic rule. "去年", "各自的" leaked |
| **Score** (● 1 · ◐ 0.5) | **7.5** | **9** | **8.5** | |
| **Answers with foreign script** | 0 | 0 | **6 / 10** | |
| **Total time for all 10** | 6 min 48 s | 26 min 49 s | **2 min 10 s** | |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../images/en/ko10-time-dark.svg">
  <img src="../../images/en/ko10-time.svg" alt="Total time for 10 Korean questions: Qwen3.8-27B 1,609 s, Inkling 408 s, Qwen4 130 s" width="760">
</picture>

**How to read this**
- **Content** is about on par with Qwen3.8-27B. The prose is natural and it follows register instructions (polite form, report style) well.
- **Script purity** is clearly worse. 6 of 10 answers contained simplified Chinese, Japanese or Arabic words. Production showed the same thing at scale ([chapter 4](04-production-all-seeing-eye.md), [chapter 5](05-weaknesses-and-fixes.md)).
- It **invents factual detail.** It gets the big picture right (Sejong, the Korean alphabet) and makes up plausible fakes for place names, people and dates — typical of a model with a small trunk (hidden size 2,048), we think.
- **Speed** is overwhelming. Qwen3.8-27B thought for 14 minutes on one email and never answered the spelling item even with a 32K limit. Qwen4 took 8 s and 70 s on the same items.

The raw answers are in [data/ko10_qwen4_20261211.json](../../data/ko10_qwen4_20261211.json).

## 3.2 Coding

### Three tasks with hidden tests (OpenCode, 12-04)

| Task | Result | Time | Notes |
| --- | --- | ---: | --- |
| A. Fix 6 bugs | **Pass** | 17 s | Didn't touch the test files |
| B. Implement a calculator language (from a spec) | Run 1 **fail** → run 2 **52/52** | run 2: 145 s | Run 1 was cut off mid-thinking at 15K tokens and wrote nothing |
| C. Implement a TTL LRU cache | **10/11** | 45 s | Checked every entry for expiry on each insert (O(n)) → timed out on the 200K-item performance test. Missed the spec's "O(1)" requirement |

### In real projects

| Job | What went well | What didn't |
| --- | --- | --- |
| Game scenery elements (contract style) | 5 elements in a little over 2 hours. 10–30 min per contract, one supervisor correction each | — |
| Game 3D characters | — | Rebuilt from scratch four times. The supervisor (Claude) found the cause every time |
| Fortune-telling calendar engine | Screens and flow worked | **Six calculation errors**, e.g. month pillar off by one month, six "ten gods" categories swapped |
| Tests for the fortune-telling app | Tests passed | Wrong values hard-coded as expected results → tests that can't catch the bug |

**Summary:** jobs with clear inputs and right answers (bug fixes, spec implementations, scenery with fixed numbers) are fast and accurate.
For **jobs where it must decide the right answer itself** (traditional calendar math, character quality) it produces plausible wrong output — and even locks that wrong output in with tests.

## 3.3 Tool calls and JSON

| Item | Result |
| --- | --- |
| OpenAI-style tool calls | Passed smoke tests (both builds). 1,626 production calls ended in `tool_calls` |
| Research agent that uses tools repeatedly | 1,754 calls, 100% success (mean input 45K, max 172K tokens) |
| `response_format: json_schema` | Never rejected in production — the fallback that downgrades the schema never fired |
| Regex constraints inside the schema | Work. Without one it returned stubborn words unchanged; with one it returned only Hangul |
| Tool-call errors during game development | 13 of 1,440 (0.9%) |

**Flaw:** it produces JSON whose fields contradict each other. For example, it wrote "matches" in the reason field but left the match-ID field empty or set confidence to 0. We fixed it by **making it write the reason first and having code reject contradictions between fields** ([chapter 5](05-weaknesses-and-fixes.md)).

### Reasoning effort (`reasoning_effort`)

| Value sent | vLLM response |
| --- | --- |
| `low` · `high` · `xhigh` | Accepted |
| `medium` | **400 error** → the client sends `high` instead |
| Off | `chat_template_kwargs: {"enable_thinking": false}` |

## 3.4 Image input (vision)

It accepts images. But usefulness depends entirely on **what you ask**. We tested on back-of-neck captures of a game character's 3D model (12-10, about 2 s per call).

```mermaid
flowchart LR
    A["Is there a defect?<br/>(absolute judgment)"] -->|says yes to 3–4 of 4 items<br/>even on a clean model| X["Unusable"]
    B["Which of the two is better?<br/>(asked twice, order swapped)"] -->|big defect vs clean| O["11/11 correct"]
    B -->|subtle difference| P["Always picks image 2 when swapped<br/>position bias → can't judge"]
```

- **How to use it:** compare against a reference → ask twice with the order swapped and accept only when both answers agree → if they disagree, mark "can't judge" and hand off to a person or a numeric check.
- **A good moment:** from a single close-up photo a user took, it immediately pointed out an "uncanny" face. The larger supervising model had seen the same flaw and moved on. Asked to "just describe what you see, no score", it's useful as a second pair of eyes.
- We never measured it on the same set as earlier models. But Qwen3.8-27B, on a different set (occlusion checks on game screens), scored 0–3/28 when asked to "find anomalies" and 16/28 when asked to "describe only what you see". **How you ask matters more than the model.**

## 3.5 As an agent

Patterns that repeated across hours-long jobs delegated through OpenCode and Bridge.

| Good | Bad |
| --- | --- |
| Explains progress in words (40% of turns; Inkling 0–18%) | Reports are **more optimistic** than the screen ("a column of smoke rises" → actually a band floating in the sky) |
| Knows how to stop when told | **Defers** remaining defects to "later" |
| Reports with numbers attached | **Copies the numbers wrong** (size and vertex count of the previous file in the new file's slot) |
| Fast when there is a contract or spec | When docs and scripts disagree, **follows the script** |
| | Repeats the same check thousands of times (1,653 identical `grep`s among 2,994 tool calls) |
| | **Edits code** even when asked only to review → we added a separate "review only" mode that blocks edit tools |
| | Declared "clean" after one front render → never looked at sides, back or color |

**Summary:** an excellent worker, a poor supervisor. Completion and quality judgments belong to code gates or a larger model.

[Next: 4. Production →](04-production-all-seeing-eye.md)
