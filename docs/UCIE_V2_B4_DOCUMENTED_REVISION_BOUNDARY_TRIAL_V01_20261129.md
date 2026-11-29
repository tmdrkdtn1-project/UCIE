# UCIE B4 – 버전 변경 문서의 안전 경계 재시험 및 원본 SkillBook 검토 후보 V01

PROJECT: UCIE ONLY
WORKROOM: UCIE통합개발방
Parent: PR #406 source `faef1ccb8ec2d3d071414601a9175a58df5e0081`
Date: 2026-11-29
STATUS: DRAFT / REVIEW ONLY / OWNER V04 UNCHANGED / RELEASE HOLD

## 1. 목적과 관측 범위

B3에서 실제로 확인한 승인된 공개 `python/cpython`, `git/git` 두 기술 문서의 변경을 기반으로, 기존 B1 캡슐·B4 원리·B5 적용 범위를 함께 검토한다. 승인 저장소를 늘리지 않고 다른 프로젝트/고객 저장소/사용자 폴더/운영 DB에 접근하지 않는다. 새 공개 문서 자체는 실행하지 않는다.

| 출처 | 기존 고정 태그 | 관측 후속 태그 | 기존 문서 Git blob SHA-1 | 관측 후속 문서 Git blob SHA-1 |
|---|---|---|---|---|
| `python/cpython` | `v3.15.0` | `v3.15.2` | `74419ee7f3588f1baec83c85b05716e6388719e3` | `bb7361d661576fa86aa2f0a968cdfe84da070846` |
| `git/git` | `v2.51.0` | `v2.56.1` | `9a376886a5867a63d173d85162c57027f336f915` | `9acca52bfb1abd7a123d822d3c67474543dbd835` |

GitHub 공개 API를 통해 태그·커밋·트리 경로·문서 blob의 관계를 관측한 **source provider 메타데이터**다. 후속 문서 전체 바이트의 SHA-256을 독립적으로 재확인하지 않았고, 태그 서명/공급자 신원/권리 및 새로운 런타임 동작도 독립 인증하지 않았다. 과거 원본 SHA-256은 기존 SkillBook·B1 캡슐의 핀을 그대로 사용한다.

승인된 공개 자료 경로만 사용:
- `https://github.com/python/cpython/blob/v3.15.0/Doc/library/os.rst`
- `https://github.com/python/cpython/blob/v3.15.2/Doc/library/os.rst`
- `https://github.com/git/git/blob/v2.51.0/Documentation/git-status.adoc`
- `https://github.com/git/git/blob/v2.56.1/Documentation/git-status.adoc`

## 2. 문서 내용 비교에서 발견한 핵심 차이

### Python 3.15.0 → 3.15.2

`os.scandir(path='.')` 설명에서 스레드 간 반복자 공유 관련 주의사항이 후속 문서에 추가됐다. 여러 스레드가 하나의 반복자를 사용할 때 어느 스레드가 어떤 엔트리를 받는지 보장되지 않으며, 하나가 반복자를 닫으면 다른 스레드의 열거가 일찍 끝날 수 있다는 취지다.

- 이것은 **문서에 새로 추가된 설명**이지, 해당 동작이 정확히 3.15.2부터 발생했다는 증거는 아니다.
- 기존 UCIE 직접 작성 `bounded_regular_file_names`는 승인된 단일 절대 디렉터리를 받아 함수 안의 `with os.scandir()`에서 모든 엔트리를 소비하고 정렬된 파일명 튜플만 반환한다. 반복자를 반환하거나 동시 공유하도록 설계되지 않았다.
- 반례는 **실제 호출자가 반복자를 외부에 노출하고 스레드 간 공유하는 구현**이다. 기존 UCIE 예제를 동일 반례에 해당한다고 주장하면 안 된다.

### Git 2.51.0 → 2.56.1

`Documentation/git-status.adoc`의 Porcelain v1 / `-z` 설명에 백틱·기호 등 표기 차이가 관측됐다. 양쪽 문서에 기계 판독 형식, NUL 종료 및 rename 경로 순서 설명이 존재한다. 하지만 이 관측만으로 전체 Git 실행 동작이 완전히 동일하거나 바뀌었다고 결론 내릴 수 없다. 기존 UCIE 파서에 **허가된 in-memory 바이트**를 제공해 원래의 입력 계약이 유지되는지 제한적으로 시험한다.

## 3. 신규 코드와 구체적 시험

`src/ucie_miner/b4_documented_revision_boundary_trial_v01.py`:

- B1 정확한 `case_id/capsule_id/기존 source_tag/SHA`와 B4 원본 `source_provenance`을 확인한 후에만 검토 후보를 생성한다.
- 기본값은 **실행하지 않는 preview**이며 `run_synthetic=True`에서만 기존 UCIE 직접 작성 코드를 격리 실행한다.
- Python: UCIE 자체 생성 임시 디렉터리에서 기존 `bounded_regular_file_names`가 튜플을 반환하고 예산을 지키는지 시험한다. 별도 합성 반복자는 스레드 A가 첫 항목을 읽고 정지, 주 스레드 B가 명시적으로 닫은 다음 다시 A를 진행시켜 `StopIteration`을 확인한다. **스레드 이벤트로 고정된 실행 순서에 관한 시험이며 임의의 실제 race 발생 빈도·OS 안전성 인증은 아니다.**
- Git: 기존 UCIE `demonstrate_in_memory_consumer` 및 `summarize_porcelain_v1_z`로 rename 대상/원본 두 경로, NUL 종료, 두 번째 경로 누락 거부를 확인한다. 실제 Git 프로그램 또는 저장소를 호출하지 않는다.
- Python/Git 각각 3개, 합계 6개 시험 항목. 실패 시 자세한 예외/경로를 노출하지 않고 원인 ID를 포함한 `BOUNDED_FIRST_PARTY_TRIAL_REGRESSION_HOLD` 상태로 반환한다.
- 원본 SkillBook 파일은 수정하지 않는다. 사용자용 원본 설명·적용 조건·반례를 각 출처에 연결한 **인간용 검토 초안** 및 독립 승인 없는 **기계 계약 후보**만 메모리에서 생성한다.

`scripts/ucie_v2_b4_documented_revision_trial_v01.py`은 URL/파일/프로젝트 경로 인수를 받지 않는다. CLI는 미리보기 또는 명시적 합성시험만 지원한다.

정확한 임시 체크아웃에서의 오프라인 검증 예:

```powershell
$env:PYTHONPATH = Join-Path (Get-Location) 'src'
py -3.15 scripts/ucie_v2_b4_documented_revision_trial_v01.py
py -3.15 scripts/ucie_v2_b4_documented_revision_trial_v01.py --run-synthetic-probes
```

소유자 Windows 원본 `D:\UCIE`에서 자동 실행하지 않으며, 이번 PR은 기존 운영 DB, 예약 작업, C40/Tunnel, 공인 문서 반입 파이프라인과 독립이다.

## 4. 근거·시험·승인 상태의 구분

| 확인 항목 | 이번 단계에서 허용하는 기록 |
|---|---|
| 후속 태그·문서 Git blob 관측 | 공개 GitHub provider 메타데이터 관측 |
| 원본 기존 캡슐·SkillBook 핀 | 읽기 전용 정합성 검사 |
| Python 스레드 종료 영향 실험 | 통제된 첫 번째 당사자 합성 재현만 |
| Git 이전 파서의 허용/거부 시험 | 첫 번째 당사자 고정 인메모리 바이트 실험 |
| 후속 버전 전체 문서 원본 SHA-256 | **미검증** |
| 실제 Python 3.15.2/ Git 2.56.1 네이티브 상용 동작 | **미검증** |
| 문서 변경만으로 기술의 의미적 동등성/신규 버그 증명 | **금지** |
| 독립 QA·서명/권리·고객 시험 | **미실시** |
| B4 SkillBook 수정·자동 승격·학습·배포 | **금지/미실시** |
| 검토 결과의 영구 journal 저장 | **미실시** |

상용 UI 문구는 사용자 결정에 따라 제품 출시 준비에서 일괄 개정한다. 이 문서는 해당 UI를 수정하거나 사용자의 실호스트를 검증했다는 수신증이 아니다.

## 5. 다음 단계 인수 조건

1. 네 환경(Windows/Ubuntu Python 3.13/3.15)에서 신규 소스 정확 HEAD에 대한 전체 CI 통과.
2. 신규 실제 Python·Git 후속 태그 문서 원본의 별도 반입 채널, SHA-256 재검증 및 해당 Git 트리 객체 인증 수준 정리.
3. 신규 버전에서 문제 제기를 독립 검증할 수 있는 실행 시험과 적용 범위 심사. Python의 합성 순서 통제 시험으로 불확정 경쟁 상태를 증명했다고 주장 금지.
4. 사람이 원본/표현/사용권을 검토하고 B4/SB001/SB002 개정 후보를 승인하기 전 현행 원본 유지.
5. B5 실제 사용자 평가, B6 지정 고객용 완전 제품, 라이선스·서명·최종 수락은 별도 단계.
