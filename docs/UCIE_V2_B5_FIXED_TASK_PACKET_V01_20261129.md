# UCIE V2 B5 — 고정 평가 과제 안내서와 진행자 검수 패킷 V01

- PROJECT: UCIE ONLY
- WORKROOM: UCIE 통합개발방
- 기준 소스: PR #413 `58b779f8fb97c457079e35b3e7833dd1b939ae4f`
- 상태: DRAFT / REVIEW PACKET ONLY / HUMAN OBSERVATIONS 0 / B6 NO-GO

## 이번 개발 목표

B5 평가 계약과 코드 검사를 반복해서 만드는 대신, 사용자에게 실제 보여줄 수 있는 **구체적인 과제 안내**와 **진행자가 확인할 채점·근거 안내**를 만든다. 기존 B5 고정 사례 2개, 익명 블록 1~12의 세 방식 순서, 공식 문서 및 Capsule을 재사용한다. 평가 자체는 시작하지 않는다.

## 신규 산출물

- `src/ucie_miner/b5_fixed_task_packet_v01.py`: 고정된 Python/Git 과제, 안전 행동 선택지 3개, 익명 블록별 세 방식의 순서, 원본 Capsule·문서 버전·SHA를 연결한 구조화된 검수 패킷과 한글 Markdown 생성.
- `scripts/ucie_v2_b5_task_packet_v01.py`: 고정 `--case PYTHON|GIT`, `--block 1..12`, 선택 `--facilitator`만 받으며 파일을 만들지 않고 표준출력에 안내서 표시.
- `tests/test_b5_fixed_task_packet_v01.py`: 두 사례 24개 고정 배치, 참여자용 정답 비노출, 진행자용 원본 채점 계약, 승인/관측 결과 변조, 잘못된 Capsule/선택지/비교 순서에 대한 부정시험.
- C1 원래 소스 모듈 엄격 상한 261→262: 새 first-party 모듈 1개만 반영. 기존 파일 크기·AST·symlink·초과 경계는 그대로.

## 시연 명령 (운영 원본이 아닌 별도 UCIE 개발 체크아웃)

```powershell
$env:PYTHONPATH = Join-Path $PWD 'src'
py -3.15 scripts/ucie_v2_b5_task_packet_v01.py --case PYTHON --block 1
py -3.15 scripts/ucie_v2_b5_task_packet_v01.py --case GIT --block 4 --facilitator
```

이는 **출력 미리보기**다. 정답 공개가 필요한 `--facilitator`는 실제 참여자에게 제공하지 않는다.

## 불변 보호

기존 B5 V02 사람 관측 스코어러, V03 비교 분석기, GET-only B5 화면, Local V04, 사용자 Windows 운영본, 기존 SQLite·스케줄러, C40/Tunnel, 타 프로젝트, 사용자/고객 비공개 데이터, 공개 출처 허용목록 및 원본 SkillBook 승인 상태는 변경하지 않는다. 어떤 참여자 이름·답변·로그·시간 정보도 수집하거나 기록하지 않는다. 새 외부 호출·자동 선택·서명·배포·실험 승인도 없다.

### 실제 사람 평가 HOLD

1. '평소 쓰는 일반 도구'의 정확한 제품/버전과 재현 가능한 동일 과제 기준을 소유자 및 권리 담당자가 검토해야 한다.
2. 참가자 동의·개인정보·기준 도구 친숙도·실제 Edge 검수 필요.
3. 이전 CI의 3,241개 성공 시험은 **신규 커밋의 성공이 아니다**. 새 HEAD의 정확한 CI 로그가 별도로 필요하다.
4. 운영체제별 기술 시험은 현재의 한정된 합성/일회용 검증이고 고객 환경에서의 일반적인 효과 또는 상용 사용 허가가 아니다.
