# 7. 쓰는 법 요약

[← 6. Qwen3.8-27B와 비교](06-vs-qwen3.8-27b.md) · [처음으로](../README.md) · [English](en/07-recipes.md)

8일 동안 정착한 설정과 호출 방식을 한곳에 모았습니다.

## 7.1 서빙 체크리스트

- [ ] 가중치는 **W4A16 판**(`…-NVFP4A16`). 같은 크기에 더 정확하고 더 빠르다
- [ ] `--kv-cache-dtype nvfp4` + `--attention-config.indexer_kv_dtype fp8`
- [ ] `--speculative-config '{"method":"mtp","num_speculative_tokens":3}'`
- [ ] `--reasoning-parser qwen4 --tool-call-parser qwen4 --enable-auto-tool-choice`
- [ ] `--max-num-seqs`는 실제 동시 사용자 수 + 여유 (우리는 32)
- [ ] **본체 RAM 계산**: n-gram 표 약 20.5GB가 고정 메모리. Qwen4 전체 약 37GiB. 모자라면 표를 SSD로
- [ ] 모델 교체·재시작 전에 **LLM을 쓰는 상시 작업기부터 멈춘다**(연결을 쥐고 있다)
- [ ] 같은 서버에서 무거운 일을 돌린다면 VRAM과 RAM을 함께 예약하는 작업 줄을 둔다

## 7.2 호출 기본형

```bash
curl -s http://<서버>:8001/v1/chat/completions -H 'Content-Type: application/json' -d '{
  "model": "qwen4-35b-a3b",
  "messages": [
    {"role": "system", "content": "<고정 지시문 — 맨 앞에 두면 접두사 캐시가 87% 적중>"},
    {"role": "user",   "content": "<바뀌는 입력>"}
  ],
  "temperature": 0.3,
  "max_tokens": 4096,
  "chat_template_kwargs": {"enable_thinking": false},
  "response_format": {"type": "json_schema",
                      "json_schema": {"name": "out", "schema": {"type": "object", "properties": {}}}}
}'
```

| 일의 종류 | 생각 | 온도 | 출력 한도 | 메모 |
| --- | :---: | :---: | --- | --- |
| 분류·선별 | 끔 | 0.2 | 짧게 | 가장 빠르고 섞임도 적다(6%) |
| 문서 → JSON 추출 | 끔 | 0.2 | 16k | 섞임 41% → 고치기 필수 |
| 사람이 읽는 상담·설명 | 끔 | 0.5 | 짧게 | 반복 자르기 필터 |
| 계획·전략·검토 | **켬** | 0.4~0.7 | 24k~48k | 잘리면 한도 1.8배로 재시도 |
| 도구를 쓰는 조사원 | 켬 | 0.4 | 12k | 입력 수만~17만 토큰도 무난 |
| 대응표(언어 섞임 고치기) | 끔 | 0.1 | 짧게 | 스키마에 정규식 제약 |

- 생각 강도는 `reasoning_effort` = `low` · `high` · `xhigh`. **`medium`은 400 오류**.
- 생각은 응답의 `message.reasoning` 칸으로 따로 온다.

## 7.3 출력 뒤처리 (한국어 서비스라면 필수)

```mermaid
flowchart LR
    A["Qwen4 답"] --> B{"JSON인가"}
    B -->|예| C["서술 칸에서<br/>외국 문자 덩어리 찾기"]
    B -->|아니오, 실시간 글| F["외국 문자 지우기<br/>+ 반복 자르기"]
    C -->|있음| D["대응표 받아<br/>코드가 바꿔 넣기"]
    C -->|없음| E["사용"]
    D --> E
    F --> E
```

자세한 방법은 [5.1](05-weaknesses-and-fixes.md#51-언어-섞임).

## 7.4 맡겨도 되는 일 · 맡기면 안 되는 일

| 맡겨도 된다 | 조건을 달고 | 맡기지 않는다 |
| --- | --- | --- |
| 대량 분류·추출·요약 | 한국어 글 — 뒤처리와 함께 | 그림 결함 유무 판정 |
| 긴 문서·코드에서 찾기 | 수치 — 계산은 코드가 | 자기 작업의 완료·품질 판정 |
| 명세가 분명한 코딩 | 둘 비교 그림 판정 — 순서 바꿔 두 번 | 정답을 스스로 정해야 하는 전문 계산(역법 등) |
| 도구를 쓰는 검색·조사 | 지식 답 — 준 자료 안에서만 | 시험 코드의 정답값 정하기 |

## 7.5 문제가 생기면

| 증상 | 먼저 볼 곳 |
| --- | --- |
| 답이 비어 있음 | `finish_reason`이 `length`인가 → 생각을 끄거나 한도를 늘림 |
| 한자·영어가 섞임 | 정상(모델 특성). 뒤처리가 돌았는지 |
| 같은 말 반복 | 온도·`presence_penalty`, 반복 자르기 필터 |
| 갑자기 연결 거부 | 서버가 다른 작업 때문에 내려갔는가(작업 줄 상태). 쓰는 쪽은 실패 말고 「미룸」으로 |
| 동시 처리가 생각보다 느림 | 쓰는 쪽이 다른 자원(예: 임베딩)을 기다리며 LLM 자리를 잡고 있지 않은가 |
| 서버가 통째로 죽음 | 본체 RAM — 커널 OOM 기록 |

[처음으로](../README.md) · [8. Qwen4 답에서 한자를 없애는 법 →](08-hanja-cleanup-deep-dive.md)
