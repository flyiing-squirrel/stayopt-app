# Streamlit Community Cloud 배포 준비

## 준비한 상태

- 저장소 루트의 app.py, requirements.txt, packages.txt, .streamlit/config.toml을 제공합니다.
- 주 의존성 7개 버전을 고정했으며 Python 3.12의 독립 가상환경에서 설치 및 테스트했습니다.
- 모델 학습은 LightGBM n_jobs=2, 공개 데이터 분리 캐시 2개/1시간, 모델 캐시 2개/1시간, 백테스팅 캐시 6개/30분으로 제한합니다.
- 위험–수익 곡선은 기본 비활성이고, 필요할 때만 여러 위험 조건을 계산합니다.
- 업로드 CSV는 최대 10MB이며 세션 전용 모델/재생 결과만 보관합니다. 공개 전역 캐시에 업로드를 저장하지 않습니다.
- Linux LightGBM 실행에 필요한 libgomp1을 packages.txt에 선언했습니다.
- GitHub Actions에서 설치, 구문 검사, 단위 테스트, UI 테스트, 전체 백테스팅을 실행하도록 작성했습니다.
- GitHub 업로드나 Community Cloud 실제 공개 배포는 아직 수행하지 않았습니다. Linux CI도 저장소에 올리기 전에는 실행되지 않습니다.

## 배포할 저장소

압축 파일 내부의 stayopt_app 폴더 **내용물**을 새 저장소 루트에 넣습니다.
상위 K-water 폴더나 다른 프로젝트·개인 파일을 함께 올리지 않습니다.

```text
app.py
src/
data/hotel_bookings.csv
requirements.txt
packages.txt
.streamlit/config.toml
.github/workflows/checks.yml
```

validation_results, .venv, __pycache__, secrets.toml은 Git 업로드 대상에서 제외했습니다.
데이터 출처와 저자 표시는 DATA_ATTRIBUTION.md에 있습니다. secrets가 필요한 외부 서비스는 현재 없습니다.

## 배포 절차

1. 새 GitHub 저장소에 위 파일들을 올립니다.
2. Actions의 StayOpt checks 작업이 Linux에서 통과하는지 확인합니다.
3. Streamlit Community Cloud에서 GitHub 저장소·브랜치·진입 파일 app.py를 지정합니다.
4. Advanced settings에서 Python 3.12를 선택합니다. 로컬과 같은 Python 계열을 유지합니다.
5. 사용 가능한 *.streamlit.app 이름을 지정하고 배포합니다.
6. 배포 로그의 의존성 설치, libgomp1, 데이터 경로 오류를 확인합니다.
7. 익명 브라우저에서 기본 화면, 프리셋 3종, 호텔·모델 전환, 단건 설명, 다운로드를 확인합니다.
8. 최초 로딩과 동시 접속을 별도로 측정합니다. 로컬 Windows 메모리·성능 측정은 클라우드 보장이 아닙니다.

공식 안내:
- https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
- https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies
- https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app

## 로컬 재현 (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tests/smoke_app.py
.\.venv\Scripts\python.exe validate_hotel_data.py --all-modes --presets --output-dir validation_results/yield_release
.\.venv\Scripts\python.exe validate_yield_stress.py
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## 평가 결과 해석

- 가격 보호 규칙은 검증 코호트에서 고정했으며 테스트 이익을 보고 재조정하지 않았습니다.
- 용량 50%·75%와 위험 상한 2%·5%·10%의 민감도 분석을 기본 용량 결과와 분리합니다.
- 취소 잠재 금액은 실제 손실이 아닙니다. SHAP은 보정 전 로그오즈 기여이며, 보정 후 확률의 %p 분해가 아닙니다.

## 공통 엔진 릴리스 추가 확인

- 탭 5개와 단건/배치의 분리된 기준 재고를 확인합니다.
- examples/requests_ko.csv를 일괄 판정에 업로드하고, 순차 접수 계획과 examples/inventory_ko.csv를 연결합니다.
- 요청/재고 매핑, 단가/총액 변환, 조건부 최소 단가, 판정 불가 사유, 다운로드를 확인합니다.
- 단건과 순차 배치는 같은 판정 규칙을 사용하지만 서로 다른 기준 재고나 확률을 입력하면 결과가 달라집니다.
- 원논문 정보 시점 감사를 확인합니다. ADR와 보증금은 거래·지급 기반이며 도착 하루 전 스냅샷 성능을 최초 접수 시점 성능으로 홍보하지 않습니다.
- 피처 실험은 앱 모델과 분리되어 있으며 CI에서 python validate_feature_experiments.py로 재현합니다.
- Windows에서 검증한 결과와 원격 Linux CI/Community Cloud 배포 결과는 구분합니다. 공개 배포와 원격 CI 실행은 여전히 별도 단계입니다.


최신 사용자 작업 흐름: [전체 탭 UX 점검·변경·검증](docs/WORKFLOW_UX.md). 추가 점검 명령: `python tests/smoke_workflows.py`.


최신 화면 구조: [예약 검토 작업대와 실사용 검증](docs/REVIEW_WORKBENCH.md). 우선 확인할 예약의 행을 선택해 바로 상세 진단·접수 판정을 검토하며, 상단 접수 재고 연결을 모든 검토 화면에서 공유합니다.


최신 변경: [지표별 캘린더·운영자용 설명·기간 검토](docs/CALENDAR_METRICS_RANGE.md). 여러 날짜 예제는 `examples/multiday_requests.csv`와 `examples/multiday_inventory.csv`입니다.
