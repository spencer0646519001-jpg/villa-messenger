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
