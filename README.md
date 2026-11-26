# Smart Quiz Classroom 課堂搶答系統

NCU SE6005 軟體工程期末專題（SpecKit 組）。一套在本機執行、以「組」為單位的課堂搶答系統：

- 教師以自己的 Google 帳號授權後，系統直接列出他雲端硬碟裡的 **Google Sheets**，點選學習單即匯入，系統從線上試算表讀出題目與填空格（不需要貼連結）
- 教師建立活動、輸入標準答案、開始搶答，所有題目同時開放作答（每題／每個題組各自計分）
- 學生以組為單位作答，系統依伺服器收到的時間自動判斷對錯、計分與排名，所有人的畫面自動同步
- 活動結束後教師檢視結果，並把各題搶答成功的答案**直接寫回原本那份 Google Sheets 的填空格**

本專案以 [Spec Kit](https://github.com/github/spec-kit) 流程開發（constitution → specify → clarify → plan → tasks → implement），並採用 Diagram First Development（PlantUML）。

- 技術：Python 3.11、Django 5.2、SQLite、Google Sheets API v4（OAuth 2.0），套件以 `uv` 管理
- 角色：教師（Teacher）、學生（Student）

---

## 目錄

1. [規格文件位置](#規格文件位置)
2. [環境需求](#環境需求)
3. [Google Cloud 設定（第一次使用必做）](#google-cloud-設定第一次使用必做)
4. [安裝與啟動](#安裝與啟動)
5. [使用流程](#使用流程)
6. [作答與計分規則](#作答與計分規則)
7. [執行測試](#執行測試)
8. [專案結構](#專案結構)
9. [資料表](#資料表)
10. [安全性與機敏資料](#安全性與機敏資料)
11. [已知限制](#已知限制)
12. [第三方套件與資料來源](#第三方套件與資料來源)

---

## 規格文件位置

| 文件 | 路徑 |
|---|---|
| Constitution（專案原則） | [.specify/memory/constitution.md](.specify/memory/constitution.md) |
| Spec（需求、User Story、FR、edge cases） | [specs/001-smart-quiz-classroom/spec.md](specs/001-smart-quiz-classroom/spec.md) |
| Plan（架構與技術選擇） | [specs/001-smart-quiz-classroom/plan.md](specs/001-smart-quiz-classroom/plan.md) |
| Research（技術決策與替代方案） | [specs/001-smart-quiz-classroom/research.md](specs/001-smart-quiz-classroom/research.md) |
| 資料模型 | [specs/001-smart-quiz-classroom/data-model.md](specs/001-smart-quiz-classroom/data-model.md) |
| 介面合約（HTTP、Guided Notes） | [specs/001-smart-quiz-classroom/contracts/](specs/001-smart-quiz-classroom/contracts/) |
| Tasks（實作任務清單） | [specs/001-smart-quiz-classroom/tasks.md](specs/001-smart-quiz-classroom/tasks.md) |
| UML 圖（元件、類別、循序） | [diagrams/](diagrams/) |
| 團隊決策紀錄 | [docs/decision-log.md](docs/decision-log.md) |
| 共同需求 | [docs/common-requirements.md](docs/common-requirements.md) |
| 人工驗證紀錄 | [docs/manual-verification.md](docs/manual-verification.md) |

---

## 環境需求

- [uv](https://docs.astral.sh/uv/)（會自動下載 Python 3.11）
- 一個 Google 帳號，以及可以編輯的 Google Sheets 學習單
- 瀏覽器。測試多個角色時，要用不同瀏覽器或不同模式（例如 Chrome、Chrome 無痕、Edge）；同一個瀏覽器的無痕視窗彼此共用登入狀態
- （選用）Java 17+，只有重新產生 UML 圖時才需要

---

## Google Cloud 設定（第一次使用必做）

系統透過 Google Sheets API 直接讀寫線上試算表，需要一組 OAuth 用戶端。每位要執行系統的組員都要做一次（或由一人建立後，把下載的 JSON 私下傳給組員，**不要放進 Git**）。

1. 到 [Google Cloud Console](https://console.cloud.google.com/) 建立一個專案。
2. **APIs & Services → Library**，搜尋並啟用 **Google Sheets API** 與 **Google Drive API**。
3. **Google Auth Platform（OAuth consent screen）**：
   - User type 選 **External**，填入應用程式名稱與聯絡 email
   - Audience 維持 **Testing**，並在 **Test users** 加入 Demo 時要登入的 Google 帳號
4. **Clients → Create client**：
   - Application type：**Web application**
   - Authorized redirect URIs 加入：`http://127.0.0.1:8000/manage/guided-notes/google/callback/`
5. 建立後下載 JSON，存到**專案資料夾以外**的位置，例如 `C:\Users\<你>\secrets\smart-quiz-client.json`。

> 第一次授權時 Google 會顯示「Google 尚未驗證這個應用程式」，這是 Testing 模式的正常提示，點「繼續」即可。
>
> 系統會要求兩項權限，**兩項都要勾選**：
> - **查看、編輯、建立及刪除你的 Google 試算表**：讀取學習單、寫回答案（實際上只會寫入作答格）
> - **查看 Google 雲端硬碟檔案的相關資訊**：列出你的試算表名稱與修改時間，讓你直接點選；**看不到檔案內容，也不能修改任何檔案**

---

## 安裝與啟動

在專案根目錄執行。設定可以放在專案根目錄的 `.env` 檔（**已被 `.gitignore` 排除，絕對不要提交**），也可以在終端機設定環境變數；兩者都有時以終端機為準。

### 建議：使用 `.env`

```powershell
copy .env.example .env      # macOS／Linux：cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"   # 產生一組 SECRET_KEY
```

編輯 `.env`，填入剛產生的 `DJANGO_SECRET_KEY`、`DJANGO_DEBUG=true`，以及 OAuth 用戶端 JSON 的路徑（JSON 請放在專案資料夾以外），例如：

```
DJANGO_SECRET_KEY=<剛產生的值>
DJANGO_DEBUG=true
GOOGLE_OAUTH_CLIENT_SECRETS_FILE=C:\Users\<你>\secrets\smart-quiz-client.json
```

之後每次只要：

```powershell
uv sync
uv run python manage.py migrate
uv run python manage.py createsuperuser   # 第一次才需要；superuser 會自動設為 Teacher
uv run python manage.py runserver
```

`.env` 只支援簡單的 `KEY=VALUE`（`#` 開頭為註解，值可加引號）。修改 `.env` 後要重新啟動 `runserver`。

### 或者：在終端機設定（Windows PowerShell）

每次開新終端機都要重新設定。

```powershell
$env:DJANGO_SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(48))"
$env:DJANGO_DEBUG = "true"
$env:GOOGLE_OAUTH_CLIENT_SECRETS_FILE = "C:\Users\<你>\secrets\smart-quiz-client.json"
uv sync
uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

### macOS／Linux（bash）

```bash
export DJANGO_SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
export DJANGO_DEBUG=true
export GOOGLE_OAUTH_CLIENT_SECRETS_FILE="$HOME/secrets/smart-quiz-client.json"
uv sync
uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

開啟 **<http://127.0.0.1:8000/accounts/login/>**。

> 請用 `127.0.0.1` 開啟，不要用 `localhost`。Google 會導回 `127.0.0.1`，若一開始用 `localhost`，瀏覽器會視為不同網站，登入狀態不一致，授權會失敗。

### 環境變數

| 變數 | 必填 | 說明 |
|---|---|---|
| `DJANGO_SECRET_KEY` | ✅ | 未設定時程式會報 `ImproperlyConfigured` 並停止 |
| `DJANGO_DEBUG` | 本機開發請設 `true` | 設為 `false` 時 `runserver` 不提供靜態檔，頁面不會自動更新 |
| `GOOGLE_OAUTH_CLIENT_SECRETS_FILE` | ✅ | 上一節下載的 OAuth 用戶端 JSON 路徑。未設定時，匯入頁會顯示設定說明 |
| `GOOGLE_OAUTH_REDIRECT_URI` | 選填 | 預設 `http://127.0.0.1:8000/manage/guided-notes/google/callback/`，必須與 Google Cloud 設定的完全一致 |
| `DJANGO_ALLOWED_HOSTS` | 選填 | 預設 `localhost,127.0.0.1` |

---

## 使用流程

### 教師

1. 登入後進入教師首頁，**Create Team** 建立組別、**Create Student account** 建立學生（建立時指定組別）。每位學生只屬於一組，可用 **Assign Student to Team** 調整
2. **Import Guided Notes (Google Sheets)** → **Connect Google account**，用自己的 Google 帳號授權
3. 畫面列出你雲端硬碟裡的試算表（最近修改的在最前面，可用名稱搜尋），在學習單那一列按 **Import**。**學習單必須是你能編輯的**：課程提供的範本通常只能檢視，請先在 Google Sheets 選「檔案 → 建立副本」，再匯入副本；只能檢視的試算表會標示 View only，無法匯入。對應頁會列出偵測到的題號、小題與作答格
4. 點 **Create an activity from this spreadsheet**：填活動名稱，依畫面列出的題目順序，每行輸入一題的標準答案
5. **Start** 開始活動 → 進 **Monitor** 即時查看各組作答 → 學生可任意順序作答所有填答格；結束時按 **End（結束搶答）**
6. **Results** 查看每題各組的答案、對錯、速度與正確性名次和分數、搶答成功組別，各組積分合計，以及本活動的操作紀錄
7. **Write winning answers to Google Sheet**：把各題搶答成功的答案寫回原試算表的填空格，可用 **Open Google Sheet** 直接開啟查看

### 學生

1. 登入後進入 **Class activities**
2. 教師開始後，畫面會自動出現作答連結；作答頁一次列出所有填答格，可以照任意順序作答
3. 以組為單位作答，每組每題只能送出一次；題組要整組填完一起送出。送出後畫面顯示本組的答案，組員畫面也會自動鎖住
4. 活動結束後自動跳到結果頁；結束前看不到其他組的答案

---

## 作答與計分規則

依團隊會議決議，詳見 [docs/decision-log.md](docs/decision-log.md)。

| 規則 | 實作方式 |
|---|---|
| 每組每題只能提交一次 | 資料庫唯一限制（team + question）；答錯也不能重交 |
| 作答時間以伺服器為準 | 伺服器收到答案的時間，精確到毫秒，存在 `answer_time` 表 |
| 自動判斷對錯，不需教師確認 | 與教師輸入的標準答案比對（去掉前後空白後必須完全相同） |
| 速度、正確性分開計分 | `score` 表分別存 `speed_rank/points` 與 `correctness_rank/points` |
| 前三名 3／2／1 分 | 速度排名：只有答對的組參加，依收到時間排序；最快的組答錯就由答對中最快的組拿第 1 名 |
| 題組 | 同一題號的小題算一個題組，要整組一起送出，全部答對才算答對 |
| 同時答對並列 | 同一毫秒收到的答案名次相同、下一名順延：名次 1、1、3 → 分數 3、3、1 |
| 搶答成功 | 每題速度第 1 名的答案，匯出時寫回 Google Sheets |

---

## 執行測試

```powershell
uv run python manage.py test   # 已有 .env 時直接執行；否則先設 $env:DJANGO_SECRET_KEY = "test-only-key"
```

最近一次結果（2026-11-25）：**117 tests，全部通過**。

- 測試**不會連線到 Google**：`tests/guided_notes/sheets_fakes.py` 把範例學習單轉成 Google Sheets API 的回應格式，並模擬寫入，因此可以檢查答案是否寫進正確的格子、其他格子是否完全沒變
- 學習單辨識另外以 7 種與範本不同的版面測試（表格位移、10 題、3 個小題的題組、未合併的作答格、多個工作表、英文與同義詞標題），模擬助教使用不同的學習單
- 實際連線 Google 的部分以人工驗證，見 [docs/manual-verification.md](docs/manual-verification.md)

---

## 專案結構

```
smart_quiz/            Django 設定（settings、urls）
apps/
  accounts/            帳號、角色（AccountPermission）、組別、權限檢查
  activities/          活動、題目、狀態轉換、作答單位（單題／題組）、狀態查詢 API
  guided_notes/        Google 授權（google_auth.py）、Drive 清單與 Sheets API（google_sheets.py）、
                       版面辨識（layout_parser.py）、匯入與寫回（services.py）
  submissions/         學生作答、伺服器收件時間
  answer_validation/   答案比對
  scoring/             速度／正確性排名與計分
  results/             活動結果整理
  operation_log/       操作紀錄
templates/             HTML 頁面（base.html 共用版型；教師、學生頁面）
static/css/app.css     共用樣式（無外部 CSS 框架或字型）
static/js/             前端定時更新（polling）
tests/                 自動化測試
specs/                 Spec Kit 規格文件
diagrams/              PlantUML 原始檔與 PNG
samples/guided-notes/  兩份學習單範本的離線 .xlsx 副本（僅作為測試資料）
```

**學習單辨識不使用固定儲存格座標。** 系統從 Google Sheets API 取得每一格的值與合併範圍後，依標題列（題號／題目／作答，含常見同義詞）、合併儲存格、題號與「（1）（2）」小題標記的相對位置，找出題目和作答格。

匯入紀錄（試算表 ID 與作答格對應）存放在 `media/`（已列入 `.gitignore`）。

---

## 資料表

會議確認的 7 張表全部實作，另外依規格新增 3 張：

| 資料表 | 說明 |
|---|---|
| `account` | 帳號（Django 自訂使用者） |
| `account_permission` | 帳號角色（Teacher／Student） |
| `question` | 題目與標準答案 |
| `answer` | 各組答案與對錯 |
| `answer_time` | 伺服器收到答案的時間（毫秒） |
| `score` | 速度與正確性的名次與分數 |
| `operation_log` | 操作紀錄：建組、建學生、分組、匯入、建立活動、開始、結束、作答接受／拒絕、寫回 Google Sheets |
| `activity` | 活動（新增） |
| `team` | 組別（新增） |
| `team_membership` | 學生與組別的對應（新增） |

---

## 安全性與機敏資料

- 程式碼與文件中沒有任何密碼或金鑰；`DJANGO_SECRET_KEY` 與 OAuth 用戶端 JSON 都由環境變數指定
- `.gitignore` 排除 `.env`、`client_secret*.json`、`*credentials*.json`、`token*.json`、`db.sqlite3`、`media/`
- Google 授權只存在教師的伺服器端 session，不會傳到瀏覽器；登出或按 **Disconnect Google account** 即刪除
- 只要求兩項權限：編輯試算表、唯讀查看雲端硬碟檔案清單（看不到內容）。若授權時沒有兩項都勾，系統不會保存授權並要求重新連接
- OAuth 使用 state 與 PKCE 防止偽造的回呼；授權後導回的網址只允許本站路徑
- 寫回 Google Sheets 時以純文字（RAW）寫入，答案不會被當成公式執行
- 寫入前會重新讀取試算表；若版面在匯入後被改動，或作答格已經有內容（例如重複匯出），**一格都不會寫入**
- 學生不能使用任何 Google 相關功能

---

## 已知限制

- **Google 授權以登入期間為單位**：教師每次登入後，第一次匯入或寫回前要按一次 Connect Google account
- **寫回只能執行一次**：作答格有內容就不會再寫入。要重新寫回，需先在 Google Sheets 清空那些作答格
- **正確性排名**：目前所有答對的組都算第 1 名、得 3 分；正式規則尚待團隊決定
- **答案比對**：只去除前後空白；大小寫、全形半形、同義答案都視為不同
- **同步方式**：以定時查詢（polling，約 0.5 秒）更新，不是 WebSocket
- 尚待決定的需求詳見 [spec.md 的 Unresolved Decisions](specs/001-smart-quiz-classroom/spec.md)

---

## 第三方套件與資料來源

直接相依的套件：

| 名稱 | 版本 | 授權 | 用途 |
|---|---|---|---|
| [Django](https://www.djangoproject.com/) | 5.2.19 | BSD-3-Clause | Web 框架 |
| [google-auth](https://github.com/googleapis/google-auth-library-python) | 2.63.1 | Apache-2.0 | Google API 認證 |
| [google-auth-oauthlib](https://github.com/googleapis/google-auth-library-python-oauthlib) | 1.5.0 | Apache-2.0 | OAuth 2.0 授權流程 |
| [requests](https://requests.readthedocs.io/) | 2.34.2 | Apache-2.0 | 呼叫 Google Sheets API |
| [openpyxl](https://openpyxl.readthedocs.io/) | 3.1.5 | MIT | 在記憶體中重建試算表結構，供版面辨識使用 |

間接相依的套件：asgiref、sqlparse（BSD-3-Clause）、tzdata（Apache-2.0）、et-xmlfile（MIT）、oauthlib（BSD-3-Clause）、requests-oauthlib（ISC）、urllib3、charset-normalizer（MIT）、idna（BSD-3-Clause）、certifi（MPL-2.0）、cryptography（Apache-2.0 或 BSD-3-Clause）、cffi（MIT-0）、pycparser（BSD-3-Clause）、pyasn1、pyasn1-modules（BSD-2-Clause）。確切版本以 [uv.lock](uv.lock) 為準。

開發工具：

| 名稱 | 授權 | 用途 |
|---|---|---|
| [PlantUML](https://plantuml.com/) | GPL-3.0（另有 LGPL／Apache／MIT 版本，依下載的 jar 而定） | 產生 UML 圖，僅開發時使用 |
| [Spec Kit](https://github.com/github/spec-kit) | MIT | 規格驅動開發流程與範本 |

資料來源：

- 兩份 Guided Notes 範本（單題、題組＋單題）由課程以 Google Sheets 提供；`samples/guided-notes/*.xlsx` 為其離線副本，僅作為自動化測試資料
- 本專案以 AI 代理開發，規格與程式碼由 AI 產生，經自動化測試與人工驗證確認

重新產生 UML 圖：

```bash
java -jar plantuml.jar "./diagrams/*.puml"
```
