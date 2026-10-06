# 經驗教訓總結 — Twitch Emote Downloader

這份文件記錄本專案從零到完成（含兩次資料夾遷移）過程中，真正踩過的坑與得到的判斷。寫給未來維護／重建此類工具的自己。

---

## 1. 資料來源：別急著爬 DOM，先找「網頁自己用的 API」

- 需求原本指向爬聊天室的 `class="... emote-grid ..."` DOM。實測後改用 **Twitch 網頁自身的公開 GraphQL 端點**（`https://gql.twitch.tv/gql`，公開 web Client-Id `kimne78kx3ncx6brgo4mv6wki5h1ko`）。
- 一個 inline query 就拿到頻道全部訂閱 + follower 表情的結構化資料（`id` / `token` / `assetType` / `type`），**免登入、免註冊開發者 app**。
- **教訓**：「爬蟲」的本意通常是「不想申請官方 API key」，而不是「一定要解析 HTML」。網站前端用的內部 API 往往同源、穩定一個量級，且避開了登入、CSS 改版、鎖定狀態等所有 DOM 脆弱點。動工前先用 `curl` 探測資料源，能省下大量返工。
- 不要硬背 persisted-query 的 `sha256Hash`（會過期）；inline query 更耐久。

## 2. 副檔名用「下載當下的 HTTP Content-Type」決定，而非靠欄位推測

- 訂閱表情有 `assetType`（ANIMATED/STATIC），但 follower 表情**沒有**這個欄位。
- 統一改成：下載 `/default/light/3.0` 時讀 `Content-Type`（`image/gif` → `.gif`、`image/png` → `.png`、`webp`…），對兩種來源都正確，且永遠跟實際位元組一致。
- **教訓**：能用「事實」（回應本身）判定的，就不要用「中繼資料」推測。

## 3. 增量下載要以穩定 ID 為鍵

- 以 emote `id` 為 manifest 的鍵：可正確處理「改名」（同 id、新 token → 改檔名而非重抓）與「上游移除」（保留本機檔）。
- 跨 tier 會重複，務必依 id 去重。

## 4. ⚠️ 打包前先確認「哪一個 python」—— 本次最大的坑

- 系統中若有多個 Python 安裝（例如不同 shell 預設解析到未安裝 PySide6 的環境）；
- 第一版 exe 若用錯解譯器打包，**會靜默產生缺 Qt 的壞 exe**（分析階段沒有任何 `hook-PySide6` 就是徵兆）。
- **教訓**：打包前一定先 `python -c "import sys,PySide6; print(sys.executable)"` 確認；不同 shell 的 PATH 可能指向不同 Python。驗收 exe 不能只看「有沒有產生檔案」，要**實際啟動並確認存活數秒**（缺 DLL 會在 1–2 秒內閃退）。

## 5. PyInstaller onefile exe 會鎖住自己

- onefile 的 bootloader 會 spawn 子行程；用 `Stop-Process -Id`（父）後子行程可能殘留，繼續鎖住 `dist\*.exe`，導致後續刪除/搬移出現 "being used by another process"。
- **教訓**：清理前用 `Get-CimInstance Win32_Process | ? Name -eq '...exe' | Stop-Process` 把同名行程全清掉再操作。

## 6. ⚠️ 無法 rename「正在當作工作目錄」的資料夾

- 當終端或編輯器 session 的工作目錄被釘在專案根目錄時，Windows 不允許 rename/刪除任何行程正持有為 cwd 的目錄。
- **解法**：若需遷移目錄，使用逐檔搬移方式，新目錄即完整可用，避免在 rename 上反覆撞牆。

## 7. 路徑設定：純動態相對解析

- `config.py` 採用動態解析：frozen 時以 `sys.executable` 為基準回推專案根目錄；原始碼執行時以 `Path(__file__)` 為基準回推。
- 好處：完全消除寫死絕對路徑，在任何作業系統、磁碟機代號或不同使用者環境皆能開箱即用。

## 8. 「完全獨立 / 不影響上級」要落實到每一個讀寫點

- 名單、emotes、設定檔全部鎖在專案資料夾內，不共用上級目錄（上級 `twitch-emote-downloader\` 其實還住著 grok 專案與共用檔，絕不可動）。
- **教訓**：「獨立」不只是輸出目錄，連 streamer 名單、settings.json 都要在自己的範圍內，否則多個版本會互相覆蓋。

## 9. 其他

- 環境有「保護路徑」守衛：`Remove-Item` 若參數意外解析成 `/` 之類會被攔截中止整條指令 → 刪除一律用 `Test-Path` 守衛 + 明確絕對單一路徑，避免管線把空值/根路徑餵進去。
- icon 用 4× 超採樣再縮放，輸出多尺寸 `.ico`；捷徑的 `IconLocation` 直接指向 `.ico` 檔，比依賴 exe 內嵌單一尺寸更清晰。
- GUI 下載務必走 QThread + 訊號，pool 完成事件在 worker 執行緒內收斂（`as_completed`）再 emit，避免從任意執行緒亂發訊號。
