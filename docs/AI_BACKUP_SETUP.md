# 무료 예비 AI 설정 (발표·체험용)
1. https://console.groq.com/keys 에서 무료 계정으로 API 키를 발급합니다.
2. Groq 계정이 Free Plan인지 확인합니다. 결제 등록·Developer 업그레이드는 하지 않습니다.
3. Streamlit 앱 Settings > Secrets에 다음 항목만 추가합니다. 기존 DART, Gemini, Supabase 설정을 유지합니다.

```toml
GROQ_API_KEY = "발급받은 키"
GROQ_BACKUP_MODEL = "openai/gpt-oss-120b"
```

키가 없으면 기존 Gemini 흐름을 사용합니다. 유료 OpenAI 키는 이 버전에서 읽지 않습니다. Groq 사용량 제한은 https://console.groq.com/settings/limits 에서 확인합니다. 무료 한도를 초과하면 기존 분석을 보존하고 제한 분석 선택지를 표시합니다. 공개 DART 비로그인 분석은 안내 후 전환하며, 기타 자료와 보고서·실사는 별도 동의가 필요합니다. 원문 일부 발췌·출력 제한으로 품질 차이가 있을 수 있습니다. 자료를 실제 신용판단에 사용하지 마세요. https://console.groq.com/docs/your-data 에서 보관 정책과 데이터 설정을 확인하세요. 발표 후 Groq 키를 폐기하고 Secrets에서 제거할 수 있습니다.
