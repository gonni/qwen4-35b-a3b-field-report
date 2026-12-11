# 1. Model Architecture and Serving

[← Home](../../README.en.md) · [2. Speed and long context →](02-speed-and-long-context.md) · [한국어](../01-model-and-serving.md)

## 1.1 What's inside

Qwen4-35B-A3B is an MoE model with **35B parameters in total, of which about 3B are actually computed per token**.
On top of that it carries a large **n-gram embedding table (20B)**, an **MTP layer (2B)** and an **image encoder**. (Values from `config.json` and the weight publisher's model card.)

```mermaid
flowchart TB
    IN["Input tokens · images"] --> EMB["Token embeddings"]
    IN --> NG["n-gram embedding table<br/>20B · FP8 · kept in host RAM"]
    IN --> VIS["Image encoder<br/>27 blocks"]
    EMB --> L
    NG --> L
    VIS --> L
    subgraph L["40 layers (each: 8 of 256 experts + 1 shared expert)"]
      direction LR
      LA["30 linear-attention layers<br/>Gated DeltaNet"]
      SA["10 sparse-attention layers<br/>1 in every 4 · an indexer picks 2,048 positions"]
    end
    L --> HEAD["Output"]
    L --> MTP["MTP layer<br/>drafts the next 3 tokens"]
```

| Item | Value | In plain words |
| --- | --- | --- |
| Layers | 40 (30 linear + 10 sparse attention) | Most layers use fixed memory regardless of context length → **why 1M context fits on one GPU** |
| Experts | 8 of 256 per layer + 1 shared | Holds 35B but computes only 3B → **fast** |
| Hidden size | 2,048 | A small trunk — our guess at why factual detail is weak |
| n-gram embedding table | 20B, 3-gram, FP8 | A big table that memorizes frequent character sequences. Lives in **host RAM, not on the GPU** |
| MTP | 1 layer, 3-token drafts | Emits about 2.4 tokens per step on average (chapter 2) |
| Context | 1,048,576 | The trained limit, unchanged |
| Images / video | Accepted as input | Judgment quality in chapter 3 |

## 1.2 Which build we picked

The official BF16 release is 113.6GB and does not fit on one 48GB card. We used two community quantizations in turn.

| | W4A4 (12-04 – 12-06) | **W4A16 (12-07 – now)** |
| --- | --- | --- |
| Weights | `primitive-ai/Qwen4-35B-A3B-NVFP4` | `primitive-ai/Qwen4-35B-A3B-NVFP4A16` |
| What's 4-bit | Expert weights + activations | Expert weights only (activations stay BF16) |
| Size | 46.9GB | 46.9GB |
| Drift vs BF16 (publisher's numbers) | +35.6 ×10⁻³ nats/token · top-1 agreement 93.5% | **+20.5** · **94.5%** |
| Single-request speed (our machine) | 203 tok/s | **247 tok/s** |
| 8 concurrent, total | 1,025 tok/s | **1,178 tok/s** |
| "Who was the 4th king of Joseon?" | Taejong (wrong), 986 thinking tokens · 7.7 s | **Sejong (right)**, 230 thinking tokens · 1.9 s |

Same size, yet W4A16 was both more accurate and faster. On this hardware, W4A16 is the obvious choice.

> The swap was a one-line change of the model path in the compose file. The API model name (`qwen4-35b-a3b`) stayed the same, so no client had to change. However, the all-seeing-eye worker always holds 12 connections, so we stopped that worker first (stopping it returns in-flight jobs to the queue). Download 4 min 30 s, startup 132 s.

## 1.3 Serving configuration

```yaml
image: vllm/vllm-openai:qwen4           # dedicated vLLM image for Qwen4
command:
  - --model=primitive-ai/Qwen4-35B-A3B-NVFP4A16
  - --served-model-name=qwen4-35b-a3b
  - --trust-remote-code
  - --max-model-len=1048576               # model maximum
  - --max-num-seqs=32                     # 16 → 32 on 12-08
  - --gpu-memory-utilization=0.92
  - --kv-cache-dtype=nvfp4                # the KV format Qwen trained with
  - --attention-config.indexer_kv_dtype=fp8
  - --reasoning-parser=qwen4              # thinking goes to the `reasoning` field
  - --tool-call-parser=qwen4
  - --enable-auto-tool-choice
  - --speculative-config={"method":"mtp","num_speculative_tokens":3}
```

| Setting | Why |
| --- | --- |
| `max-model-len 1048576` | Shrinking it gains almost nothing. KV room is set by leftover VRAM, not by request length |
| `max-num-seqs 32` | all-seeing-eye uses 24 at once; the other 8 are left for other services |
| `kv-cache-dtype nvfp4` | The format the model was trained with, so no quality loss, and twice the room of fp8 |
| MTP 3 | Big boost to single-request speed (chapter 2). Small VRAM cost |
| Restart policy `no` | A person brings it up after a reboot. Day-to-day stop/start is handled by the job queue (1.5) |

## 1.4 Where the memory goes

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../images/en/memory-dark.svg">
  <img src="../../images/en/memory.svg" alt="Of 47.8GiB GPU1 VRAM: weights 24.8, KV cache 16.6, other 2.1. Of 91.9GiB host RAM: n-gram table 20.5, other Qwen4 16.5" width="760">
</picture>

- **VRAM is plentiful.** Weights 24.8GiB plus KV 16.6GiB is 43.5GiB. 16.6GiB of KV is room for about 2.24M tokens — two 1M requests fit at once.
- **Host RAM runs out first.** The n-gram table is loaded as pinned memory and cannot be swapped. A single Qwen4 holds about 37GiB of RAM.

### A RAM incident and the fixes

```mermaid
flowchart LR
    A["Qwen4<br/>~31–37GB of RAM pinned"] --> C{"60GB host RAM<br/>267MB available"}
    B["3D job on the same server<br/>~22GB of RAM"] --> C
    C -->|"12-05 05:38"| D["Kernel OOM killer<br/>terminates vLLM"]
    D --> E["Move table to SSD<br/>disk_offload"]
    D --> F["Job queue gpuq<br/>reserves VRAM + RAM together"]
    E --> G["12-06 RAM upgraded to 96GB<br/>table back in RAM"]
    F --> G
```

| n-gram table location | Qwen4 RAM | Speed |
| --- | --- | --- |
| Host RAM (default `cpu_offload`) | ≈37GiB | baseline |
| SSD (`disk_offload`) | ≈5GiB + reclaimable page cache | prefill ≈35% slower, generation 16–20% slower, stalls when the cache is cold |

**Lesson:** if you run this model on a server that also does other heavy work, **budget host RAM before VRAM**. On a 64GB server, moving the table to SSD is the safe choice; with 96GB or more, keeping it in RAM is faster.

## 1.5 How we operated it

Every GPU job goes through a job queue (gpuq). Qwen4 is a "resident service" the queue knows about.

```mermaid
sequenceDiagram
    participant J as Big job (needs all of GPU1)
    participant Q as Job queue gpuq
    participant V as Qwen4 (vLLM)
    participant U as User
    J->>Q: submit (VRAM 40GB, RAM 28GB)
    Q->>U: waiting for approval
    U->>Q: approve
    Q->>V: wait up to 90 s for in-flight requests
    Q->>V: stop
    Q->>J: run
    J-->>Q: done
    Q->>V: restart after 20 s of quiet (≈40 s)
    Note over V: total downtime ≈95 s (measured)
```

- Small GPU0 jobs (images, small 3D props) run alongside Qwen4. Even under a GPU0 load of 10GB VRAM + 20GB RAM, Qwen4 did not slow down.
- Services using Qwen4 treat "Qwen4 is down" as **deferral, not failure** (all-seeing-eye defers LLM jobs, keeps collecting, and resumes when the model is back).
- Under sustained load GPU1 sits at its power limit (300W) and reached 85°C (observed 12-11). It's a blower card, so temperature is worth watching.

[Next: 2. Speed and long context →](02-speed-and-long-context.md)
