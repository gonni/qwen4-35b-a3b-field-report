# 7. Recipes

[← 6. vs Qwen3.8-27B](06-vs-qwen3.8-27b.md) · [Home](../../README.en.md) · [한국어](../07-recipes.md)

The settings and call patterns we settled on over 8 days, in one place.

## 7.1 Serving checklist

- [ ] Use the **W4A16 build** (`…-NVFP4A16`). Same size, more accurate, faster
- [ ] `--kv-cache-dtype nvfp4` + `--attention-config.indexer_kv_dtype fp8`
- [ ] `--speculative-config '{"method":"mtp","num_speculative_tokens":3}'`
- [ ] `--reasoning-parser qwen4 --tool-call-parser qwen4 --enable-auto-tool-choice`
- [ ] `--max-num-seqs` = real concurrent users + headroom (we use 32)
- [ ] **Budget host RAM**: the n-gram table pins ≈20.5GB; all of Qwen4 ≈37GiB. If short, move the table to SSD
- [ ] Before swapping models or restarting, **stop always-on workers that use the LLM** (they hold connections)
- [ ] If heavy jobs share the server, put a job queue in front that reserves VRAM and RAM together

## 7.2 Basic call

```bash
curl -s http://<server>:8001/v1/chat/completions -H 'Content-Type: application/json' -d '{
  "model": "qwen4-35b-a3b",
  "messages": [
    {"role": "system", "content": "<fixed instructions — keep them first and the prefix cache hits 87%>"},
    {"role": "user",   "content": "<the part that changes>"}
  ],
  "temperature": 0.3,
  "max_tokens": 4096,
  "chat_template_kwargs": {"enable_thinking": false},
  "response_format": {"type": "json_schema",
                      "json_schema": {"name": "out", "schema": {"type": "object", "properties": {}}}}
}'
```

| Kind of job | Thinking | Temp | Output limit | Notes |
| --- | :---: | :---: | --- | --- |
| Classification, triage | off | 0.2 | short | Fastest, fewest leaks (6%) |
| Document → JSON extraction | off | 0.2 | 16k | 41% leak → fix-up mandatory |
| Chat and explanations people read | off | 0.5 | short | Repetition-cutting filter |
| Planning, strategy, review | **on** | 0.4–0.7 | 24k–48k | On truncation retry with 1.8× |
| Research agent with tools | on | 0.4 | 12k | Inputs of tens of thousands up to 170K tokens are fine |
| Word map (leak fix-up) | off | 0.1 | short | Regex constraint in the schema |

- Reasoning effort: `reasoning_effort` = `low` · `high` · `xhigh`. **`medium` returns a 400 error.**
- Thinking comes back separately in `message.reasoning`.

## 7.3 Post-processing (mandatory for Korean services)

```mermaid
flowchart LR
    A["Qwen4 answer"] --> B{"JSON?"}
    B -->|yes| C["Find foreign-script runs<br/>in prose fields"]
    B -->|no, streaming text| F["Strip foreign script<br/>+ cut repetition"]
    C -->|found| D["Get a word map<br/>code substitutes"]
    C -->|none| E["Use"]
    D --> E
    F --> E
```

Details in [5.1](05-weaknesses-and-fixes.md#51-script-leaks).

## 7.4 What to delegate and what not

| Delegate | Delegate with conditions | Don't delegate |
| --- | --- | --- |
| Bulk classification, extraction, summarization | Korean text — with post-processing | "Is there a defect?" on images |
| Finding things in long documents and code | Numbers — code does the math | Judging whether its own work is done or good |
| Well-specified coding | Pairwise image comparison — asked twice, order swapped | Domain calculations where it must decide the right answer (calendars, etc.) |
| Search and research with tools | Knowledge answers — only from supplied material | Choosing expected values for tests |

## 7.5 When something goes wrong

| Symptom | Check first |
| --- | --- |
| Empty answer | Is `finish_reason` `length`? → turn thinking off or raise the limit |
| Chinese characters or English mixed in | Expected (a trait of the model). Did post-processing run? |
| Same phrase repeated | Temperature, `presence_penalty`, repetition filter |
| Sudden connection refused | Was the server taken down for another job (job queue state)? Clients should defer, not fail |
| Concurrency slower than expected | Is a client holding an LLM slot while waiting on another resource (e.g. embeddings)? |
| Whole server died | Host RAM — kernel OOM log |

[Home](../../README.en.md)
