# UCIE V2 B3 태그→커밋→트리→문서 검증 경로 V01

PROJECT=UCIE ONLY | Draft PR 후보 | WORKROOM=UCIE통합개발방
부모: PR #405 `cc824a142a7647f32e360a9299cacdab4671b8b5`.
상용 제품/고객 코드/운영 DB/Windows 스케줄러/기존 V04 변경 권한 없음.

## 이번에 실제 관측한 승인 공식 저장소의 기존 기준

2026-11-29 GitHub 공개 API에서 정확히 두 승인 저장소의 기존 태그와 문서 blob 메타데이터를 조회했다. 이는 *고정된 과거 출처*의 API 반환 정보이고 신규 버전 출판·권리·독립 보안 검증이 아니다.

| 출처 | 태그 | 태그 객체 SHA-1 | 대상 커밋 SHA-1 | 커밋 트리 SHA-1 | 문서 Git blob SHA-1 | GitHub 서명 응답 |
|---|---|---|---|---|---|---|
| python/cpython | v3.15.0 | `7212e49729737c864e3f17b69ed83c8443c75acf` | `d220409a13b77de7a6c30abe16ea90db01528edc` | `9877a96876c985862e38d100d139e414dc447122` | `74419ee7f3588f1baec83c85b05716e6388719e3` | unsigned |
| git/git | v2.51.0 | `6d075e4a2aa4cfa87c49a5a3b9584eae49f49b05` | `c44beea485f0f2feaf460e2ac87fdd5608d63cf0` | `e9e5d10eabf9594442ebce05f25c7580234f2cf6` | `9a376886a5867a63d173d85162c57027f336f915` | valid (GitHub provider assertion only) |

실제 검토한 승인 경로:
- `https://api.github.com/repos/python/cpython/git/ref/tags/v3.15.0`
- `https://api.github.com/repos/python/cpython/git/tags/7212e49729737c864e3f17b69ed83c8443c75acf`
- `https://api.github.com/repos/python/cpython/git/commits/d220409a13b77de7a6c30abe16ea90db01528edc`
- `Doc/library/os.rst` at exact commit.
- `https://api.github.com/repos/git/git/git/ref/tags/v2.51.0`
- `https://api.github.com/repos/git/git/git/tags/6d075e4a2aa4cfa87c49a5a3b9584eae49f49b05`
- `https://api.github.com/repos/git/git/git/commits/c44beea485f0f2feaf460e2ac87fdd5608d63cf0`
- `Documentation/git-status.adoc` at exact commit.

## 태그 커밋에서 문서까지의 중간 트리 엔트리

기존 버전은 GitHub 공개 API `git/trees/<sha>`의 **비재귀적 경로 확인**으로 중간 SHA를 확인했다. 단순히 루트 트리 ID와 최종 문서 blob만 나열한 것이 아니다.

- Python v3.15.0: root `9877a96876c985862e38d100d139e414dc447122` → `Doc` tree `6f52e8d54dba7ab92757fd27640d8b48802b3e47` → `library` tree `f274d0ea14ada4d37b7a9c3082704e5c6f5aa198` → `os.rst` blob `74419ee7f3588f1baec83c85b05716e6388719e3`.
- Git v2.51.0: root `e9e5d10eabf9594442ebce05f25c7580234f2cf6` → `Documentation` tree `3e2ac4a6d62226460ff61a5ab97730302f1c4d45` → `git-status.adoc` blob `9a376886a5867a63d173d85162c57027f336f915`.

검증기는 **공급자가 주장한 각 경로 엔트리/트리 SHA가 단계별로 연결되는지** 확인한다. 단, 원본 Git tree-object 바이너리까지 직접 받아서 그 SHA-1을 재계산하거나 독립 서명을 검증하는 것은 아니다. 결과에는 `raw_git_tree_object_bytes_independently_verified=false`를 명시한다. 공급자의 JSON/중간 경로 기록을 호출자가 조작할 수 있으므로 이 연결 일치는 독립적인 자료 진위 인증을 뜻하지 않는다.

## 실제 구현

`src/ucie_miner/b3_tag_document_chain_review_v01.py`의
`reconcile_tagged_source_chain(source_id, snapshot, document_raw)`는 **네트워크 없는 순수 검증 함수**이다. 호출자가 별도로 확보한 정규화된 provider snapshot과 버전 고정 문서 원본 바이트를 비교한다.

검증 요소:
1. 정확히 승인된 Python/Git `doc:` 소스 두 개, 기존 SkillBook의 `source_id`/publisher/path/tag/문서 SHA.
2. Annotated tag ref → tag object → commit → 루트 트리 → 각 하위 트리 → 최종 문서 blob까지의 SHA-1 형식, 경로/모드/타입과 연결 정합성. 공급자 메타데이터의 *구조적 대조*이며 raw tree-object SHA 독립 계산은 별도.
3. 실제 원본 바이트에서 SHA-256과 Git blob SHA-1을 재계산하여 snapshot의 문서 blob과 일치하는지 확인. HTML 페이지/텍스트 일부나 파일 이름만으로 자료를 동일시하지 않음.
4. 기존 태그의 tag/commit/tree/blob/원본 SHA가 이전 고정 핀과 모두 맞으면 `EXACT_OLD_TAG_CHAIN_AND_SOURCE_BYTES_MATCH_UNATTESTED`로 기록. 이것도 **독립 출처 인증이나 고객 배포 PASS 아님**.
5. 기존 태그인데 내용/태그 객체/커밋/트리 중 하나라도 고정 핀과 다르면 `EXISTING_TAG_PIN_CONFLICT_HOLD`. 다른 문서 blob과 원본 바이트가 맞지 않으면 즉시 예외.
6. 새 태그의 자기모순 없는 GitHub 제공형 메타데이터/문서 bytes를 받아도 `NEW_TAG_CHAIN_COHERENT_BUT_SOURCE_NOT_ATTESTED_HOLD`. B3/B5의 해당 사례만 재검토·재시험 제안. **새 버전 코드를 실행하거나 SkillBook을 교체하지 않음**.
7. GitHub가 보고한 `valid`/ `unsigned`는 별도 필드로 보존하되 API 응답을 위조할 수 있는 호출자 입력이며 독립적인 신원 검증·서명 검증을 대체하지 않는다.

이 API는 **GitHub를 호출하지 않으며**, snapshot 값의 진위·원본의 승인된 반입 채널·실제 신규 버전 권리·새 기술의 올바른 동작을 독립적으로 확인하지 않는다. 공개 자료도 안전하지 않은 입력으로 취급한다.

## 위험한 입력에 대한 부정시험

- 출처 ID/저장소, 태그명, 문서 경로 변경; 추가 필드 및 입력값 조작.
- 태그 객체 SHA가 ref와 일치하지 않거나 commit 대상이 다름.
- SHA-1 포맷 오류, 잘못된 tag object 타입, 경로 이탈, 파일 blob/실제 원본 바이트 불일치.
- 서명 bool과 GitHub reason 불일치, 예전 태그 객체를 새 태그에 재사용, 원본 크기 예산 초과.
- 새 버전을 주장하는 입력이라도 실제로는 **B3/B5 수동 검증 보류**와 제한된 개별 재시험 계획만 반환해야 함.
- 어떤 결과도 다운로드/서명/운영 DB 쓰기/모델 학습/자동 승격/상용 출시를 실행하지 않음.

## 정확한 완료 게이트

- 신규 HEAD에서 CI 4환경(Windows/Ubuntu Python 3.13/3.15) 및 이 검증기 부정시험이 통과하기 전 PASS 금지.
- 바뀐 버전의 실제 원본 전체 바이트 확보 경로, provider 진위 인증, 코드/문서 변경의 독립 검토, 실제 신규 버전 원리·실행 시험, 권리 승인 및 소유자 허가 별도.
- 과거 `skillbook_pinned_source_review_v01.py`에는 **명시적 동의 하에 원본 UCIE PC의 전용 폴더로 이벤트를 저장할 수 있는 기능**이 이미 있다. 이번 기능은 이를 사용하지 않으며, 기존 동의 없이 영구 journal을 만들었다고 주장하지 않는다.
- 사용자가 지시한 초보자 설명 일괄 개편은 상용 버전 준비 시 따로 처리하고, 이번 코드에는 UI 변경이 없다.
