# 1. 모델 구조와 서빙 설정

[← 처음으로](../README.md) · [2. 속도와 긴 맥락 →](02-speed-and-long-context.md) · [English](en/01-model-and-serving.md)

## 1.1 무엇이 들어 있나

Qwen4-35B-A3B는 **전체 35B, 한 토큰에 실제로 계산하는 것은 약 3B**인 MoE 모델입니다.
여기에 큰 **n-gram 임베딩 표(20B)** 와 **MTP 층(2B)**, **그림 인코더**가 붙어 있습니다. (값은 `config.json`과 가중치 배포처의 모델 카드 기준)

```mermaid
flowchart TB
    IN["입력 토큰 · 그림"] --> EMB["토큰 임베딩"]
    IN --> NG["n-gram 임베딩 표<br/>20B · FP8 · 본체 RAM에 둠"]
    IN --> VIS["그림 인코더<br/>27블록"]
    EMB --> L
    NG --> L
    VIS --> L
    subgraph L["40층 (층마다 전문가 256개 중 8개 + 공용 전문가 1개)"]
      direction LR
      LA["선형 어텐션 30층<br/>Gated DeltaNet"]
      SA["희소 어텐션 10층<br/>4층마다 1층 · 인덱서가 2,048개 골라 봄"]
    end
    L --> HEAD["출력"]
    L --> MTP["MTP 층<br/>다음 토큰 3개를 미리 추측"]
```

| 항목 | 값 | 쉽게 말하면 |
| --- | --- | --- |
| 층 | 40 (선형 30 + 희소 어텐션 10) | 대부분의 층은 맥락 길이와 상관없이 일정한 메모리만 쓴다 → **1M 맥락이 GPU 한 장에 들어가는 이유** |
| 전문가 | 층마다 256개 중 8개 + 공용 1개 | 35B를 다 들고 있지만 계산은 3B만 → **빠르다** |
| 은닉 크기 | 2,048 | 작은 몸통. 지식의 세부가 약한 이유로 추정 |
| n-gram 임베딩 표 | 20B, 3-gram, FP8 | 자주 나오는 글자 묶음을 미리 외워 둔 큰 표. **GPU가 아니라 본체 RAM**에 둔다 |
| MTP | 1층, 3토큰 추측 | 한 번에 평균 2.4토큰을 낸다(2장) |
| 맥락 | 1,048,576 | 모델 학습 한계 그대로 |
| 그림·동영상 | 입력 가능 | 그림 판정 품질은 3장 |

## 1.2 어떤 판을 골랐나

Qwen 공식 BF16은 113.6GB라 48GB 한 장에 들어가지 않습니다. 커뮤니티 양자화 판 두 가지를 차례로 썼습니다.

| | W4A4 (12-04 ~ 12-06) | **W4A16 (12-07 ~ 지금)** |
| --- | --- | --- |
| 가중치 | `primitive-ai/Qwen4-35B-A3B-NVFP4` | `primitive-ai/Qwen4-35B-A3B-NVFP4A16` |
| 4비트로 줄인 곳 | 전문가 층 가중치 + 활성값 | 전문가 층 가중치만 (활성값은 BF16) |
| 크기 | 46.9GB | 46.9GB |
| BF16 대비 어긋남(배포처 측정) | +35.6 ×10⁻³ nats/토큰 · 첫 후보 일치 93.5% | **+20.5** · **94.5%** |
| 한 요청 속도(우리 장비) | 203토큰/초 | **247토큰/초** |
| 동시 8개 합계 | 1,025토큰/초 | **1,178토큰/초** |
| 「조선 4대 왕은?」 | 태종(틀림), 생각 986토큰 · 7.7초 | **세종(맞음)**, 생각 230토큰 · 1.9초 |

같은 크기인데 W4A16이 더 정확하고 더 빨랐습니다. 이 장비에서는 고민할 것 없이 W4A16입니다.

> 교체는 compose 파일의 모델 경로 한 줄만 바꿨습니다. API 모델 이름(`qwen4-35b-a3b`)은 그대로라 쓰는 쪽은 고칠 것이 없었습니다. 다만 신의눈 작업기가 연결 12개를 늘 붙잡고 있어서, 교체 전에 그 작업기부터 멈췄습니다(멈추면 하던 작업을 줄로 되돌림). 다운로드 4분 30초, 기동 132초.

## 1.3 서빙 설정

```yaml
image: vllm/vllm-openai:qwen4           # Qwen4 전용 vLLM 이미지
command:
  - --model=primitive-ai/Qwen4-35B-A3B-NVFP4A16
  - --served-model-name=qwen4-35b-a3b
  - --trust-remote-code
  - --max-model-len=1048576               # 모델 최대
  - --max-num-seqs=32                     # 12-08에 16 → 32
  - --gpu-memory-utilization=0.92
  - --kv-cache-dtype=nvfp4                # Qwen이 학습한 KV 형식
  - --attention-config.indexer_kv_dtype=fp8
  - --reasoning-parser=qwen4              # 생각은 응답의 reasoning 칸으로
  - --tool-call-parser=qwen4
  - --enable-auto-tool-choice
  - --speculative-config={"method":"mtp","num_speculative_tokens":3}
```

| 설정 | 고른 이유 |
| --- | --- |
| `max-model-len 1048576` | 1M을 줄여도 얻는 것이 거의 없다. KV 자리는 요청 길이가 아니라 남은 VRAM이 정한다 |
| `max-num-seqs 32` | 신의눈이 동시 24개를 쓰고, 나머지 8개를 다른 서비스 몫으로 남겼다 |
| `kv-cache-dtype nvfp4` | 모델이 학습한 형식이라 품질 손해가 없고, fp8보다 자리가 두 배 |
| MTP 3 | 한 요청 속도가 크게 오른다(2장). VRAM 비용은 작다 |
| 재시작 정책 `no` | 재부팅 뒤에는 사람이 올린다. 평소 내리고 올리는 일은 작업 줄(1.5절)이 맡는다 |

## 1.4 메모리를 어디에 쓰나

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../images/memory-dark.svg">
  <img src="../images/memory.svg" alt="GPU1 VRAM 47.8GiB 중 가중치 24.8, KV 캐시 16.6, 기타 2.1. 본체 RAM 91.9GiB 중 n-gram 표 20.5, 그 밖 Qwen4 16.5" width="760">
</picture>

- **VRAM은 넉넉합니다.** 가중치 24.8GiB에 KV 16.6GiB를 얹어도 43.5GiB. KV 16.6GiB가 약 224만 토큰 자리라, 1M 요청 두 개가 동시에 들어갑니다.
- **본체 RAM이 먼저 모자랍니다.** n-gram 표가 고정(pinned) 메모리로 올라가 스왑도 안 됩니다. Qwen4 하나가 RAM 약 37GiB를 쥡니다.

### RAM 사고와 대책

```mermaid
flowchart LR
    A["Qwen4<br/>RAM 약 31~37GB 고정"] --> C{"본체 RAM 60GB<br/>가용 267MB"}
    B["같은 서버의 3D 작업<br/>RAM 약 22GB"] --> C
    C -->|"12-05 05:38"| D["커널이 vLLM 강제 종료<br/>(OOM)"]
    D --> E["표를 SSD로<br/>disk_offload"]
    D --> F["작업 줄 gpuq<br/>VRAM + RAM 함께 예약"]
    E --> G["12-06 RAM 96GB 증설<br/>표를 다시 RAM으로"]
    F --> G
```

| n-gram 표 위치 | Qwen4 RAM | 속도 |
| --- | --- | --- |
| 본체 RAM (기본 `cpu_offload`) | 약 37GiB | 기준 |
| SSD (`disk_offload`) | 약 5GiB + 회수 가능한 파일 캐시 | 입력 처리 약 35% 느림, 생성 16~20% 느림, 캐시가 식으면 멈칫 |

**교훈:** 이 모델을 다른 무거운 일과 한 서버에서 돌린다면 **VRAM보다 본체 RAM을 먼저 계산**해야 합니다. 64GB 서버라면 표를 SSD로 옮기는 것이 안전하고, 96GB 이상이면 RAM에 두는 편이 빠릅니다.

## 1.5 운영 구조

GPU를 쓰는 모든 일은 작업 줄(gpuq)을 거칩니다. Qwen4는 그 줄이 아는 「상주 서비스」입니다.

```mermaid
sequenceDiagram
    participant J as 큰 작업 (GPU1 전체 필요)
    participant Q as 작업 줄 gpuq
    participant V as Qwen4 (vLLM)
    participant U as 사용자
    J->>Q: 넣기 (VRAM 40GB, RAM 28GB)
    Q->>U: 승인 대기
    U->>Q: 승인
    Q->>V: 처리 중 요청이 끝나길 최대 90초 기다림
    Q->>V: 내림
    Q->>J: 실행
    J-->>Q: 끝
    Q->>V: 20초 조용하면 되살림 (약 40초)
    Note over V: 끊긴 시간 모두 약 95초 (실측)
```

- GPU0의 작은 작업(그림·소품 3D)은 Qwen4를 띄운 채로 함께 돕니다. GPU0 VRAM 10GB + RAM 20GB 부하 중에도 Qwen4 속도는 떨어지지 않았습니다.
- Qwen4를 쓰는 서비스는 「Qwen4가 내려가 있음」을 실패가 아니라 **미룸**으로 처리합니다(신의눈: LLM 작업은 미루고 수집은 계속, 올라오면 이어 감).
- 장시간 부하에서 GPU1은 전력 한도(300W)에 붙고 85℃까지 올랐습니다(12-11 관찰). 블로워형 카드라 온도를 지켜볼 만합니다.

[다음: 2. 속도와 긴 맥락 →](02-speed-and-long-context.md)
