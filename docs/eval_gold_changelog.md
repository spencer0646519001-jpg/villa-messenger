# Eval gold 集版本紀錄

gold 檔放在 repo 外的 `villa_eval_private/eval_v1/`(含真實客人對話，不進版控)。
`eval/runner.py` 跑之前會驗 SHA-256,不符就中止。舊版本一律保留，改版只產生新檔。

> 這份文件**不寫客人姓名、電話或原始訊息全文**,只寫 case_id 與欄位。

| 版本 | 檔名 | SHA-256 |
|---|---|---|
| v1 | `expanded_gold_50.jsonl` | `31ad2d77539a2250a1b9d04021373feca3496baed7e368d7ed04a32f93765688` |
| v1.1 | `expanded_gold_50_v1_1.jsonl` | `df6e9f4570a9edacba9796787601fe84acbf50580d8b11445db0152615291d94` |
| v1.2 | `expanded_gold_50_v1_2.jsonl` | `58e1e0e1cb8182dbf093dbf245d9fe26e35288ad4d7edb9ae9e67fccdfc06631` |
| v1.3 | `expanded_gold_50_v1_3.jsonl` | `bb73af74cc8b692d28412799e03d9a9a9d32e197d8a33b0aea18a6c1b7bf6b47` |
| v1.4 | `expanded_gold_50_v1_4.jsonl` | `0915cd04ad0649c0257e5bfee6d225d94e160e3944958eb96ff8cc9b2be65da8` |
| v2.0(盲測卷) | `eval_v2/gold_v2_0.jsonl` | `173f6198155059e76de8e72662e4d5f6783ada34677afa4cac4768e43425964c` |
| v1.5(53 題) | `eval_v1/expanded_gold_v1_5.jsonl` | `769e2d39b61a46d860f417fcc16f711abdc30823cd75e6970ed35ae2b9bdd2b3` |
| v2.1(盲測卷,109 題) | `eval_v2/gold_v2_1.jsonl` | `9db2c0df6bacbae4a91651265ec8ada92003e096241ad8aae9f88cc12dd1292f` |
| v2.2(盲測卷,109 題) | `eval_v2/gold_v2_2.jsonl` | `28388a709b5ebcca69ece5c8862564c3061edeece143ec784d6213563256b039` |
| **v1.6**(54 題) | `eval_v1/expanded_gold_v1_6.jsonl` | `48e0705c66624e7edefb5dcfb564c093c79e715e0e17d5d3cc70e24ea5e7935e` |
| **v2.3**(盲測卷,108 題) | `eval_v2/gold_v2_3.jsonl` | `945713a7aecc673726c38cc959a099d322952d74434222ed42632cdb1aefbf00` |

---

## v1.6 / v2.3(2026-12-06):「系統答不了」的分界規則

Spencer 定的規則(設計見 `docs/design_manual_handoff_2026-12.md`):
**客人有要求或問題、系統答不了 → 轉人工**(回客人「請民宿人員確認」+ 推播主人 + 暫停 bot);
**只是告知、問候、道謝、心得 → 只推播主人**,不回客人。原本同一種情況有兩種標法
(取消訂房標只推播、取消烤肉標轉人工;兩則告知抵達時間也分兩種),照規則改標:

| case_id | 原本 | 改成 |
|---|---|---|
| v2_opener_with_inquiry_1127 / 1411 / 1583 / 1562、v2_topup_opener_1555 / 1436、control_708(v1) | `non_inquiry_uncategorized` | `manual_handoff` |
| v2_opener_no_inquiry_1647 | `manual_handoff` | `non_inquiry_uncategorized` |

另外 v2_topup_opener_1278(客人帶貓)在規則看得懂「貓」之後答對了,依盲測規則移到 v1.6。
腳本:`villa_eval_private/relabel_v1_6_v2_3.py`。

規則模式:v1.6 49/54(control_708 要等轉人工實作)、v2.3 51/108。

---

## v2.2(2026-12-06):日期/人數讀法不確定改回「問客人」

Spencer 定的規則:轉人工只用在「訊息裡有系統回答不了的事」與「狗、貓以外的寵物」;
日期或人數有兩種讀法時,照現有追問流程問客人。考卷裡同一種寫法原本有兩種答案
(範圍人數、列日期),v2.0 審核時轉成 `manual_handoff` 的 16 題改回原始草稿的動作(欄位不變):
1192、1206(請客人確認日期);1713、1837、1184、1604、1270、1788、1668(問缺的資料);
1820、1131、1116、1278、1449(問房數);1134(報價 + 主人確認);1505(日期無效)。
腳本:`villa_eval_private/relabel_v2_2.py`。規則模式 50/109。

---

## v1.5 / v2.1(2026-12-06):修好的緊急題從盲測卷移到回歸卷

依盲測規則:第二份的錯題修好之後移到第一份、從第二份刪除。答案本身沒改,只是換卷。

| case_id | 原本在 | 現在在 | 修正 |
|---|---|---|---|
| v2_on_followup_1546 / 1547 / 1548 | v2.0 | v1.5(`case_type` 改成 `regression_from_v2`) | 緊急判斷交給 LLM(`docs/design_urgency_llm_2026-12.md`) |

搬檔腳本:`villa_eval_private/move_fixed_v2_to_v1.py`(舊版本檔案不動,只產生新檔)。
`python -m eval.runner` 預設改成 v1.5;`--gold-set v2` 改成 v2.1。

分數(同一份程式碼):
- 規則模式:v1.5 49/53(原本 50 題逐題結果與 v1.4 相同;搬來的 3 題只有 LLM 答得對)、v2.1 46/109(逐題與 v2.0 相同)。
- 線上 LLM 設定 ×3:v1.5 53/53/52(control_708 有一次被誤判成緊急)、v2.1 49/49/49。結果在 `eval/results/llm_prod_v1_5`、`eval/results/llm_prod_v2_1`。

注意:`eval/results/baseline_v1_4` 是 v1.4 當時的程式碼跑的,跟現在的程式碼比有 11 題結果不同(總分一樣)。
要比對請用同一份程式碼重跑。

---

## v2.0(2026-12-06):第二份考卷,盲測用

**為什麼要有第二份**:第一份 50 題已經被反覆拿來調程式(規則 49/50),分數可能是「背答案」。
第二份是程式從沒看過的題目,用來確認進步是真的。目標:**第一份 ≥48/50,而且第二份 ≥90%**。
跑法:`python -m eval.runner --gold-set v2`。

**來源**:2026-09-01 ~ 2026-11-30(台北時間)的線上 DB 快照(2026-12-06),754 則訊息、130 位客人。
去識別化腳本與抽題腳本都在 `villa_eval_private/`(`sanitize_eval.py`、`build_eval_v2_candidates.py`、
`finalize_eval_v2_selection.py`、`draft_gold_v2.py`)。

**只收上下文完整、有評估價值的題目,題數不設目標**(Spencer 決定)。線上**不存系統回覆原文**,
也**不存主人的手動回覆**(那段期間 90% 是關機、由主人回),所以:
- 收:session 開場訊息(前 6 小時沒往來)、整段都在開機狀態的多輪對話、少數照當時關機/接管狀態重播的題目。
- 不收:關機或接管時段的後續訊息,以及看起來是開場、其實在回主人的話(「好的」「對的」、只有日期)。
- 刪掉重複題型與「一定不會錯」的題目;每位客人最多 2 題(案例 4 那段對話例外,3 題)。
- 結果 112 題、91 位客人。

**答案怎麼來**:Claude 只依規格標草稿(不看線上當時的回覆、不跑程式),Spencer 逐題審核。
Spencer 的審核原則:**不確定的情況一律轉人工**(`manual_handoff`:回客人「已請民宿人員確認」+ 推播主人),
共 37 題;緊急事件與超過人數上限維持各自的專用回覆。

**盲測規則**:第二份的錯題只做分類報告,不當場修;要修先提設計。修好的題目移到第一份(回歸卷)、
從第二份刪除並升版,之後再從 12 月以後的 log 補新題。

**重播方式**(與第一份不同的地方,第一份的分數與逐題結果不受影響):
- 每題帶真實傳送時間(`input_created_at`、history 的 `created_at`),「明天」「明年」「1/1」照客人當時的意思解析。
- `replay_mode`:`on` = 全程開機;`as_recorded` = 照當時狀態,`paused_by_owner` 以主人手動接管(manual hold)重現。
- history 裡 `role="assistant"` 的條目只給標註的人看,不會被當成客人訊息重播。
- 假日價格走線上同一條路:政府辦公日曆(`eval/data/`,取自線上快取,公開資料)+ 年份把關,離線執行。

分數(第一次,2026-12-06):規則模式 46/112;線上 LLM 設定 ×3 = 50/50/50(0 題時對時錯,
LLM 多救回 4 題、沒有弄壞任何一題)。轉人工 0/37(系統還沒有「不確定就轉人工」的行為)、
緊急 0/3(三種漏水/淹水的自然說法都沒被判成緊急)、該轉主人的非訂房訊息 3/12
(其餘被 FAQ 或訂房流程搶走)。結果在 `eval/results/baseline_v2_0`、`eval/results/llm_prod_v2_0`。

---

## v1.4(2026-12-03)

原則同 v1.2。Spencer 決定:「8/3 12人 這個那麼簡單一看就知道是問訂房,應該要回」。

| case_id | 欄位 | v1.3 | v1.4 | 理由 |
|---|---|---|---|---|
| candidate_21 | `expected_action` | `non_inquiry_uncategorized` | `missing_info` | 「8/3 12人」就是訂房詢問,只缺退房日。v1.3 的 notes 寫「符合目前程式碼行為」,記的是舊規則的行為(規則只認訂房/預訂/保留等關鍵字) |
| candidate_21 | `checkin_date` / `adult_count` / `guest_count` | `null` | `2026-08-03` / `12` / `12` | 同上 |
| candidate_21 | `expected_missing_fields` | `[]` | `["checkout_date"]` | 同上 |
| candidate_21 | `inquiry_type`(只當診斷) | `unknown` | `availability` | 同上 |
| candidate_21 | `must_include` | `[]` | `["ask_checkout_date"]` | 回覆要真的追問退房日,不能只是動作對(Codex review of 486c715) |

`source_label` 維持 `NON_INQUIRY`:它記的是這題從線上哪一類抽樣來的,不是正確答案。

分數影響:規則模式 39 → 38(規則看不出意圖,這題要靠 LLM 安全網)。

---

## v1.3(2026-12-02)

原則同 v1.2。

| case_id | 欄位 | v1.2 | v1.3 | 理由 |
|---|---|---|---|---|
| candidate_634 | `adult_count` / `guest_count` | `null` / `null` | `7` / `7` | 官方訂房表單「入住人數：7」就是 7 人。v1.2 的 notes 說「無單位詞 → null」,那是舊規則讀不懂的限制,不是正確答案。光禿總數記在 `adult_count`,跟其他題一致 |

`expected_action`(客滿 + 假設住一晚)不變,人數不影響客人收到的回覆。
分數影響(規則模式,同一份程式碼):v1.2 39/50 → v1.3 38/50(規則還讀不懂「入住人數：7」)。

---

## v1.2(2026-12-02)

原則：**gold 寫的是「正確答案」,不是「當時程式做得到的答案」。** v1.1 有幾題把舊 parser
的限制當成標準答案，parser 修好之後，反而變成「系統答對、考卷說錯」。

| case_id | 欄位 | v1.1 | v1.2 | 理由 |
|---|---|---|---|---|
| candidate_29 / 30 / 31 | `wants_bbq` | `false` | `null` | 整場對話沒提過烤肉。v1→v1.1 那次「沒提到就是 null」漏掃到這 3 題(`eval_v1_1_gold_pending_fixes.md` 第 1 節) |
| candidate_29 / 30 / 31 | `checkout_date` / `nights` | `null` / `null` | `2026-08-25` / `2` | 客人寫的是「8/23-25」。v1.1 的 notes 說「裸 25 無月份 → null」,那是在描述 cluster B(`eec20a8`)修正前 parser 的行為。修正後系統會正確解出 8/25 |
| candidate_29 / 30 / 31 | `expected_missing_fields` | `["checkout_date"]` | `[]` | 跟上一列一致 |
| failure_681 | `checkout_date` / `nights` | `null` / `null` | `2026-10-26` / `2` | 「10/24～26」,理由同上 |
| failure_681 | `expected_missing_fields` | `["checkout_date","guest_count"]` | `["guest_count"]` | 人數是範圍(8～12),還是要追問 |

沒改的:
- candidate_31 的 `has_pet` 維持 `null`。「可以帶寵物對嗎」是問句，系統解成 `true` 是真的 bug。
- 各題 `notes` 欄位保留 v1.1 原文，以這份文件為準。

分數影響(規則模式，同一份程式碼):v1.1 33/50 → v1.2 36/50(candidate_29、30、failure_681 轉過)。
