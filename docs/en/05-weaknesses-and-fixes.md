# 5. Weaknesses and Fixes

[← 4. Production](04-production-all-seeing-eye.md) · [Home](../../README.en.md) · [6. vs Qwen3.8-27B →](06-vs-qwen3.8-27b.md) · [한국어](../05-weaknesses-and-fixes.md)

Weaknesses that kept showing up across projects, and the remedies that actually worked. The higher in the list, the more often we hit it.

| # | Weakness | How common | One-line fix |
| --- | --- | --- | --- |
| 5.1 | Chinese/Japanese/English words leak into Korean | 65–91% of long answers | Extract only the leaked words → get a map → substitute in code |
| 5.2 | Thinking runs long → truncated or empty answer | 92% of failures | Thinking off by default; generous limits when on |
| 5.3 | Repeating the same phrase (degeneration) | Occasionally in long chat answers | Lower temperature + a repetition-cutting filter |
| 5.4 | Arithmetic and unit conversion errors | Every task that handles numbers | Code does the math; quote source figures verbatim |
| 5.5 | Invents factual detail | Knowledge questions, domain calculations | Facts come from code and data; the LLM only writes |
| 5.6 | JSON fields contradict each other | Verdict-style output | Reason first; code rejects contradictions |
| 5.7 | Can't tell whether an image has a defect | Nearly all absolute judgments | Pairwise vs a reference, asked twice with order swapped |
| 5.8 | Weak self-checks and completion judgment as an agent | Every long job | Completion gates in code or another model |

---

## 5.1 Script leaks

**Symptoms** (examples built from words that actually leaked; Korean text with the foreign word kept as-is)

```text
… 시장 반응은 值得关注 수준이었다.           (simplified Chinese)
… 이 계약은 法人 명의로 同日 체결되었다.       (Sino-Korean words written in Chinese characters)
… 과장도同じ 날카롭게 받아들이더라고요.         (Japanese)
… 거래가 закрыт 상태로 넘어갔다.              (Russian)
… 절차compressed, 그러나 meanwhile 회사는 …    (English)
… 직접 xem                                      (Vietnamese)
```

**Prompts alone don't stop it.** Every service's prompt said "Korean only, no Chinese characters", and the leaks continued.

**What we tried**

| Method | Result | Where |
| --- | --- | --- |
| Forbid it in the prompt | Almost no effect | Everywhere |
| Ask it to "rewrite this sentence in Korean" | **Returns the same sentence unchanged** | early all-seeing-eye |
| Strip leaked characters with a regex | Fast but loses meaning ("法人 명의" → " 명의") | fortune-telling chat (streaming) |
| On leaks, re-ask with a warning at temperature 0.2 | Next answer is usually clean; doubles the time | task map |
| **Extract only the leaked words, ask for a "word → Korean" map, substitute in code** | **40,308 of 40,319 spots fixed (99.97%)**, 0.3 s per call | all-seeing-eye, Bridge |

**The map approach (worked best)**

```mermaid
flowchart LR
    A["Qwen4 answer (JSON)"] --> B["Scan prose fields only<br/>skip name, quote, URL fields"]
    B --> C{"Runs of Han / kana /<br/>Cyrillic etc.?"}
    C -->|none| Z["Use as is"]
    C -->|found| D["Collect each word + its sentence<br/>ask Qwen4 for a map<br/>(thinking off, schema enforced)"]
    D --> E["Code substitutes the words"]
    E --> C
```

```python
# Trimmed-down example — the real code is ko_clean in all-seeing-eye's ase/llm.py
FOREIGN = re.compile("[一-鿿㐀-䶿぀-ヿЀ-ӿ]+")  # Han, kana, Cyrillic …

SCHEMA = {"type": "object", "properties": {"items": {"type": "array", "items": {
    "type": "object",
    "properties": {"word": {"type": "string"},
                   # The regex constraint is the key — without it, stubborn words come back unchanged
                   "ko": {"type": "string", "pattern": "^[가-힣0-9A-Za-z ·]{1,40}$"}},
    "required": ["word", "ko"]}}}, "required": ["items"]}

def fix(text, ask):
    words = sorted(set(FOREIGN.findall(text)))
    if not words:
        return text
    items = [{"word": w, "context": sentence_of(text, w)} for w in words]
    got = ask(SYSTEM_PROMPT, items, schema=SCHEMA, think=False)["items"]
    table = {w: it["ko"] for w, it in zip(words, got)}        # pair by position
    out = FOREIGN.sub(lambda m: table.get(m.group(0), m.group(0)), text)
    return re.sub(r"([가-힣]+)\s*\(\s*\1\s*\)", r"\1", out)  # collapse "기(起)" → "기 (기)" duplicates
```

**Pitfalls**
- Sometimes it returns the `word` field itself converted to Hangul ("间接" → "간접"). **Pair by position, not by the word.**
- Proper names, verbatim quotes and search terms in another language are correct in their original script. Skip them by field name.
- Write the Han range in the regex **as code points (`一`)**. Pasting the literal characters once ended up matching Hangul too after normalization.
- Capitalized English ("Meanwhile") can't be told apart from names, so we don't catch it.

**Not tested:** the weight publisher recommends `temperature 0.7, top_p 0.8, top_k 20, presence_penalty 1.5` with thinking off. We didn't measure whether those settings reduce leaks (we used 0.1–0.7 depending on the task).

## 5.2 Thinking runs long → truncated or empty

**Symptoms**
- On long thinking-on tasks, thinking uses up the output limit and the answer is cut off (92% of all-seeing-eye failures).
- After thinking, the **content is empty** and it ends with `finish_reason=length` (fortune-telling chat, 12-07).
- A coding agent was cut off mid-thinking at 15K tokens and **wrote nothing** (test B, run 1).

**Fix**
1. **Thinking off by default.** For classification, extraction, summarization and chat answers we saw no quality difference.
2. Turn it on only for planning, strategy and review — jobs that "weigh several possibilities".
3. When on, give a generous output limit (3–4× the answer length). On truncation, retry with 1.8×.
4. How to turn it off: `"chat_template_kwargs": {"enable_thinking": false}`. Thinking comes back separately in the response's `reasoning` field.

## 5.3 Repetition (degeneration)

**Symptoms:** "다만, 다만, 다만, …" ("however, however, however …"), the same sentence appearing again, awkward endings.

**Fix (fortune-telling chat)**
- Temperature 0.6 → 0.5, `presence_penalty 0.3`.
- Output filter: cut when a 2–40 character chunk repeats more than 4 times in a row, or when a sentence over 12 characters appears again. While streaming, stop receiving right there.

## 5.4 Arithmetic and unit conversion

**Symptoms**
- In a 926K-token context it found the values exactly, then computed 296.625 × 0.88 as 263.03 (correct: 261.03).
- Treated "120,863 million won = 120.863 billion won" as different figures and **judged a correct claim wrong**.

**Fix:** code does the math. When verifying, also supply the passage where the figure appears **verbatim** in the source, and don't trust arithmetic in the model's prose.

## 5.5 Invents factual detail

**Symptoms**
- Got King Sejong right, then invented plausible place names, general names and other kings' achievements (chapter 3).
- Asked to build a fortune-telling calendar engine, it got **6 calculation rules** wrong (month pillar shifted by a month, six categories swapped), and hard-coded wrong values as expected results in tests, locking in the bugs.

**Fix:** "**Judgment by computation, words by the LLM.**" Code and data produce the list of facts; the LLM writes only from that list. Number each fact and have the answer cite them — that also makes checking easy.

## 5.6 JSON fields contradict each other

**Symptoms:** reason field says "matches the quote in the article", match-ID field empty, confidence 0. The first 8 verdicts were all wrong this way.

**Fix**
- Put the **reason field first** in the schema (write the reason, then fill the rest).
- Contradictions like "reason says match but no ID" are caught by code and re-asked.

## 5.7 Image defect judgment

**Symptoms:** asked "is there a defect?", it says yes even on clean images. On subtle differences, the answer flips with the order of the two images.

**Fix:** **compare pairwise** against a reference, ask **twice** with the order swapped, accept only when both agree. If they disagree, mark "can't judge" and hand off to numeric checks or a person. Asking it to "just describe what you see, no score" makes a useful second pair of eyes ([3.4](03-quality.md#34-image-input-vision)).

## 5.8 As an agent

| Symptom | Fix |
| --- | --- |
| Edits code even when asked only to review | A "review only" mode with edit tools blocked |
| Reports more optimistic than the screen; defers remaining defects | Completion gates judged by code (numbers, tests) or another model |
| Follows the script over the docs | Align script defaults with documented defaults; always include the documented default among the options |
| Repeats the same check thousands of times | Use "notify when done" tools for waiting (rule: no polling loops) |
| Copies numbers from the wrong file | Fill report numbers automatically from tool output |

## 5.9 Operations: host RAM

The n-gram table is pinned in host RAM, so one Qwen4 holds about 37GiB. Combined with a 3D job on the same server, **the kernel killed vLLM** once ([1.4](01-model-and-serving.md#14-where-the-memory-goes)).
Fixes: ① a job queue that reserves RAM too, ② move the table to SSD when RAM is short (`disk_offload`, slower), ③ add RAM.

[Next: 6. vs Qwen3.8-27B →](06-vs-qwen3.8-27b.md)
