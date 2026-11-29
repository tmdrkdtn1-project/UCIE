# UCIE V2 B4 — Linux/Windows 증거 통합 SkillBook 001·002 심사 계약 (2026-11-29)

PROJECT=UCIE ONLY | WORKROOM=UCIE 통합개발방 | 상태=REVIEW_ONLY / DRAFT / B5 미관측 / B6 NO-GO

## 목적과 증거 범위

PR #409의 Linux CPython 3.15.2 + Git 2.56.1 시험과 PR #410의 Windows 2025 CPython 3.15.2 + Git for Windows 2.56.1.windows.1 시험을 *서로 다른* 기록으로 유지하면서, 기존 B1 Capsule과 B4 SkillBook 001·002의 적용 범위를 직접 대조하는 읽기 전용 심사 도구를 제공한다.

- Linux 첫 당사자 일회용 CI: https://github.com/tmdrkdtn1-project/UCIE/actions/runs/46239648305 ; 원 소스 `cb06ffc68a87504dccec370d68d49d1299f4640f` ; 원 수신증 `96b899bb15389142eeb6484edf517dcb9784c57dc9375863f0c3b6dcc9b29b49` (6/6 해당 고정 시험).
- Windows 일회용 CI: https://github.com/tmdrkdtn1-project/UCIE/actions/runs/46242048774 ; 원 소스 `24fbcff5c51e79c09318fa71f8c7cb28615c47c0` ; 원 수신증 `b3a2da1802483b602fefd8039261cb49dfbc6548a295f077687d0313399e63b8` (6/6 해당 고정 시험).
- 기존 PR #410 4개 OS/Python 조합 전체 CI: https://github.com/tmdrkdtn1-project/UCIE/actions/runs/46242105485 ; 4/4 성공, 환경별 3,206 시험, 실패 0. **새 PR HEAD의 CI 결과가 아님.**
- 기존 공식 문서 원본 bytes SHA/태그는 `b4_full_source_revision_proof_v01.PINNED_MATERIAL`을 재사용하며, 바이트·Git blob 출처의 독립 서명 인증은 수행하지 않는다.

### SkillBook 적용 범위 검수

| 항목 | 가능한 제한적 진술 | 반례 및 금지되는 확대 해석 |
|---|---|---|
| 001 Python `os.scandir` | 명시적 폴더·항목 예산과 `with` 범위 내 소비 후 이름 튜플 반환. Python 3.15.2 양측 러너의 통제된 명시적 close 시험 | 공유 live iterator의 병렬 읽기 안전성, 3.15.2에서 처음 도입된 버그, 임의 사용자 폴더 보안 인증을 뜻하지 않음 |
| 002 Git porcelain v1 `-z` | 전달받은 한정된 bytes, rename 두 경로, 잘린 입력 거부, 이름 비반환. 지정된 별도 Linux·Windows Git 바이너리에서 각 1개 fixture | 모든 Git 상태·버전·설치본·실제 고객 저장소 동등성, 두 Git 바이너리 동일성을 뜻하지 않음 |

**UCIE 원본 B4 가설:** 입력 권한·수명·예산 및 실패 경계를 미리 확정하면 메타데이터 처리의 검수 가능성이 높아진다. 이는 추론 후보이며 범용적으로 증명된 기술 원칙이 아니다. Git bytes에는 Python live iterator의 동시 수명 문제가 그대로 존재하지 않으므로 해당 조건을 서로 동일하게 전이하면 안 된다.

## 새 코드와 접근 경계

- `src/ucie_miner/b4_cross_os_skillbook_review_v01.py`: 기본 동작은 읽기 전용. 기존 B1/B4 원본에서 case/capsule/source/document pin을 재구성한 뒤 B5 기존 plan의 동일 ID·원본 버전·SHA와 대조한다. 역사적 수신증 **메타데이터의 일치 여부만** 비교한다. `HISTORICAL_METADATA_MATCHED_REVIEW_HOLD`는 GitHub 신원·원본 로그의 독립 인증이나 새 HEAD 시험 통과가 아니다.
- `tests/test_b4_cross_os_skillbook_review_v01.py`: 참조값 변조, OS 혼동, 잘못된 해시, 중복/누락, 승인 위조, Capsule/B5 불일치, 범용화 반례, 읽기 전용 성질을 점검.
- 기존 C1 정적 inventory 최대 모듈 수만 신규 1개에 해당하는 258→259로 조정. AST/파일 크기/심볼릭 링크/초과 차단은 완화하지 않음.
- 새로운 외부 수집, subprocess, 웹/파일 입력, GitHub Actions 워크플로, UI 화면, 고객 업로드, 영구 상태 기록, 원본 SkillBook 개정은 없음.

## 심사 단계와 이후 B5 인계

1. 새 HEAD에서 단위·기존 전체 회귀시험을 별도로 확인한다. 미실행/실패는 PENDING 또는 HOLD.
2. 원본 001/002의 개정 후보는 실제로 원본을 고치지 않으며, 기술 전문가가 조건·반례·표현을 검토할 수 있는 후보로만 제공한다.
3. B5는 이미 별도로 구현된 공식 문서 / 일반 도구 / UCIE 3방식 비교 설계를 재사용한다. 일반 도구의 정확한 이름·버전·허용 입력을 정하지 않은 상태에서는 비교 효과를 주장하지 않는다. 실제 인간 참여는 **0건**.
4. 독립 보안/원본 서명/권리/소유자 승인/Edge 실검수 및 B6 지정 고객용 제품 배포는 모두 별도 승인이다. 해당 브랜치와 PR은 Draft·미병합으로 유지한다.

## 보호

기존 운영 V04, `D:\UCIE` 원본 더티 워크트리, 운영 SQLite, 예약 작업, C40/Tunnel, 서명/고객·비공개 데이터, 타 프로젝트, 공개 마이너 자동 승격, 모델 학습, 배포/패키지 서명은 변경하지 않는다. UI 문구의 전체 초보자화는 기존 소유자 결정대로 상용 버전 준비 시 수행하는 별도 작업으로 남긴다.
