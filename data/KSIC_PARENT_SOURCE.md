# 한국표준산업분류(제11차) 상위 코드 자료

- 공식 기준: 통계청 고시 제2024-2호, 2024년 7월 1일 시행. https://mods.go.kr/board.es?act=view&bid=107&list_no=428660&mid=a10403040000
- 원자료의 공개 미러: https://github.com/urbanjj/KSIC/tree/db70a93738166a9e8ea92eefd00d2cedebba465c/data-raw
- 고정된 커밋의 `11th.zip` 내 `KSIC_11th.xlsx`에서 3자리(234개), 4자리(501개) 코드와 국문 명칭만 추출. 공식 개정 보도자료의 분류 개수와 대조. https://mods.go.kr/board.es?act=view&bid=246&list_no=428849&mid=a10301150000
- 기존 `ksic11_5digit.csv`와 별도로 저장. 원문 코드의 선행 0 보존. 상위 코드에서 임의로 하위 업종을 추정하지 않음.
- 배포 시 외부 서비스 호출 없이 로컬 CSV 사용. 과거 코드 및 미확인 코드의 경우 코드 원문 그대로 표시.
