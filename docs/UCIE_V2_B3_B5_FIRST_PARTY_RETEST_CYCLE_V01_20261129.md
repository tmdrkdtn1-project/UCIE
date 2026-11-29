# UCIE V2 B3~B5 first-party retest and SkillBook revision worksheet V01

PROJECT=UCIE ONLY | WORKROOM=UCIE통합개발방 | OWNER_V04=UNCHANGED
상태: 소스 검토·합성 시험용 Draft / 고객 배포 및 실제 공개 출처 개정 인증 미실시

## 새 기능의 정확한 범위

기존 PR #403의 `plan_pinned_impact_chain`을 사용해 Python scandir·Git porcelain에 연결된 **현재 고정 소스 ID/버전/SHA·캡슐·B5 과제**를 읽기 전용으로 검증한다. 외부에서 들어온 변경 선언은 실제 공식 변경이 아니라 비인증 입력이다. 소스 자체가 미보고라면 `NOT_REPORTED_UNKNOWN` 상태를 유지한다.

변경 선언이 있더라도 기본 실행은 **영향 분석만 수행**하며 재시험은 실행하지 않는다. `--run-synthetic-probes`를 명시했을 때만 해당 사례의 **기존 UCIE 직접 작성 레시피**에 대해 완전 격리 합성 시험을 실행한다.

- **Python**: 기존 `evaluate_skillbook_scandir()`를 재사용해 자체 임시 디렉터리에서 9개 양성/음성 확인. 운영 사용자 폴더·다른 프로젝트는 스캔하지 않음.
- **Git**: 기존 `demonstrate_in_memory_consumer()`를 재사용해 메모리의 가짜 porcelain-v1 바이트 4건을 해석하고 입력 예산 거부를 확인. 추가 4개 부정시험(NUL 누락, 부모 경로, 잘못된 XY, 예산 초과). 실제 `git` 프로세스·실제 저장소를 호출하지 않음.
- **B4 원리**: Python/Git 두 기존 지원 범위에서만 정적 양성 2건과 권한 누락/지원되지 않은 제3기술 부정 2건.
- **개정 워크시트**: 기존 `build_b4_skillbook(changes)`의 원래 저작 초안과 출처 태그/SHA를 유지하고, 영향 제안 SHA·실행 영수증 SHA·실패 목록을 별도로 만들어 검토 후보로 제시함. 실제 SkillBook 파일 변경 없음.

`FIRST_PARTY_SYNTHETIC_PASS_SOURCE_UNVERIFIED_HOLD`는 **현재 UCIE 소유 레시피에 대한 합성 시험 PASS**만 뜻한다. 새 공식 개정판의 실제 안전성, 고객 환경의 실제 성능, 공식 문서 출처 인증, 사용권, 서명 또는 반출 승인이 아니다.

실패 발생 시 `FIRST_PARTY_SYNTHETIC_REGRESSION_HOLD`, 실패 probe ID 및 `NEGATIVE_RESULTS_PRESERVED_REVIEW_HOLD` 상태를 계산 결과에 포함한다. **결과 영수증은 메모리와 표준 출력에만 존재하며 자동으로 영구 기록하지 않는다.** 별도의 공인된 보존 채널을 확보하기 전에는 지속 학습/축적 완료라고 부르지 않는다.

## 오프라인 검토용 실행 예시

소유자 Windows 호스트의 `D:\UCIE`가 아니라 분리된 UCIE 검토 체크아웃에서만 실행한다. Python 환경은 기존 프로젝트 절차를 따른다.

```powershell
$env:PYTHONPATH = Join-Path (Get-Location) 'src'
py -3.15 scripts/ucie_v2_b3_b5_retest_cycle_v01.py
py -3.15 scripts/ucie_v2_b3_b5_retest_cycle_v01.py --synthetic python-tag
py -3.15 scripts/ucie_v2_b3_b5_retest_cycle_v01.py --synthetic python-tag --run-synthetic-probes
py -3.15 scripts/ucie_v2_b3_b5_retest_cycle_v01.py --synthetic git-digest --run-synthetic-probes
py -3.15 scripts/ucie_v2_b3_b5_retest_cycle_v01.py --synthetic both-digest --run-synthetic-probes
```

첫째: 관측 없음/재시험 없음. 둘째: Python **가상 태그 차이**만 분석. 셋째~다섯째: 기존 UCIE 레시피의 실제 합성 시험 실행. 모든 `--synthetic` 시나리오는 UCIE가 작성한 **가상의 버전 변화**로, 실제 공식 업데이트를 보았다는 뜻이 아니다.

`--stdin`은 독립적으로 허가된 고정 공개 source_id/예상 SHA/가상 관측 SHA·태그/독립 검증 여부(false)를 엄격히 검사한다. 최대 8192바이트; 중복 JSON 키·비표준 NaN/Infinity·추가 필드·다른 출처·잘못된 SHA·자칭 `independently_verified: true`는 모두 즉시 거부한다. 입력 원문은 오류 출력에 반사하지 않는다.

## 릴리스 게이트

| 증거 또는 행위 | 이번 구현 |
|---|---|
| 기존 Python/Git 실제 UCIE 자체 합성 시험 실행 | 명시적으로 선택한 경우에만 가능 |
| 영향받은 사례만 합성 재시험 | 연결됨 |
| 현재 고정 출처·B1/B4/B5 SHA 결합 | 기존 PR #403을 재사용 |
| 합성 실패·거부 증거 표시 | 실행 영수증에만 포함 |
| 실제 최신 공식 출처 증거 다운로드·인증 | 하지 않음 |
| 실제 개정된 공식 코드를 대상으로 시험 | 하지 않음 |
| SkillBook 자동 개정/승격/서명/반출 | 하지 않음 |
| B5 실제 사람의 비교 결과 | 관측 없음 |
| 상용 UI 문구 개선 | 소유자 지시에 따라 상용 버전 직전 일괄 실시 |
| 원본 V04/운영 SQLite/예약 작업/C40 | 변경하지 않음 |

기존 `skillbook_official_doc_observation_v01`은 고정 저장소 문서와 실시간 HTML을 동일한 원본 자료로 비교하지 않도록 처리한다. 동일한 64자리 SHA 형태라는 이유만으로 이 둘을 곧바로 버전 변경 증거로 연결하는 것은 금지한다.

## 검수 수락 조건

1. 변경 선언 없음 -> 재시험 0건/소스 2건 미확인.
2. Python 한 건 -> Python 9 + 공통 4 = 13 합성 점검; Git 불필요 호출 없음.
3. Git 한 건 -> Git 5 + 공통 4 = 9 합성 점검; Python 불필요 호출 없음.
4. 두 건 -> Python 9 + Git 5 + 공통 4 = 18 합성 점검.
5. 부정 결과 유발 -> 결과 PASS 대신 명시적 HOLD, 실패 ID 포함, 사용권/배포 false.
6. C1 현재 252 모듈 허용, 253 모듈 이상 거부; 기존 파일 크기/AST/경로 차단 그대로.
7. 독립 QA/실제 공식 버전 인증/B5 사용자 실측/지정 고객 B6 배포는 별도 승인 조건.

성능 우월성·범용 자동 학습·공식 최신판 인증·독립 보안 감사/권리 승인으로 확대 해석 금지.
