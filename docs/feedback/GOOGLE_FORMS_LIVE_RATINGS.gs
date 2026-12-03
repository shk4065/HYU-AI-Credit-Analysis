/**
 * AI 기업진단 서비스 · Google Forms 평점 자동집계
 *
 * 원본 응답 시트와 같은 스프레드시트의 Apps Script에 붙여 넣으세요.
 * 1회 installLiveRatings() 실행 → '설문 평점 집계' 탭 생성 + 폼 제출 트리거 설치.
 * 이후 새 응답이 올 때 자동 갱신되며, 사용자가 새로고침할 필요가 없습니다.
 *
 * 응답 개인식별/자유서술 내용은 집계 탭에 복사하지 않습니다.
 * 기준: 점수 1–5, '5점', '매우 만족/만족/보통/불만족/매우 불만족',
 *       '매우 그렇다/그렇다/보통/그렇지 않다/전혀 그렇지 않다'.
 * 문항의 의도가 모호한 숫자(나이, 연도, 번호)는 자동 평점 후보에서 제외합니다.
 */

const LIVE_RATING_CONFIG = {
  dashboard: '설문 평점 집계',
  sourceSheet: '', // 비우면 '설문 평점 집계'를 제외한 첫 '설문지 응답' 시트 자동 탐색
  min: 1,
  max: 5,
};

function installLiveRatings() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  refreshLiveRatings();
  const functionName = 'refreshLiveRatingsOnSubmit';
  // Duplicate triggers would cause repeated updates.
  ScriptApp.getProjectTriggers().forEach(trigger => {
    if (trigger.getHandlerFunction() === functionName) {
      ScriptApp.deleteTrigger(trigger);
    }
  });
  ScriptApp.newTrigger(functionName).forSpreadsheet(ss).onFormSubmit().create();
  SpreadsheetApp.getUi().alert(
    '설정 완료: 새 설문 응답이 들어올 때마다 [' +
    LIVE_RATING_CONFIG.dashboard + '] 시트가 자동으로 갱신됩니다.'
  );
}

function refreshLiveRatingsOnSubmit(e) {
  refreshLiveRatings();
}

function chooseResponseSheet_(ss) {
  if (LIVE_RATING_CONFIG.sourceSheet) {
    const explicit = ss.getSheetByName(LIVE_RATING_CONFIG.sourceSheet);
    if (!explicit) throw new Error('응답 시트 이름이 일치하지 않습니다.');
    return explicit;
  }
  const sheets = ss.getSheets().filter(s => s.getName() !== LIVE_RATING_CONFIG.dashboard);
  const expected = sheets.filter(s => /설문지\s*응답|form\s*responses|응답\s*시트/i.test(s.getName()));
  if (expected.length === 1) return expected[0];
  if (sheets.length === 1) return sheets[0];
  throw new Error('응답 시트가 여러 개입니다. LIVE_RATING_CONFIG.sourceSheet에 정확한 이름을 입력해 주세요.');
}

function normalizeScore_(value) {
  if (value === null || value === '') return null;
  if (typeof value === 'number') {
    return Number.isInteger(value) && value >= 1 && value <= 5 ? value : null;
  }
  const str = String(value).trim().replace(/\s+/g, ' ');
  const direct = str.match(/^([1-5])\s*(점|점\s*만점|\/\s*5|★)?$/);
  if (direct) return Number(direct[1]);
  const compact = str.replace(/\s/g, '');
  const choices = {
    '매우만족': 5, '만족': 4, '보통': 3, '불만족': 2, '매우불만족': 1,
    '매우그렇다': 5, '그렇다': 4, '전혀그렇지않다': 1, '그렇지않다': 2,
    '매우좋음': 5, '좋음': 4, '보통이다': 3, '나쁨': 2, '매우나쁨': 1
  };
  return Object.prototype.hasOwnProperty.call(choices, compact) ? choices[compact] : null;
}

function isRatingQuestion_(header, values) {
  const title = String(header || '').trim();
  if (!title) return false;
  // Avoid counting identifiers, age, timestamps and free-text questions.
  if (/타임스탬프|timestamp|날짜|시간|이메일|email|연락|성명|이름|학번|나이|연령|번호|개선|의견|불편|오류|기타/i.test(title)) {
    return false;
  }
  const meaningful = values.filter(v => v !== '' && v !== null);
  if (!meaningful.length) return false;
  const numericShare = meaningful.filter(v => normalizeScore_(v) !== null).length / meaningful.length;
  return numericShare >= 0.8 &&
      (/만족|평가|평점|점수|정확|사용성|편리|이해|추천|도움|화면|속도|유용|신뢰|전반|기능|품질|가독성|ui|ux|rating|score/i.test(title) ||
       meaningful.some(v => typeof v === 'string' && /(만족|그렇다|좋음|나쁨)/.test(v)));
}

function refreshLiveRatings() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const source = chooseResponseSheet_(ss);
  const table = source.getDataRange().getValues();
  const headers = table.length ? table[0] : [];
  const responses = table.slice(1).filter(row => row.some(value => value !== '' && value !== null));

  const outputs = [];
  for (let col = 0; col < headers.length; col++) {
    const column = responses.map(row => row[col]);
    if (!isRatingQuestion_(headers[col], column)) continue;
    const scores = column.map(normalizeScore_).filter(score => score !== null);
    const distribution = [1, 2, 3, 4, 5].map(x => scores.filter(score => score === x).length);
    const avg = scores.length ? scores.reduce((a, b) => a + b, 0) / scores.length : null;
    outputs.push([
      String(headers[col]), scores.length,
      avg === null ? '' : Math.round(avg * 100) / 100,
      ...distribution,
      responses.length - scores.length
    ]);
  }

  const dashboard = ss.getSheetByName(LIVE_RATING_CONFIG.dashboard) ||
      ss.insertSheet(LIVE_RATING_CONFIG.dashboard);
  dashboard.clearContents();
  dashboard.getRange('A1').setValue('AI 기업진단 서비스 · 사용자 만족도 자동집계');
  dashboard.getRange('A2').setValue('총 설문 응답 수');
  dashboard.getRange('B2').setValue(responses.length);
  dashboard.getRange('A3').setValue('마지막 갱신');
  dashboard.getRange('B3').setValue(new Date()).setNumberFormat('yyyy-mm-dd hh:mm:ss');
  dashboard.getRange('A4').setValue('집계 기준');
  dashboard.getRange('B4').setValue('1~5점 평점만 · 응답 누락 제외 · 개별 응답 비공개');

  const startRow = 6;
  const colNames = ['문항', '평점 응답 수', '평균 (5점)', '1점', '2점', '3점', '4점', '5점', '미응답/비평점'];
  dashboard.getRange(startRow, 1, 1, colNames.length).setValues([colNames]);
  if (outputs.length) {
    dashboard.getRange(startRow + 1, 1, outputs.length, colNames.length).setValues(outputs);
    dashboard.getRange(startRow + 1, 3, outputs.length, 1).setNumberFormat('0.00');
  } else {
    dashboard.getRange(startRow + 1, 1).setValue(
      '집계할 1~5점 문항을 자동으로 찾지 못했습니다. 원본 문항 제목·응답을 확인해 주세요.'
    );
  }
  dashboard.setFrozenRows(6);
  dashboard.getRange(startRow, 1, 1, colNames.length).setFontWeight('bold');
  dashboard.autoResizeColumns(1, colNames.length);
}
