# UCIE V2 B5 일반 도구 비교 기준 — 독립 검수 후보 계약 V01

PROJECT=UCIE ONLY | 2026-11-29 | REVIEW_ONLY | NOT SELECTED | NOT APPROVED

## 실제 변경

B5 세 가지 방식(공식 문서, 평소 사용하는 일반 도구, UCIE)의 측정을 위해 기존 두 가지 고정 사례(Python scandir, Git porcelain)에 붙일 **일반 도구 후보의 최소 구조와 범위**를 검사하는 새 독립 모듈 `src/ucie_miner/b5_normal_tool_comparator_v01.py`를 작성했다.

검사 가능한 입력은 빈 후보 목록(현재 기본 상태) 또는 **정확히 두 사례의 후보 메타데이터**다. 사례마다 기존 B4 → B5의 `case_id`, `capsule_id`, 도구 이름(64자 이내 ASCII 식별 표현), 정확 버전 형태, 허용된 작업 분류, UCIE 자신이 만든 일회용 데이터만 사용하는 범위, 출력 노출 범위, 동일 문제·채점 기준, 비공개·고객 데이터 불사용 확인이 모두 요구된다.

- 정확한 이름·버전이 누락되면 구조 검토 대상이 될 수 없다.
- URL, 파일 경로, 실행 명령, 자유형 프롬프트, 개인정보, 비공개 코드, 타 프로젝트 정보, 승인 상태 위조 필드는 받지 않는다.
- 두 후보가 형식 검사를 통과해도 `TWO_COMPARATOR_PROPOSALS_STRUCTURAL_REVIEW_HOLD`이다. 실제 설치된 도구/버전은 검증하지 않았고, 인간 리뷰/도구 선택/참가자 시험은 승인되지 않는다.
- 현재 기본값은 `NORMAL_TOOLS_COMPARATOR_UNSET_HOLD`. 특정 도구를 소유자 승인 없이 자동 선정하지 않는다.
- 임의로 작성된 이름/버전은 *검증된 프로그램이 아님*. 실제 외부 서비스/API·비승인 저장소 수집을 시작하지 않는다.
- 기존 B5 점수기 V02, V03, 소유자 B5 GET 검수 화면, 평가 순서 및 결과 스키마는 변경하지 않는다.

## 보류 사유

1. 소유자 선정 및 두 일반 도구의 설치 버전·프로그램 출처에 대한 실증이 없다.
2. UCIE 첫 사용자와 평소 도구의 친숙도·입력·시간 측정의 공정성 검토가 없다.
3. 실제 참가자 동의·개인정보·독립 보안/권리·실제 Edge 검증을 통과하지 않았다.
4. 실제 인간 관측 0건, 성능 우위/매출/상용 수락에 대한 근거 없음.

## 변경 파일과 QA

- `src/ucie_miner/b5_normal_tool_comparator_v01.py` — 무실행·무네트워크 메타데이터 후보 검수
- `tests/test_b5_normal_tool_comparator_v01.py` — 12개 계약/부정 시험
- `src/ucie_miner/customer_runtime_closure_v01.py` — strict module ceiling 260→261 단일 증가
- 본 문서

새 PR 정확한 HEAD에서 4환경 회귀 CI가 완료되기 전까지 어떠한 신규 시험 PASS도 주장하지 않는다. 기존 V04, `D:\UCIE` 원본 워크트리, 운영 SQLite, 예약 작업, C40/Tunnel, 고객 데이터, 기술 출처 허용목록, 자동 승인/서명/배포/학습, 타 프로젝트는 변경하지 않는다. PR은 Draft·미병합으로 유지한다.
