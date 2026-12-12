# 심사·평가 시스템 V1

Python Flask + HTML + CSS 기반의 심사·평가 시스템입니다. JavaScript 없이 HTML 폼과 서버 렌더링으로 동작하며, 중계판은 5초마다 자동 새로고침됩니다.

## 주요 기능
- 관리자 로그인 / 심사위원 개인 PIN 로그인
- 심사위원 수 설정 (기본 7명, 1~30명)
- 선수 등록 및 삭제
- 심사위원별 점수 2개 입력 및 제출
- 최댓값, 최솟값 제외 평균 계산
- 모든 활성 심사위원의 제출이 완료되면 합산점수 평균 계산
- 관리자가 직접 다음 선수로 전환
- 전체 제출 전에는 다음 선수 이동 차단
- 제출 마감 전 심사위원 본인의 점수 수정 가능
- 중계판의 선수 심사 / 전체 랭킹 화면 전환
- SQLite 기본 지원, PostgreSQL 연결 지원

## 실행 방법 (Windows)

1. Python 3.10 이상을 설치합니다.

https://www.python.org 접속
<img width="1205" height="531" alt="image" src="https://github.com/user-attachments/assets/d3d6b2bf-5e5b-4274-9f90-65143cd5e177" />
<img width="656" height="413" alt="image" src="https://github.com/user-attachments/assets/da26c592-1059-40d6-aec5-e528daff3183" />


2. 압축을 푼 폴더에서 터미널(CMD 또는 PowerShell)을 엽니다. (win버튼 + R -> cmd 입력)
<img width="413" height="223" alt="image" src="https://github.com/user-attachments/assets/177b7d6f-969a-4d4e-93f7-7cb39ffd38e2" />


3. 가상환경을 만들고 활성화합니다.


```powershell
cd 압축을 푼 폴더 경로(절대경로)
py -m venv .venv
.venv\Scripts\activate
```
## 절대경로 보는법
<img width="247" height="235" alt="image" src="https://github.com/user-attachments/assets/04aab3b5-17e9-4e5c-972e-13128261b354" />




4. 필요한 패키지를 설치합니다.

```powershell
pip install -r requirements.txt
```

5. 서버를 실행합니다.

```powershell
python app.py
```

첫 실행 시 터미널에 **관리자 비밀번호와 최초 심사위원 7명의 PIN**이 표시됩니다. 반드시 따로 저장하세요. 비밀번호/PIN은 화면에 다시 표시되지 않습니다.

6. 브라우저에서 `http://127.0.0.1:5000`을 엽니다.


## 같은 Wi-Fi의 다른 기기에서 접속

서버를 실행한 PC의 사설 IP 주소를 확인한 뒤, 다른 기기에서 다음처럼 접속합니다.

`http://서버PC의IP주소:5000`

Windows 방화벽에서 Python의 사설 네트워크 통신을 허용해야 할 수 있습니다. 서버를 실행하는 PC가 켜져 있어야 합니다.

## Wi-Fi 같은지 확인하기
컴퓨터에서 확인하기
1. 윈도우 키 + R
2. cmd 입력 후 엔터
3. 다음 명령어 입력
```powershell
ipconfig
```

무선 LAN 어댑터 Wi-Fi 항목에서 IPv4 주소를 확인해.

예: 192.168.0.15

스마트폰에서 확인하기 (갤럭시)
1. 설정
2. 연결 → Wi-Fi
3. 현재 연결된 와이파이의 톱니바퀴 클릭
4. IP 주소 확인

(아이폰, 아이패드)
1. 설정 앱 열기
2. Wi-Fi 선택
3. 현재 연결된 와이파이 오른쪽의 ⓘ 버튼 누르기
4. 아래로 내려서 IPv4 주소 항목 찾기
5. IP 주소 확인하기


비교하기
- 컴퓨터: 192.168.0.15
- 휴대폰, 패드: 192.168.0.23

앞에 세 부분 192.168.0 이 같다면 같은 네트워크

## 배포 및 다중 기기 운영

인터넷에 공개 배포할 때는 PostgreSQL 데이터베이스와 HTTPS가 제공되는 호스팅 환경을 사용하세요. `DATABASE_URL` 환경 변수에 PostgreSQL 접속 주소를 설정하면 됩니다. `SECRET_KEY`와 `ADMIN_PASSWORD`도 배포 환경의 비밀 환경 변수로 지정하세요.

예시 환경 변수:

- `DATABASE_URL=postgresql://사용자:비밀번호@호스트:5432/데이터베이스`
- `SECRET_KEY=충분히_긴_무작위_문자열`
- `ADMIN_PASSWORD=직접_정한_강력한_관리자_비밀번호`

Gunicorn 실행 예시:

```bash
gunicorn -w 2 -b 0.0.0.0:8000 app:app
```

## 점수 계산

각 심사위원의 합산 점수 = 점수1 + 점수2 + 점수3

최종 평균 = 모든 활성 심사위원 합산 점수의 합 / 활성 심사위원 수

모든 활성 심사위원이 제출하기 전에는 최종 평균을 표시하지 않고, 랭킹에도 포함하지 않습니다.

## V1 참고사항
- 현재 점수 입력은 항목별 0점 이상이며 소수 둘째 자리까지 입력할 수 있습니다. 최대 점수 제한은 아직 정하지 않았습니다.
- 점수 입력 화면과 중계판은 서버에서 HTML을 생성합니다. 중계판 갱신 주기는 5초입니다.
- 초기 버전에는 사용자 계정 생성, 비밀번호 재설정 UI, 감사 로그, 파일 백업 UI가 포함되어 있지 않습니다.
- 인터넷에 공개하기 전에는 관리자 비밀번호/PIN을 안전하게 보관하고 HTTPS를 적용하세요.
