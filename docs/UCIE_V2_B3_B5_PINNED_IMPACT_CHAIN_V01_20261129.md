# UCIE V2 B3-B5 증거 개정 영향 연결 — 엔진 수락 계약 V01

PROJECT=UCIE | WORKROOM=UCIE통합개발방 | 개발 상태=DRAFT_REVIEW_ONLY
범위=기존 B1 캡슐 ↔ B3 근거 변경 선언 ↔ B4 원리/SkillBook ↔ B5 고정 평가 과제
본 문서는 새 소스 수집, 고객 코드 점검, UI 문구 개편 또는 상용 배포 지시가 아닙니다.

## 현재 문제와 이번 구현

기존에는 B1/B2의 Python·Git 고정 사례와 B4 원리 SkillBook, B3의 영향 검토, B5의 3방식 비교가 개별적으로 동작했습니다. 따라서 특정 공식 문서가 바뀌었다는 제안이 들어와도 어떤 캡슐과 SkillBook, 평가 과제가 함께 재검토 대상인지 일괄 확인하기 어려웠습니다.

신규 읽기 전용 `src/ucie_miner/b3_b4_b5_impact_chain_v01.py`는 기존 네 엔진의 내용을 새로 복제하지 않고 실제 함수에서 불러옵니다.

1. `build_pinned_b1_capsules()` — 현재 Python/Git 근거 캡슐의 source_id, tag, SHA, capsule_id 확보.
2. `build_transfer_hypothesis()`·`build_b4_skillbook()` — 원리·원본 출처·미승인 SkillBook 초안 확인.
3. `build_b5_study_plan()` — 같은 사례·캡슐·태그·SHA를 참조하는 평가 과제인지 검사.
4. `propose_affected_retests()` — 선언된 변경에 대해서만 기존 B4 영향 계산 사용.
5. 변경된 소스에만 첫 번째 개별 재시험 계획, 공통 B4·B5 검증에만 공유 재시험 계획을 제안. 실제 실행은 별도 게이트.
6. 결과의 원천 SHA, 가상 최신 SHA, 원리/SkillBook/B5 계획 SHA와 제안 SHA를 연결해 결정론적 영수증 생성.

**핵심 구분:** 사용자가 입력한 SHA 또는 tag가 기준과 다르다는 사실만 알 수 있습니다. 그것이 *공식 사이트가 실제 업데이트되었다는 증명*은 아닙니다. 해당 입력은 인증되지 않은 선언이며 바뀌지 않았다는 선언도 현행 버전을 보증하지 않습니다.

## 세 종류의 입력을 절대 혼동하지 않기

| 입력 | 출력 | 실제 의미 |
|---|---|---|
| 없음 | 2건 모두 NOT_REPORTED_UNKNOWN | 공식 변경 확인 안 했음 |
| Python SHA 또는 tag 차이 선언 | Python 캡슐/B5 평가 보류 + 해당 개별시험과 공통시험 제안 | **가상 변경** 또는 미인증 선언에 대한 제안 |
| Git SHA 또는 tag 차이 선언 | Git 캡슐/B5 평가 보류 + 해당 개별시험과 공통시험 제안 | 독립 검증 전에는 실제 적용 불가 |
| 원본과 같은 SHA·tag 선언 | DECLARED_SAME_PIN_NOT_UPSTREAM_VERIFIED | 변경 없음을 독립 인증한 것이 아님 |
| 존재하지 않는 source_id·부정확한 원본 SHA·중복·검증완료 자칭 | FAIL_CLOSED | 잘못된 소스/승인 위조 거부 |

입력은 공식 공개 Python `doc:python/cpython`과 Git `doc:git/git` 이 두 고정 문서 사례에만 적용됩니다. 다른 네트워크/소스/API를 자동 등록하지 않습니다.

## 코드·시험 범위

- `src/ucie_miner/b3_b4_b5_impact_chain_v01.py`: 연결, 출처 정합성, 최소 영향 재시험 목록, B5 영향 보류, 불확실성·승인 상태.
- `tests/test_b3_b4_b5_impact_chain_v01.py`: 실제 B1/B4/B5 핀 결합, Python 단독/Git 단독/양쪽 변경, 태그만 바뀐 경우, 빈 관측, 위조된 출처/권리/검증 주장, 누락과 중복, 결정론.
- `scripts/ucie_v2_b3_b5_impact_preview_v01.py`: stdin 최대 8192바이트 또는 UCIE가 작성한 가상 변경 시나리오. 외부 코드/파일 경로/실제 작업 저장소 입력 불허.
- `tests/test_ucie_v2_b3_b5_impact_cli_v01.py`: 무관/중복/NaN/초과/손상 입력과 합성 출력 표시 시험.

## PC에서 직접 실행할 수 있는 격리 예시

이 기능이 검증된 새 브랜치를 분리 복제한 후, 해당 폴더에서 아래 세 명령을 직접 사용할 수 있습니다. 기존 D:\UCIE를 변경하지 않으며, `PYTHONPATH`는 그 복제본의 src로 한정합니다.

```powershell
$env:PYTHONPATH = Join-Path (Get-Location) 'src'
py -3.15 scripts/ucie_v2_b3_b5_impact_preview_v01.py
py -3.15 scripts/ucie_v2_b3_b5_impact_preview_v01.py --synthetic python-tag
py -3.15 scripts/ucie_v2_b3_b5_impact_preview_v01.py --synthetic both-digest
```

첫 번째는 실제 관측 0건, 두 번째/세 번째는 **UCIE 자체 합성 예제일 뿐**입니다. 명령어는 수집 스케줄이나 라이브 DB를 변경하지 않습니다. `--stdin`은 별도 검증한 리스트 JSON의 범위 제한된 입력만 읽고, 입력 원문을 영수증에 반사하지 않습니다.

## 검수와 출시 보류 조건

- 코드·자동시험은 이 브랜치에 대한 **실제 CI 수신증이 확인되기 전에는 PASS로 기재 금지**.
- 현재 연결은 원본 B4 SkillBook 초안을 새로 출판하거나 자동 수정하지 않습니다. 해당 원본의 `capsule_ids=[]` 상태도 유지합니다. 신규 모듈은 검토에 필요한 근거 연결을 **도출**한 것입니다.
- 공식 upstream 진짜 개정, 새 개정판에 맞춘 실제 시험, 독립 QA, 고객 라이선스/재배포권, 서명·배포, 상용 B6, 일반 도구 기준과 실제 B5 사용자 성과는 모두 미승인/미측정입니다.
- PR #402 검수 화면의 어려운 문구는 사용자 결정에 따라 **상용 버전 준비 시 일괄 개선**합니다. 본 기능 개발에서는 손대지 않습니다.
- 기존 V04, D:\UCIE 원본 미커밋 코드, 운영 DB·작업 스케줄·C40/Tunnel과 다른 프로젝트 자산은 일절 변경하지 않습니다.

## 다음 큰 단계

본 연결의 검증 뒤에는 제안된 재시험 목록 중 **실제로 인증된 공개 수정 증거**만 독립 검토하고, UCIE 자체 격리 실험을 통과한 경우에 한해 B4 원리·SkillBook 개정 *후보*를 만듭니다. 예전 평가 결과는 버전 고정 상태로 보존하고 무단 재활용하지 않습니다. 소유자 출시 게이트는 여전히 별도입니다.
