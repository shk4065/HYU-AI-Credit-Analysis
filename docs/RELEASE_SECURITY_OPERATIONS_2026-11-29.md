# 2026-11-29 출시 전 보안·운영 점검 (읽기 전용)

> 프로젝트 실데이터를 수정하지 않고 Supabase 상태·접근정책·기존 배포 로그·코드 설정을 확인했습니다. **이번 점검은 완전한 보안 인증/침투 테스트가 아닙니다.**

## Supabase 실서비스 점검

| 항목 | 읽기 전용 확인 결과 | 후속 |
|---|---|---|
| 프로젝트 상태 | `ACTIVE_HEALTHY`, 지역 `ap-northeast-2` | 정상 모니터링 |
| 계정별 접근 제한 | 공개 `public`의 **8개 테이블 전부 RLS 활성화** | 실제 두 계정 브라우저 검증은 미실시 |
| 소유자 없는 기업 | **0건** | 신규 등록 후 소유자 부여 정책 유지 |
| 운영 데이터 건수 | 기업 **4**, 문서 **7**, B 재무 **1**, C 분석 **3**, 현장실사 결과 **4**, 검토의견 **3** | **조회 전용**, 운영 데이터 변경 없음 |
| JWT 기반 권한 테스트 | 앞선 [보안 검증 기록](SECURITY_VERIFICATION_2026-11-29.md)에 실 DB RLS의 모의 소유자/다른 소유자 읽기·쓰기 차단 및 롤백 검증 결과 있음 | 실제 다른 계정 로그인 검증은 보류 |
| 게스트 저장 | `main.py`, `upload.py`, B/C 분석, 현장실사, 보고서에서 게스트 분기/DB 저장 불가 경로 확인 | [자동 회귀 테스트](../tests/test_guest_demo_final_qa.py) 추가; 다른 브라우저에서의 독립 검증은 미실시 |
| Supabase 보안 권고 | **Leaked Password Protection Disabled** 경고 **1건** | 소유자가 Auth 설정에서 활성화 여부 검토 ([공식 설정 가이드](https://supabase.com/docs/guides/auth/password-security#password-strength-and-leaked-password-protection)); **이번 점검에서 변경하지 않음** |

## Streamlit Community Cloud 및 Python 환경

- 사용자 제공 Streamlit 배포 로그 `logs-shk4065-hyu-ai-credit-analysis-main-main.py-2026-11-29T11_30_30.421Z.txt`를 확인함. 해당 배포 로그 경로는 **Python 3.14**(`/venv/lib/python3.14/`)인데, 로컬 개발 및 CI 기본은 **Python 3.12** 권장/검증으로 설정되어 있어 **환경 버전 차이**가 존재함.
- 같은 **이전 로그**에서 `KeyError: 'financial_entry_ui'`가 보이지만, 이후 `Updated app!` 로그가 있고 실제 사용자 B/C/보고서 테스트가 성공했다고 보고했으므로 **현재 재현되는 오류라고 단정하지 않음**. 계속 재발하면 전체 traceback과 해당 시각의 새 배포 로그로 추적.
- `fitz` 구버전 별칭에 대한 FutureWarning 출력 확인. 바로 코드 일괄 변경하기보다는 PyMuPDF 호환성 테스트 이후 점진적 변경 검토.
- Streamlit 공식 문서에 따라 Community Cloud에서 **비활동 앱 절전(hibernation)**은 정상 플랫폼 동작일 수 있음. [관리 문서](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app) 참조. **'잠듦'과 앱 충돌/무한 재시작은 다르게 판단**하고, App 상태 및 로그를 우선 확인.
- Community Cloud Python 버전 변경은 **앱 관리 설정/재배포**가 수반될 수 있어 이번 점검에서 강행하지 않음. 버전 변경 가이드: [공식 문서](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app/upgrade-python).
- Gemini API와 Supabase API 키는 코드·이슈·홍보 메시지에 공개하지 않음. 외부 사용자에게는 비로그인 + 가상/공개 테스트 자료 사용을 권장.

## 운영 중 사용자 보호 및 피드백

- 구분: **운영 DB 저장 동작과 PDF 자동 분석의 정합성은 다름.** 사용자가 명시적으로 저장을 요청할 때만 DB에 반영하고, 기존 자료를 덮어쓰지 않도록 설계.
- `app_pages/report.py`에 회계연도·원본 대조 상태, 직원 수 기준일 미기록 및 과거 AI 의견/오탈자/실사 테스트 메모를 **검토용 경고**로 표시. 저장된 AI 의견이나 기업정보는 자동 변경·재작성하지 않음.
- 외부 체험 피드백은 [GitHub Issues](https://github.com/shk4065/HYU-AI-Credit-Analysis/issues) 또는 [데모 안내서](DEMO_TEST_GUIDE.md)를 사용. 개인정보·실제 고객 PDF·서비스 토큰은 공개 채널에 기록하지 않음.
- **완료된 것:** DB RLS/구조·운영 건수 확인, 공개 PDF 기반 B 계산 회귀, 게스트 저장차단 코드 검사, 보고서 품질 보조 도구·테스트, 제출 기록.
- **남은 것:** 관리자 UI의 비밀번호 보호 기능 활성화 여부 결정, 실제 다른 사용자 두 계정 교차 테스트(현재 계정 없음), 외부 체험 인원 및 실제 피드백 확인, 최신 배포 Streamlit 런타임의 실시간 상태 확인.

## 배포 직전 간단 점검

1. GitHub Actions PR 테스트 통과 및 main 병합 확인.
2. 앱 첫 화면 로그인/비로그인 체험 진입과 데이터 격리 안내 확인.
3. 가상·공개 사업보고서로 재무→기업→실사→TXT 출력 테스트.
4. 다른 계정 정보·PDF 원본·인증 토큰이 GitHub PR/이슈/홍보 자료에 없음을 재점검.
5. 접속/재시작 장애 발생 시 새 로그의 **발생시각·오류 유형만** 비식별 기록.
6. 사용자 의견과 실제 외부 홍보 반응은 **받은 후에만** 기록하고 허위 Star 수·후기를 기재하지 않음.
