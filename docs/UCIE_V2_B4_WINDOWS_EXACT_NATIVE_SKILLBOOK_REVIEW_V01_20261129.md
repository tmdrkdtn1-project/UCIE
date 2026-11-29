# UCIE V2 B4 — 정확한 Windows 네이티브 동작 검증과 SkillBook 개정 심사 인계 V01

- PROJECT: UCIE ONLY
- WORKROOM: UCIE 통합개발방
- 기준 소스: PR #409 `cb06ffc68a87504dccec370d68d49d1299f4640f` (Draft, 미병합)
- 작성: 2026-11-29
- 상태: **Windows 네이티브 검증 후보 / PR 전체 CI 필요 / 권리·상용 승인 별도**

## 목적

PR #408의 Python 3.15.0→3.15.2, Git 2.51.0→2.56.1 공식 문서 전체 SHA-256/Git blob 관측값과 PR #409의 Linux 실제 CPython 3.15.2·Git 2.56.1 시험 결과를 유지하면서, Windows 전용 **정확한 패치 버전 바이너리 동작**을 별도 증거로 남긴다. 사용자의 Windows PC가 아닌 Windows GitHub Actions **일회용 러너**에 한정한다. 범용 상용 호환성 인증으로 확대하지 않는다.

## 공개 출처 범위 및 현재 관측

승인된 `actions/runner-images` 저장소의 `images/windows/Windows2025-Readme.md` (조회 SHA `c753c61a113f367d0a91fc9106f27543c8a56f35`)는 이미지 `20261124.341.2`에서 `Git 2.56.1.windows.1`을 표기한다. 반면 Linux `images/ubuntu/Ubuntu2404-Readme.md` (조회 SHA `695c232c4d7884d69b6d0c48fc56fffbba7d499a`)는 이미지 `20261122.23.1`에서 `Git 2.56.1`을 표기한다. 문서에 기록된 설치 목록은 실행 시점 버전 인증이 아니므로 **실제 `git --version` 응답을 따로 확인**한다.

공식 자료 조회 주소:
- `https://github.com/actions/runner-images/blob/main/images/windows/Windows2025-Readme.md`
- `https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md`
- PR #408의 승인 Python·Git 원본 문서 SHA와 B1 캡슐·B4 SkillBook 연결 유지.

## 추가 구현

- `src/ucie_miner/b4_exact_windows_native_review_v01.py`
- `tests/test_b4_exact_windows_native_review_v01.py` (Windows CI 실행 권한 경계와 미실행·부정시험)
- `.github/workflows/ucie-v2-b4-exact-windows-native-review.yml` (한 번의 별도 명시적 라벨)
- 이번 기술 인계 문서
- C1 소스 모듈 상한 `257→258` (하나의 신규 자체 작성 모듈만 추가)

**실행 보호 조건**
1. 명시적 `--run-native` 및 `UCIE_B4_WINDOWS_EXACT_CI_ONLY=1`.
2. GitHub Actions, `RUNNER_OS=Windows`, `GITHUB_REPOSITORY=tmdrkdtn1-project/UCIE`, 이벤트 `pull_request`.
3. `sys.implementation=cpython`, `sys.version_info[:3]=(3,15,2)`, final, 운영체제 Windows.
4. 설치된 Git 응답 문자열이 정확히 `git version 2.56.1.windows.1`. `2.56.1`, `2.56.1.windows.2` 또는 다른 값이면 **미실행/HOLD**.
5. 임시 `HOME`, 빈 Git template/후크, 시스템/글로벌 Git 설정 비활성화, 고정 단일 저장소/인수/시간제한, 네트워크·고객 경로·원본 리포지토리 접근 금지.

Windows 정확 버전 성공 시에도 관측 범위는 기존 UCIE가 직접 만든 임시 파일의 `scandir` 경계 시험 3개와 임시 Git 저장소의 `porcelain=v1 -z` rename/untracked·부정 입력 시험 3개, 합계 6개뿐이다. Linux PR #409의 기존 수신증 `96b899bb15389142eeb6484edf517dcb9784c57dc9375863f0c3b6dcc9b29b49`는 참조로만 보존하며 Windows 결과를 그 수신증으로 대신하지 않는다.

### B4 기존 SkillBook 심사 연결

| 개정 후보 | 기존 원리 | Windows 네이티브 증거로 관측 가능한 것 | 기존 승인 보존 |
|---|---|---|---|
| SkillBook 001 `scandir` | 함수 범위 `with os.scandir`, 경계 내 소비, 안전한 정렬 튜플 반환 | Python 3.15.2의 지정 일회용 폴더에서 스레드 간 명시적 close와 종료 순서 관측 | 원본 수정 금지. 무작위 경쟁 상태의 비율이나 3.15.2 신규 버그 증명 금지 |
| SkillBook 002 Git `-z` | 승인된 bytes에 한정한 NUL·rename 원본/대상 파싱 | Git for Windows 2.56.1.windows.1의 일회용 Git status 출력이 기존 파서의 지정 계약과 일치하는지 | 원본 수정 금지. 임의 저장소·전체 Git 기능 동등성 주장 금지 |

**두 기술 사이 일반화는 가설**이다. 입력 수명·소유권과 파서 경계의 고정이라는 UCIE 독창적 추상화는 개정 검토 초안으로 남기되, Python live iterator와 Git opaque byte record를 동일 실행 모델로 가정하는 전이는 반례로 명시한다. 권리/보안/서명/전문가 검수·실사용자 B5·B6 지정 고객 전체 제품은 별도 HOLD.

## 실행·검증 절차

1. 이 PR은 부모 PR #409에서 파생되는 새 **Draft**이며 신규 PR의 기존 4환경 CI를 **`ucie-full-ci` 라벨**로 한 번만 실행.
2. **`ucie-native-windows-trial` 라벨**로 Windows 2025 전용 작업 한 번 실행. 실패 시 실제 메시지에 따라 수정·새 HEAD 재시험; 통과를 가정하지 않음.
3. `actions/setup-python@v7`은 정확 패치 3.15.2를 요청. Git for Windows 버전은 러너 이미지가 갱신될 수 있으므로 반드시 실행 로그와 본 모듈에서 다시 검증.
4. Windows runner의 실제 `status`·6 프로브 ID·비식별 SHA 영수증과 전체 CI 소스 Git 트리 SHA를 함께 대조.
5. 둘 다 통과한 경우에만 **해당 코드/환경의 FIRST_PARTY_TESTED 검토 단계**로 기록. 기존 B4 사람 검토, 권리/출처 인증, 고객 배포는 여전히 HOLD.
6. 사용자 PC `D:\UCIE`, 기존 V04, 운영 DB, 스케줄러, C40/Tunnel·다른 프로젝트 내용은 절대 변경하지 않음.

Windows CI 결과는 이 문서 작성 시점에 **아직 실행되지 않았다.** `ucie-native-windows-trial` 결과가 나온 후에만 실제 성공을 별도 수신증으로 확정한다. 기능/화면 설명의 일괄 초보자화는 사용자가 상용 버전 준비 시 수행하도록 별도 보류한 결정 유지.
