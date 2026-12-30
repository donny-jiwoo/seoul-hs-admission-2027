# 2027학년도 서울특별시 고등학교 입학전형 기본계획(변경) 웹 정리본

서울특별시교육청 공고 제2026–318호를 웹에서 찾아보기 쉽게 옮긴 **비공식 시범 자료**입니다. 내용이 다르면 공고 원문이 우선합니다.

## 처음 한 번만 하는 설정

1. **Settings → Pages → Build and deployment → Source**를 **GitHub Actions**로 고릅니다.
2. **Actions → 사이트 게시 → Run workflow**를 누릅니다.

## 내용 고치기

고칠 `.qmd` 파일을 GitHub에서 열어 연필 아이콘으로 수정하고 저장(Commit)하면 사이트가 자동으로 갱신됩니다.

| 파일 | 내용 |
|---|---|
| `index.qmd` | 첫 화면 |
| `01`~`05` | 본문 Ⅰ~Ⅴ |
| `a01`~`a11` | 붙임 1~11 |
| `styles.css`, `reader.html` | 디자인과 읽기 도구 막대(글자 크기, 글꼴, 배경) |
| `fonts/` | 글꼴(Pretendard, Noto Serif KR, SIL Open Font License) |
| `files/` | 공고 원문(hwpx) |
| `tools/convert.py` | hwpx를 qmd로 바꾸는 변환기. 다시 실행하면 본문·붙임 파일을 새로 씁니다. |
