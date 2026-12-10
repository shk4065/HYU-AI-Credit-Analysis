# 독립 AI 예비 엔진 설정

1. https://platform.openai.com/api-keys 에서 별도 프로젝트 API 키를 생성합니다.
2. https://platform.openai.com/settings/organization/billing/overview 에서 API 결제 및 사용 가능 여부를 확인합니다. ChatGPT 구독과 API 요금은 별개입니다.
3. Streamlit Cloud 앱 Settings > Secrets에 기존 설정을 보존하고 다음 항목을 추가합니다.

```toml
OPENAI_BACKUP_API_KEY = "발급받은 키"
OPENAI_BACKUP_MODEL = "gpt-5.4-mini"
```

키가 없으면 기존 Gemini 흐름만 작동합니다. 공개 DART 비로그인 분석은 화면 안내 후 장애 시 자동 전환합니다. 업로드 문서와 실사 기록은 별도 동의가 있어야 전환됩니다. 429, 5xx 및 연결/시간 초과 오류에만 독립 공급자 요청 1회, 인증 오류나 안전 차단에는 전환하지 않습니다. 예비 API에 실제 분석 입력이 전송되며 store=false를 요청하더라도 제공업체의 별도 데이터 보관 정책이 적용됩니다. 사용량 제한과 과금은 운영자가 관리합니다. API 키는 채팅 또는 GitHub에 공유하지 마세요. 기업분석 화면의 AI 연결 진단에서 예비 AI 최소 호출 테스트를 할 수 있습니다.
