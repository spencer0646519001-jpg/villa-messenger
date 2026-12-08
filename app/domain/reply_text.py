from typing import Final

SAFETY_NOTE: Final = (
    "此為系統依目前規則初步估算,"
    "實際空房與最終價格仍會請民宿人員和您確認。"
)

CHILDREN_CONFIRMATION: Final = (
    "由於有小孩同行,小孩是否需依實際佔床情況調整,"
    "最終價格仍會請民宿人員和您確認。"
)

INFANTS_CONFIRMATION: Final = (
    "由於有嬰兒同行,嬰兒是否需依實際佔床情況調整,"
    "最終價格仍會請民宿人員和您確認。"
)

PETS_CONFIRMATION: Final = (
    "寵物清潔費為每隻 NT$500。"
    "到場收取的設備保證金也包含寵物造成的損壞,退房確認沒問題就退還。"
    "實際是否接受寵物入住,仍需民宿人員和您確認。"
)
# Spencer 2026-12-06: no separate pet deposit -- the equipment deposit taken on
# arrival also covers pet damage and is refunded after the checkout check.
FAQ_PETS_DEPOSIT_TEMPLATE: Final = (
    "到場收取的設備保證金 NT${deposit_twd:,} 也包含寵物造成的損壞,退房確認沒問題就退還。"
)
# Appended to the pets answer when a booking in progress mentions a pet but not
# how many (docs/design_pet_mention_mid_booking_2026-12.md, Spencer 2026-12-08).
PETS_ASK_COUNT_LINE: Final = "方便告訴我們毛孩是幾隻嗎?確認後再為您重新試算。"
PET_SPECIES_LABEL: Final = {"dog": "犬", "cat": "貓"}
PET_SPECIES_NAME: Final = {"dog": "狗", "cat": "貓"}

BBQ_CONFIRMATION: Final = (
    "烤肉清潔費為 NT$1,000。"
    "實際烤肉場地與時段,仍需民宿人員和您確認。"
)

QUOTE_GREETING: Final = "您好,以下為系統依目前規則初步估算的報價:"

FULL_HOUSE_MESSAGE: Final = (
    "您好,您詢問的日期目前可能已有訂房,"
    "需請民宿人員和您確認是否仍有空房。"
)
ASSUMED_SINGLE_NIGHT_NOTICE_TEMPLATE: Final = (
    "您好,您詢問的入住 {checkin}、退房 {checkout}(住一晚)目前可能已有訂房,"
    "需請民宿人員和您確認是否仍有空房。若您的入住天數不只一晚,"
    "歡迎告訴我們正確的日期,我們再重新確認。"
)

OVER_CAPACITY_MESSAGE: Final = (
    "您好,您詢問的人數超過我們的最大可容納人數(16 人),"
    "這部分需要請民宿人員直接和您確認方案,稍後會有專人回覆您。"
)

MINIMUM_ROOM_SUGGESTION_TEMPLATE: Final = "{guest_count} 位的話,建議至少開 {room_count} 間房{extra_beds}喔。"
MINIMUM_ROOM_SUGGESTION_EXTRA_BEDS: Final = ",並需要加床"
MISSING_ROOM_COUNT_MESSAGE: Final = "您好,請問您想開幾間房呢?(本館共 4 間房,4人房 2 間,2人房 2 間)"
ROOM_CAPACITY_SUGGESTION_TEMPLATE: Final = (
    "{guest_count} 位的話,{room_count} 間房可能住不下喔,"
    "建議開 {suggested_room_count} 房,需要為您改成 {suggested_room_count} 房報價嗎?"
)
MANUAL_REVIEW_MESSAGE: Final = "您的需求我們請民宿人員為您進一步確認,稍後回覆您。"

INVALID_DATE_MESSAGE: Final = (
    "您好,看起來您提供的入住日和退房日順序有些對不上,"
    "方便再確認一下完整的入住日和退房日嗎?"
)

MISSING_INFO_HEADER: Final = "您好,方便補充以下資訊嗎?"
MISSING_INFO_FOOTER: Final = "提供完整資訊後,系統可以幫您試算初步報價。"

MISSING_CHECKIN_LINE: Final = "・入住日期"
MISSING_CHECKOUT_LINE: Final = "・退房日期"
MISSING_GUEST_COUNT_LINE: Final = "・入住人數(幾大幾小)"
MISSING_PET_COUNT_LINE: Final = "・寵物隻數"

SINGLE_MISSING_CHECKOUT_MESSAGE: Final = (
    "您好,看到您詢問入住,方便提供完整的退房日嗎?"
    "例如「5/12 入住 5/14 退房」這樣的格式,系統可以幫您試算初步報價。"
)

SINGLE_MISSING_CHECKIN_MESSAGE: Final = (
    "您好,看到您詢問入住,方便提供完整的入住日嗎?"
    "例如「5/12 入住 5/14 退房」這樣的格式,系統可以幫您試算初步報價。"
)

SINGLE_MISSING_GUEST_COUNT_MESSAGE: Final = (
    "您好,方便告訴我們入住總人數嗎?"
    "例如「2 大人 1 小孩」這樣的格式,系統可以幫您試算初步報價。"
)

SINGLE_MISSING_PET_COUNT_MESSAGE: Final = (
    "您好,您提到有毛孩同行,方便告訴我們是幾隻嗎?"
    "每隻 NT$500 清潔費,人數和日期確認後我們再為您試算總價。"
)

DATE_RANGE_CLARIFICATION_MESSAGE: Final = (
    "您好,請問您大約是哪幾天入住呢?"
    "例如「7/28 入住、7/29 退房」這樣的格式,系統可以幫您試算初步報價。"
)

# More than one candidate stay in one message ("8/24-8/26、8/25-8/27"), quoted
# back so the customer picks one; plus, when the head count was only rough
# ("20左右"), a request for the exact number. Wording approved by Spencer
# 2026-12-03 (eval failure_557/558).
DATE_RANGE_CHOICE_TEMPLATE: Final = "您好,看到您填了{count}組日期({ranges}),請問最後想選哪一組呢?"
FIRM_GUEST_COUNT_LINE_TEMPLATE: Final = "另外人數目前寫「{guests}」,方便提供確切人數嗎?(幾大幾小)"
DATE_RANGE_CHOICE_FOOTER: Final = "確認後,系統可以幫您試算初步報價。"

OWNER_PUSH_FULL_HOUSE_PREFIX: Final = "📩 客滿待確認"
OWNER_PUSH_FULL_HOUSE_GUEST_COUNT_PREFIX: Final = "人數:"
OWNER_PUSH_FULL_HOUSE_GUEST_COUNT_UNKNOWN: Final = "人數尚未提供"
OWNER_PUSH_FULL_HOUSE_CLOSE: Final = "(請確認是否仍有空房)"
# Friendly owner-notification format (no-name baseline, PR: owner-push rewrite).
# The header opens the push; the customer's name is OPTIONAL (rendered only when
# a display name is available -- we deliberately NEVER print the raw U... userId).
OWNER_PUSH_UNCATEGORIZED_PREFIX: Final = "📩 有客人訊息待回覆"
# The bot asked the same question twice and still could not read the answer
# (docs/design_repeat_question_handoff_2026-12.md). Owner-only text.
OWNER_PUSH_STUCK_HEADER: Final = "⚠️ 需要您接手"
OWNER_PUSH_STUCK_REASON_TEMPLATE: Final = "系統問了兩次「{question}」,客人的回答還是看不懂。"
OWNER_PUSH_ROOM_SUGGESTION_DECLINED_TEMPLATE: Final = (
    "{guest_count} 位、客人要開 {room_count} 間,不接受系統建議的 {suggested_room_count} 間。"
)
OWNER_PUSH_ROOM_ANSWER_UNCLEAR_REASON: Final = (
    "系統問了要開幾間房,客人的回覆裡有看起來像日期的寫法,系統無法確定是日期還是房型。"
)
# Why the triage handed a message over (app/domain/message_triage.py keys).
OWNER_PUSH_HAND_OVER_BOOKING_CHANGE_REASON: Final = (
    "客人在講已訂房的事(例如取消、改期、延後退房、匯款),系統無法處理。"
)
OWNER_PUSH_HAND_OVER_UNSUPPORTED_REASON: Final = "客人問的事系統沒有答案。"
OWNER_PUSH_FOLLOW_UP_AFTER_QUOTE_REASON: Final = "客人剛收到報價,接著問的事系統沒有答案。"
OWNER_PUSH_HAND_OVER_PET_SPECIES_TEMPLATE: Final = (
    "客人要帶的寵物不在可接受的種類(目前接受:{species}),需要您確認。"
)
OWNER_PUSH_STUCK_PAUSED_TEMPLATE: Final = (
    "已暫停對這位客人的自動回覆({resumes_at} 自動恢復),要提早恢復請輸入 /{name}"
)
OWNER_PUSH_STUCK_NOT_PAUSED: Final = "(暫停自動回覆失敗,系統仍可能回覆這位客人)"
# Follow-up when the pause announced above could not actually be written.
OWNER_PUSH_STUCK_PAUSE_FAILED_TEMPLATE: Final = (
    "⚠️ 更正:剛才轉給您的客人{name},暫停自動回覆失敗,系統仍可能回覆這位客人。"
    "要暫停請輸入 /{name}"
)
OWNER_PUSH_URGENT_PREFIX: Final = "📩【緊急】有客人訊息待回覆"
OWNER_PUSH_CUSTOMER_PREFIX: Final = "客人:"
OWNER_PUSH_QUESTION_PREFIX: Final = "客人問:"
OWNER_PUSH_URGENT_KEYWORDS_PREFIX: Final = "觸發關鍵字:"
# Closes must reflect what actually happened (project "claims must be true"
# standard). DEFER_CLOSE is ONLY truthful when the system replied to the customer
# (the FAQ confirm-and-defer path). When no auto-reply went out -- plain
# non-inquiry and urgent -- use a non-asserting close that calls the owner to act.
OWNER_PUSH_DEFER_CLOSE: Final = "(系統已回覆客人會請專人對接)"
OWNER_PUSH_UNREPLIED_CLOSE: Final = "(尚未回覆客人,請您接手)"
OWNER_PUSH_URGENT_CLOSE: Final = "(請盡快人工回覆)"
OWNER_PUSH_AVAILABILITY_UNVERIFIED_PREFIX: Final = "📩 空房未確認"
OWNER_PUSH_AVAILABILITY_UNVERIFIED_CLOSE: Final = "(已照常報價,請人工確認空房)"

OWNER_COMMAND_TURN_ON_MESSAGE: Final = "系統已開啟，將由系統自動回覆訪客訊息。"
OWNER_COMMAND_TURN_OFF_MESSAGE: Final = "系統已關閉，訪客訊息將不自動回覆。"
OWNER_COMMAND_STATUS_ON_MESSAGE: Final = "目前狀態：開啟中"
OWNER_COMMAND_STATUS_OFF_MESSAGE: Final = "目前狀態：關閉中"
OWNER_RECORD_HEADER_TEMPLATE: Final = "🌙 今晚紀錄（共 {count} 則）"
OWNER_RECORD_EMPTY_HEADER: Final = "🌙 今晚紀錄"
OWNER_RECORD_EMPTY_MESSAGE: Final = "今晚沒有訪客訊息。"
OWNER_RECORD_GUEST_PREFIX: Final = "客："
OWNER_RECORD_SYSTEM_PREFIX: Final = "系統："
OWNER_RECORD_UNREPLIED_TEXT: Final = "（未自動回覆）"
OWNER_RECORD_TRUNCATED_TEMPLATE: Final = (
    "（訊息較多，僅顯示最近 {shown} 則，今晚共 {total} 則）"
)

# ---- Per-customer manual handoff (owner sends "/<display name>" to toggle) --
HANDOFF_NOT_FOUND_TEMPLATE: Final = (
    "查無「{display_name}」這位客人，可能他還沒傳過訊息。"
)
HANDOFF_AMBIGUOUS_HEADER_TEMPLATE: Final = (
    "有多位客人顯示名稱都是「{display_name}」，請問是哪一位？"
)
HANDOFF_AMBIGUOUS_CANDIDATE_TEMPLATE: Final = "{index}. 最後傳訊息時間 {last_message_at}"
HANDOFF_PAUSED_TEMPLATE: Final = "「{display_name}」已暫停，系統不會自動回她/他囉。"
HANDOFF_RESUMED_TEMPLATE: Final = "「{display_name}」已恢復，系統會照常自動回她/他。"

# ---- Layer 3: pull-based backlog + nightly digest --------------------------
OWNER_PENDING_HEADER_TEMPLATE: Final = "📋 待回覆訊息（共 {count} 則）"
OWNER_PENDING_EMPTY_HEADER: Final = "📋 待回覆訊息"
OWNER_PENDING_EMPTY_MESSAGE: Final = "目前沒有待回覆的訊息。"
OWNER_PENDING_DIGEST_TEMPLATE: Final = (
    "🌙 今晚有 {count} 則訊息在系統關閉期間收到、尚未回覆，"
    "請輸入 /待回覆 查看。"
)

# ---- Layer 2: stale off-mode context reconfirmation nudge -------------------
RECONFIRM_STALE_CONTEXT_MESSAGE: Final = (
    "您好，請問先前提供的需求資訊還有效嗎？方便的話請再跟我們說一次，"
    "系統會依最新的訊息為您試算。"
)

# ---- STAGE D: FAQ answers ------------------------------------------------
# Tier-1 (config-driven, self-contained -- NO "已通知" line; nothing is pushed).
FAQ_BREAKFAST_PROVIDED: Final = "您好,我們有提供早餐喔。"
FAQ_BREAKFAST_NOT_PROVIDED: Final = (
    "您好,我們沒有提供早餐喔,需請您自行準備或外出用餐。"
)
FAQ_PETS_NOT_ALLOWED: Final = "您好,不好意思,我們目前暫不接受寵物入住喔。"

# Tier-1 (config-driven): wifi / parking -- three branches each.
FAQ_WIFI_PROVIDED_FREE: Final = "您好,我們有提供免費 WiFi 喔。"
FAQ_WIFI_PROVIDED: Final = "您好,我們有提供 WiFi 喔,費用部分入住時服務人員會與您說明。"
FAQ_WIFI_NOT_PROVIDED: Final = "您好,不好意思,我們目前沒有提供 WiFi 喔。"
FAQ_PARKING_AVAILABLE_FREE: Final = "您好,我們有提供免費停車位喔。"
FAQ_PARKING_AVAILABLE: Final = "您好,我們有提供停車位喔,費用部分入住時服務人員會與您說明。"
FAQ_PARKING_NOT_AVAILABLE: Final = "您好,不好意思,我們目前沒有提供停車位喔。"

# Non-whitelist faq fallback = confirm-and-defer.
# NOTIFIED claims "已通知服務人員" (truthful only after a successful push);
# DEFER is the softer non-asserting line used on push failure.
FAQ_NOTIFIED_CLOSE: Final = "細節已通知服務人員,稍後會有專人與您對接。"
FAQ_DEFER_CLOSE: Final = "這部分我們會再請服務人員與您聯繫。"

FAQ_WHOLE_HOUSE: Final = (
    "您好,枕123是一次只接待一組客人的包棟民宿,"
    "整棟為您和親友獨享,適合放鬆、聚會的假期。"
)

FAQ_AMENITIES_HEADER: Final = "枕123 提供的設備:"
FAQ_AMENITIES_EMPTY: Final = "您好,設備資訊目前尚未建立,請聯繫民宿人員確認。"
FAQ_BBQ_POLICY_TEMPLATE: Final = "烤肉需事先預約,清潔費 {cleaning_fee_twd} 元。"
FAQ_DEPOSIT_POLICY_TEMPLATE: Final = (
    "訂金為房價三成;"
    "到場另收設備保證金 {equipment_security_deposit_on_arrival_twd} 元。"
    "帳號於確認房型與日期後由主人提供。"
)
FAQ_ROOM_TYPE_EMPTY: Final = "您好,房型資訊目前尚未建立,請聯繫民宿人員確認。"
FAQ_LOCATION_PREFIX: Final = "枕123 位於"
FAQ_LOCATION_EMPTY: Final = "您好,地址資訊目前尚未建立,請聯繫民宿人員確認。"

FAQ_FALLBACK_LEAD: Final = "您好,已收到您的訊息,"

WEEKDAY_ZH: Final = ["一", "二", "三", "四", "五", "六", "日"]

PRICE_TYPE_LABEL: Final = {
    "weekday": "平日房價",
    "saturday": "週六房價",
    "summer_weekday": "暑假平日房價",
    "summer_saturday_or_holiday": "暑假/假日房價",
    "spring_festival": "春節房價",
    "national_holiday": "國定假日房價",
}
