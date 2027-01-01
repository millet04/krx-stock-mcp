<h1 align="center">KRX Stock MCP (version 3)</h1>

공공데이터포털 주식 API (KRX API)를 MCP 도구로 제공하는 서버입니다. 종목명, ticker, ISIN, 시장, 날짜 및 시세 조건으로 **종목정보**와 **주식시세**를 조회할 수 있습니다.

다음은 Codex에 KRX Stock MCP를 등록해 사용한 화면입니다.

<div align="center">

<img src="images/krx-stock-mcp-image2.png" alt="Codex에 등록된 KRX Stock MCP Version 3" width="600">

</div>

## 🛠️ MCP 도구

### `get_stock_info`

한국거래소 상장 종목의 기본정보를 조회합니다. 종목명, ticker, ISIN, 시장 및 날짜 조건을 사용해 검색할 수 있습니다.

### `get_stock_price`

종목별 주식시세를 조회합니다. 날짜 범위와 시장 조건뿐 아니라 등락률, 거래량, 거래대금, 시가총액 등 시세 관련 범위 조건으로 검색할 수 있습니다.

## ✨ 추가 기능

- 종목명을 기준으로 검색하고, 검색 결과가 없을 때 유사한 종목명을 자동으로 찾습니다.
- 단일 날짜 또는 여러 날짜의 데이터를 조회할 수 있습니다.
- 여러 검색 조건을 함께 지정해 원하는 결과만 좁혀볼 수 있습니다.
- 결과가 많은 경우 전체 결과 수와 실제 반환 수, 일부 결과 여부를 확인할 수 있습니다.
- API 키 없이 mock 모드로 설치 및 연동 상태를 확인할 수 있습니다.
- 최신 데이터를 로컬 데이터 파일에 병합하는 업데이트 스크립트를 제공합니다.

## 🗓️ 조회 가능 범위

주식정보와 주식시세는 **2020년 1월 2일부터 전일 기준 가장 최근 개장일까지** 조회할 수 있습니다.

이 서버는 실시간 주가 조회를 제공하지 않습니다. 당일 데이터가 아직 API에 반영되지 않았거나 장중인 경우에는 조회할 수 없으며, 현재 주가를 요청하면 전일 기준 가장 최근 개장일의 데이터를 조회합니다.

## 📦 설치

Python 3.13 이상을 권장합니다.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
```

## 🔑 API 사용 신청

API 모드로 사용하려면 공공데이터포털에서 다음 절차를 진행해야 합니다.

1. [공공데이터포털](https://www.data.go.kr/)에 로그인한 후 마이페이지에서 개인 API 인증키를 발급합니다.
2. [주가 시세 API](https://www.data.go.kr/data/15094808/openapi.do)에서 활용신청을 합니다.
3. [종목 정보 API](https://www.data.go.kr/data/15094775/openapi.do)에서 활용신청을 합니다.

발급받은 인증키는 소스 코드나 `config.toml`에 직접 기록하지 말고 `API_KEY` 환경변수 또는 MCP 클라이언트 설정의 `env` 항목으로 등록합니다.

## ⚙️ 설정

`config.toml`에서 서버와 API 실행 모드를 설정합니다.

```toml
[server]
server_name = "krx-stock-mcp"
transport = "stdio"
host = "127.0.0.1"
port = 8000
path = "/mcp"

[api]
mode = "api" # api 또는 mock
timeout = 30
```

API 모드에서는 API 키를 환경변수로 주입합니다.

```powershell
$env:API_KEY = "발급받은_API_KEY"
```

API 키 없이 테스트하려면 `[api]`의 `mode`를 `mock`으로 설정합니다.

## ▶️ 실행

### 로컬 stdio

```powershell
.\.venv\Scripts\python.exe main.py --config config.toml
```

API 키는 실행 터미널의 환경변수 대신 MCP 클라이언트 설정에 등록할 수 있습니다. mock 모드에서는 `API_KEY`가 필요하지 않습니다.

Codex의 `config.toml`에는 다음과 같이 등록합니다.

```toml
[mcp_servers.krx-stock-mcp]
command = "C:/Users/kimmi/project/krx-stock-mcp/.venv/Scripts/python.exe"
args = [
  "C:/Users/kimmi/project/krx-stock-mcp/main.py",
  "--config",
  "C:/Users/kimmi/project/krx-stock-mcp/config.toml"
]
env = { API_KEY = "발급받은_API_KEY" }
```

Claude Desktop의 `claude_desktop_config.json`에는 다음과 같이 등록합니다. Windows에서는 일반적으로 `%APPDATA%\Claude\claude_desktop_config.json`에 있습니다.

```json
{
  "mcpServers": {
    "krx-stock-mcp": {
      "command": "C:/Users/kimmi/project/krx-stock-mcp/.venv/Scripts/python.exe",
      "args": [
        "C:/Users/kimmi/project/krx-stock-mcp/main.py",
        "--config",
        "C:/Users/kimmi/project/krx-stock-mcp/config.toml"
      ],
      "env": {
        "API_KEY": "발급받은_API_KEY"
      }
    }
  }
}
```

경로는 자신의 프로젝트 위치에 맞게 바꾸고, 설정 후 Codex 또는 Claude Desktop을 완전히 종료한 뒤 다시 시작합니다.

### Streamable HTTP

```powershell
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

외부에서 접근하거나 여러 worker를 사용할 때는 다음처럼 실행할 수 있습니다.

```bash
./run-application.sh --host 0.0.0.0 --port 8000 --workers 2 --api-key "$API_KEY"
```

MCP endpoint는 `http://127.0.0.1:8000/mcp`, 상태 확인 endpoint는 `GET /health`입니다.

## 🔄 데이터 업데이트

API에서 최신 데이터를 조회해 기존 `data/stock_info_*.json`, `data/stock_price_*.json` 파일에 중복을 제거하고 병합합니다. 기본적으로 기존 파일의 `.bak` 백업을 생성합니다.

이 데이터 파일은 MCP 도구가 직접 반환하는 결과가 아니라 Resolver가 종목명을 보완 검색할 때 사용합니다. 사용자가 입력한 종목명이 API에서 정확히 검색되지 않으면 Resolver가 이 파일의 종목명 목록과 비교해 가장 유사한 종목을 찾고, 해당 종목 코드로 다시 조회합니다. 따라서 새로운 종목이나 변경된 종목명이 검색되도록 주기적으로 최신 데이터를 반영하는 것이 좋습니다.

```powershell
$env:API_KEY = "발급받은_API_KEY"
.\.venv\Scripts\python.exe scripts\update_stock_data.py
```

```powershell
.\.venv\Scripts\python.exe scripts\update_stock_data.py --date 20261230
.\.venv\Scripts\python.exe scripts\update_stock_data.py --dry-run
```

## 🔒 보안 주의사항

- API 키를 소스 코드나 `config.toml`에 직접 기록하지 마세요.
- API 키는 `API_KEY` 환경변수 또는 실행 인자로 주입하세요.
- 외부 공개 HTTP 서비스는 HTTPS, 방화벽, 인증 정책과 함께 운영하세요.
