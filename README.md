# Smart Quiz Classroom 課堂搶答系統

NCU SE6005 軟體工程期末專題。一套在本機執行、以「組」為單位的課堂搶答系統：
教師匯入學習單（Google Sheets 匯出的 `.xlsx`）、建立活動並輸入標準答案、開始搶答；
學生以組為單位作答，系統依伺服器收到的時間自動判斷對錯、計分與排名；
活動結束後教師檢視結果，並把各題最快答對的答案寫回一份新的學習單副本。

本專案以 [Spec Kit](https://github.com/github/spec-kit) 流程開發
（constitution → specify → clarify → plan → tasks → implement）。

- 技術：Python 3.11、Django 5.2、SQLite、openpyxl，套件以 `uv` 管理
- 角色：教師（Teacher）、學生（Student）

---

## 目錄

1. [規格文件位置](#規格文件位置)
2. [環境需求](#環境需求)
3. [安裝與啟動](#安裝與啟動)
4. [使用流程](#使用流程)
5. [作答與計分規則](#作答與計分規則)
6. [執行測試](#執行測試)
7. [專案結構](#專案結構)
8. [資料表](#資料表)
9. [已知限制與尚未完成](#已知限制與尚未完成)
10. [第三方套件與資料來源](#第三方套件與資料來源)

---

## 規格文件位置

| 文件 | 路徑 |
|---|---|
| Constitution（專案原則） | [.specify/memory/constitution.md](.specify/memory/constitution.md) |
| Spec（需求、User Story、FR、edge cases） | [specs/001-smart-quiz-classroom/spec.md](specs/001-smart-quiz-classroom/spec.md) |
| Plan（架構與技術選擇） | [specs/001-smart-quiz-classroom/plan.md](specs/001-smart-quiz-classroom/plan.md) |
| 資料模型 | [specs/001-smart-quiz-classroom/data-model.md](specs/001-smart-quiz-classroom/data-model.md) |
| API／介面合約 | [specs/001-smart-quiz-classroom/contracts/](specs/001-smart-quiz-classroom/contracts/) |
| Tasks（實作任務清單） | [specs/001-smart-quiz-classroom/tasks.md](specs/001-smart-quiz-classroom/tasks.md) |
| 驗證步驟 | [specs/001-smart-quiz-classroom/quickstart.md](specs/001-smart-quiz-classroom/quickstart.md) |
| 團隊決策紀錄 | [docs/decision-log.md](docs/decision-log.md) |
| 共同需求 | [docs/common-requirements.md](docs/common-requirements.md) |
| UML 圖（元件、類別、循序） | [diagrams/](diagrams/) |

---

## 環境需求

- Python 3.11（`uv` 會自動下載，不必另外安裝）
- [uv](https://docs.astral.sh/uv/)
- 瀏覽器（測試時建議一個視窗登入教師、另開無痕視窗登入學生）
- （選用）Java 17+，只有重新產生 UML 圖時才需要

---

## 安裝與啟動

在專案根目錄執行。

> **注意：專案不會自動讀取 `.env` 檔。** `.env.example` 只列出需要哪些環境變數，
> 請在終端機中設定。每次開新終端機都要重新設定一次。

### Windows（PowerShell）

```powershell
# 1. 設定環境變數（SECRET_KEY 每人自行產生，不要提交到 Git）
$env:DJANGO_SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(48))"
$env:DJANGO_DEBUG = "true"

# 2. 安裝套件並建立資料庫
uv sync
uv run python manage.py migrate

# 3. 建立第一個教師帳號（superuser 會自動設為 Teacher）
uv run python manage.py createsuperuser

# 4. 啟動
uv run python manage.py runserver
```

### macOS／Linux（bash）

```bash
export DJANGO_SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
export DJANGO_DEBUG=true
uv sync
uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

開啟 <http://127.0.0.1:8000/accounts/login/> 登入。

### 環境變數

| 變數 | 必填 | 說明 |
|---|---|---|
| `DJANGO_SECRET_KEY` | ✅ | 未設定時程式會直接報 `ImproperlyConfigured` 錯誤並停止 |
| `DJANGO_DEBUG` | 本機開發請設 `true` | 預設 `false`。設為 `false` 時 `runserver` 不提供靜態檔，學生頁面的自動更新會失效 |
| `DJANGO_ALLOWED_HOSTS` | 選填 | 預設 `localhost,127.0.0.1`；若要讓同網路的其他電腦連線，需加入本機 IP，並以 `runserver 0.0.0.0:8000` 啟動 |

---

## 使用流程

### 教師

1. 登入後自動進入教師首頁 `/manage/teacher/`
2. **建立組別** → **建立學生帳號** → **把學生分配到組別**（每位學生只屬於一個組）
3. **匯入學習單**：`/manage/guided-notes/`，上傳 `.xlsx`
   （可用 [samples/guided-notes/](samples/guided-notes/) 裡的兩份範例）。
   系統會列出偵測到的題目和作答格
4. **建立活動**：`/teacher/activities/`，填寫活動名稱、匯入編號，並**為每一題輸入一行標準答案**
5. **開始活動** → 進入 **監看頁** 查看各組作答狀態
6. **結束活動** → 查看結果（每題的速度排名、正確性排名、分數）
7. **匯出**：把各題最快答對的答案寫回學習單，下載新的副本（原檔不會被修改）

### 學生

1. 登入後進入學生首頁，選擇活動
2. 作答頁面每隔幾秒自動更新活動狀態和目前題目
3. 以組為單位提交答案，每組每題只能提交一次
4. 活動結束後才看得到結果和排名；結束前看不到其他組的答案

---

## 作答與計分規則

依據團隊會議決議，完整內容見 [docs/decision-log.md](docs/decision-log.md)。

| 規則 | 實作方式 |
|---|---|
| 每組每題只能提交一次 | 資料庫唯一限制（team + question），答錯也不能重交 |
| 作答時間以伺服器為準 | 伺服器收到答案的時間，精確到毫秒，存在 `answer_time` 表 |
| 自動判斷對錯，不需教師確認 | 與教師輸入的標準答案比對（去掉前後空白後必須完全相同） |
| 速度、正確性分開計分 | `score` 表分別存 `speed_rank/points` 與 `correctness_rank/points` |
| 前三名 3／2／1 分 | 速度排名：只有答對的組參加，依收到時間排序 |
| 同時答對並列 | 同一毫秒收到的答案名次相同，下一名順延：名次 1、1、3 → 分數 3、3、1 |
| 逐題計分 | 每收到一筆答案就重算該題排名 |

---

## 執行測試

```powershell
$env:DJANGO_SECRET_KEY = "test-only-key"
uv run python manage.py test
```

最近一次執行結果（2026-11-23）：**49 tests，全部通過**。

測試涵蓋：角色權限、組別分配、資料表結構、兩種學習單的匯入與錯誤格式、匯出後結構保留、
活動狀態轉換、學生看不到其他組答案、重複提交、同毫秒並列計分、結果在結束前不可見。

---

## 專案結構

```
smart_quiz/            Django 專案設定（settings、urls）
apps/
  accounts/            帳號、角色（AccountPermission）、組別、權限檢查
  activities/          活動、題目、狀態轉換、狀態查詢 API
  guided_notes/        學習單匯入（動態解析版面）、匯出
  submissions/         學生作答、作答時間
  answer_validation/   答案比對
  scoring/             速度／正確性排名與計分
  results/             活動結果整理
  operation_log/       操作紀錄
templates/             HTML 頁面（教師、學生）
static/js/             前端定時更新（polling）
tests/                 自動化測試
specs/                 Spec Kit 規格文件
diagrams/              PlantUML 原始檔與 PNG
samples/guided-notes/  學習單範例
```

學習單解析**不使用固定儲存格座標**，而是依標題列（題號／題目／作答）、合併儲存格範圍、
題號與 `（1）（2）` 小題標記的相對位置來辨識題目和作答格。

上傳的學習單與解析結果存放在 `media/`（已列入 `.gitignore`）。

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
| `operation_log` | 操作紀錄 |
| `activity` | 活動（新增） |
| `team` | 組別（新增） |
| `team_membership` | 學生與組別的對應（新增） |

---

## 已知限制與尚未完成

以下是目前**尚未實作或尚未決定**的部分：

- **沒有「下一題」功能**：活動開始後停在第一題，只能結束活動
- **沒有跨題總分與總排名**：目前只有每題各自的分數
- **正確性排名**：目前所有答對的組都算第 1 名、得 3 分；正式的排名方式尚待團隊決定
- **答案比對**：只去除前後空白，大小寫、全形半形、同義答案都視為不同
- **操作紀錄**：目前只有「匯出」會寫入紀錄
- **介面**：純 HTML，未加樣式，介面文字為英文
- **同步方式**：以定時查詢（polling）更新，不是 WebSocket
- 尚待決定的需求詳見 [spec.md 的 Unresolved Decisions](specs/001-smart-quiz-classroom/spec.md)

---

## 第三方套件與資料來源

| 名稱 | 版本 | 授權 | 用途 |
|---|---|---|---|
| [Django](https://www.djangoproject.com/) | 5.2.19 | BSD-3-Clause | Web 框架 |
| [openpyxl](https://openpyxl.readthedocs.io/) | 3.1.5 | MIT | 讀寫 `.xlsx` |
| [asgiref](https://github.com/django/asgiref) | 3.13.0 | BSD-3-Clause | Django 相依套件 |
| [sqlparse](https://github.com/andialbrecht/sqlparse) | — | BSD-3-Clause | Django 相依套件 |
| [et-xmlfile](https://foss.heptapod.net/openpyxl/et_xmlfile) | 2.0.0 | MIT | openpyxl 相依套件 |
| [tzdata](https://github.com/python/tzdata) | — | Apache-2.0 | Windows 時區資料 |
| [PlantUML](https://plantuml.com/) | — | GPL-3.0（另有 LGPL／Apache／MIT 版本，依下載的 jar 而定） | 產生 UML 圖，僅開發時使用 |
| [Spec Kit](https://github.com/github/spec-kit) | — | MIT | 規格驅動開發流程與範本 |

確切版本以 [uv.lock](uv.lock) 為準。

- `samples/guided-notes/*.xlsx`：課程提供的學習單範本，僅供測試與展示使用。
- 本專案在開發過程中使用 AI 輔助產生規格與程式碼；所有產出都經過自動化測試與人工檢查。

重新產生 UML 圖：

```bash
java -jar plantuml.jar "./diagrams/*.puml"
```
