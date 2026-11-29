# UCIE V2 B4 — 전체 공식 문서 원본 해시 검증과 변경 구간 검토 V01

- PROJECT: UCIE ONLY
- WORKROOM: UCIE통합개발방
- Parent: PR #407 source `0d91edb3df407d5b297e734510f9ed542070fe58` (Draft/unmerged)
- Evidence observed: 2026-11-29
- Status: **raw document file digests checked against GitHub provider blob IDs; B4 review candidate only; release HOLD**

## 검증한 실제 원본 전체 파일 (공개 승인 저장소 2개만)

GitHub의 승인된 저장소 `python/cpython` 및 `git/git`에서 **태그에 연결된 정확한 커밋의 문서 파일 전체 내용**을 읽어, 받은 문서 텍스트를 UTF-8로 인코딩한 바이트의 `SHA-256`을 계산했다. Git blob `SHA-1(blob <byte-count>\0<bytes>)`도 별도로 직접 계산하여 GitHub API가 보고한 문서 blob SHA-1과 비교했다. 네 파일 모두 일치했다. 그 결과만 소형 식별 메타데이터로 보존하며 원본의 대량 복제·배포는 하지 않는다.

| 기술 | 태그 | 커밋 | 원본 바이트 | 재계산한 SHA-256 | Git blob SHA-1 |
|---|---|---|---:|---|---|
| Python | `v3.15.0` | `d220409a13b77de7a6c30abe16ea90db01528edc` | 221596 | `9d78f43c4d521c1adfe339731628feadc834728ff09112c29e63ebc09406c45a` | `74419ee7f3588f1baec83c85b05716e6388719e3` |
| Python | `v3.15.2` | `5e58eaad7c58df58dfa8ea549c87996e01dd1077` | 221863 | `559d2148fcef306996670c2dc2af8b3e5d569f96f472901a81bb50da35ab4075` | `bb7361d661576fa86aa2f0a968cdfe84da070846` |
| Git | `v2.51.0` | `c44beea485f0f2feaf460e2ac87fdd5608d63cf0` | 20380 | `1cdd1c7339dfc64093687b6e072d59feee584b8639c0203ece0a1150ce23d325` | `9a376886a5867a63d173d85162c57027f336f915` |
| Git | `v2.56.1` | `03b41523c576f26ad34085378717a0c1b287470f` | 20045 | `3d4ef22e3c74d417c7ba2fce01f6b1905ee8946a88e8e8610700ab09e9d9aa7f` | `9acca52bfb1abd7a123d822d3c67474543dbd835` |

- Python 문서: `Doc/library/os.rst`
- Git 문서: `Documentation/git-status.adoc`
- 공식 출처 조회: `https://github.com/python/cpython/blob/v3.15.2/Doc/library/os.rst`, `https://github.com/git/git/blob/v2.56.1/Documentation/git-status.adoc` 및 각각의 이전 고정 태그
- 위 SHA-256은 **수신한 GitHub 원본 콘텐츠에 대해 직접 계산한 값**이다. 다른 독립 전송 채널에서 교차 인증하거나 Git 서명을 자체 검증한 것은 아니다. 공급자 자체를 검증했다는 의미가 아니며 신원·저작권·라이선스·배포 승인을 포함하지 않는다.

## 범위가 한정된 문서 구간 비교

1. Python: `.. function:: scandir(`부터 `.. class:: DirEntry` 이전까지의 구간을 비교했다. 이전 구간의 내용은 유지되고, 스레드 사이 반복자 공유에 관한 주의 문장 4줄과 빈 줄 1개가 추가된 것을 확인했다. **문서에 새로 기재된 것**이지, 이 동작이 3.15.2에서 처음 발생했다고 단정하지 않는다.
2. Git: `Porcelain Format Version 1`부터 `Porcelain Format Version 2` 이전 구간을 비교했다. `-z`, rename 필드 순서, NUL 표기, 설정명 등의 **확인된 구간에서만** 정해진 글꼴/백틱 정규화를 적용하면 텍스트가 일치한다. 이는 Git 전체 명령·모든 문서·바이너리 동작의 동등성을 보장하지 않는다.
3. 구간에 다른 내용 차이가 생기면 `...UNCLASSIFIED_HOLD`로 내려간다. 예상하지 못한 의미 변화가 있더라도 단순 글꼴 변경으로 분류하는 자동 승격은 없다.

## 신규 구현

`src/ucie_miner/b4_full_source_revision_proof_v01.py`의 `review_full_source_revision(source_id, old_raw, new_raw)`는 고정 승인 소스 두 개에 대해서만 동작하는 **네트워크 없는 원본 바이트 검증기**이다.

- 이전·후속 각각의 전체 파일 SHA-256, Git blob SHA-1, 크기, 태그, 커밋, 출처 ID와 경로를 일치시켜야 검토로 진행한다.
- 기존 B1 캡슐 ID/SHA, B4 원본 SkillBook ID/SHA와 새 B4 한국어 개정 초안/적용 범위/반례 후보를 정확히 연결한다.
- 허위 파일 바이트, 길이 차이, 데이터 타입 오류, 출처 ID 확대, 기존 캡슐 핀 변조, 새로운 문서 구간 미분류 등을 부정시험으로 검사한다.
- 전체 문서 본문·사용자 파일 경로·저장소 내용은 결과에 포함하지 않는다. 결과 영수증은 소형 해시·분류·UCIE 직접 작성 설명만 포함한다.
- 원본 외부 코드/문서의 직접 실행, 사용자 폴더, 영구 저장소, 네트워크, 상용 UI, 사용자 데이터, 자동 SkillBook 수정, 모델 훈련, 서명 또는 고객 배포는 하지 않는다.
- 기존 C1 정적 Python 모듈 개수 상한은 신규 UCIE 자체 모듈 1개에 맞춰 `255→256`만 증가한다. 크기/AST/경로/심볼릭 링크/상한 초과 차단은 유지된다.

## 검증 수준과 남은 HOLD

| 검증 축 | 실제 가능한 판정 |
|---|---|
| 네 공식 파일 GitHub 수신 콘텐츠의 크기·SHA-256·Git blob ID | 관측 및 해시 대조 완료 |
| 새 코드의 파일 전체 일치 확인 | 제공된 바이트를 재계산할 때만 PASS; 위조 시 예외 |
| 내용 변화의 한정된 구간 분류 | Python 주의사항 추가·Git V1 구간 표기 정규화 일치 |
| 이전 UCIE 레시피 6개 합성시험 | PR #407에서 CI 확인, 새 버전 실험이 아님 |
| Python 3.15.2/Git 2.56.1 정확한 네이티브 실행 확인 | **미실시** |
| 독립 Git 태그 서명·원본 진위 검증 | **미실시** |
| 출처 권리·보안/독립 QA·실사용자 검수 | **미승인** |
| SkillBook 원본 자동 개정·학습·제품 출시 | **금지/NO-GO** |

이 PR의 직접 시험은 저작권 원문을 재배포하지 않고 UCIE가 만든 소형 가상 문서로 해시 변조/의미 변화/보류 처리의 로직을 검증한다. 실제 4개 파일의 해시는 별도 승인된 공개 원본 조회 과정에서 계산했고, CI는 그 외부 전체 파일 자체를 네트워크로 재수집하지 않는다.

## 다음 독립 검증 게이트

실제 Python 3.15.2/Git 2.56.1 버전별 독립 실행 환경에서 새 문서에 나온 경계 사례와 기존 레시피를 다시 재현할 것. Git 문서 구간의 표기 정규화 결과만으로 모든 버전 호환성을 승인하지 말 것. 새 버전의 적용성·원본 신원·권리·SkillBook 내용·B5 사용자 결과를 각각 검토할 것. 상용 V04 화면 문구 일괄 개선 및 B6 지정 고객 배포는 현재 소유자 결정에 따라 별도 단계에 둔다.

이번 변경은 원본 사용자 PC `D:\UCIE`, 운영 SQLite, 시간별 예약 작업, C40/Tunnel, 다른 프로젝트 저장소에 적용되지 않는다.
