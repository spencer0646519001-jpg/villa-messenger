from __future__ import annotations

import json
import logging
import re

from app.domain.llm_provider import LLMHTTPError, LLMOutput, LLMParseError, LLMTimeoutError
from app.domain.message_triage import PET_SPECIES, REQUEST_KINDS
from app.domain.urgency_detector import URGENCY_KEYWORDS

logger = logging.getLogger(__name__)

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_ALLOWED_INTENTS = {"price", "availability", "booking", "faq", "other", "unknown"}
_CLARIFICATION_REASON = "date_range_too_broad"


def call_openrouter(
    *,
    api_key: str,
    model: str,
    system_prompt: str,
    user_text: str,
    timeout_s: float,
    extra_body: dict | None = None,
) -> str | None:
    try:
        from openai import OpenAI
    except ImportError:
        logger.warning("OpenAI SDK is not installed; LLM fallback disabled for this call")
        return None

    try:
        client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_text},
            ],
            response_format={"type": "json_object"},
            timeout=timeout_s,
            extra_body=extra_body,
        )
        content = response.choices[0].message.content
    except Exception:  # noqa: BLE001 -- provider failures must degrade to rules
        logger.warning("OpenRouter LLM call failed", exc_info=True)
        return None

    if not isinstance(content, str):
        logger.warning("OpenRouter LLM returned non-string content")
        return None
    return content


def call_openrouter_strict(
    *,
    api_key: str,
    model: str,
    system_prompt: str,
    user_text: str,
    timeout_s: float,
    extra_body: dict | None = None,
) -> str:
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise LLMHTTPError("OpenAI SDK is not installed") from exc

    try:
        client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_text},
            ],
            response_format={"type": "json_object"},
            timeout=timeout_s,
            extra_body=extra_body,
        )
    except Exception as exc:  # noqa: BLE001 -- strict path re-raises classified errors
        _raise_classified_openrouter_error(exc)

    try:
        content = response.choices[0].message.content
    except (AttributeError, IndexError, TypeError) as exc:
        raise LLMParseError("OpenRouter LLM response did not contain message content") from exc
    if not isinstance(content, str):
        raise LLMParseError("OpenRouter LLM returned non-string content")
    return content


def _raise_classified_openrouter_error(exc: Exception) -> None:
    if _is_timeout_error(exc):
        raise LLMTimeoutError("OpenRouter LLM call timed out") from exc
    raise LLMHTTPError("OpenRouter LLM HTTP/transport call failed") from exc


def _is_timeout_error(exc: Exception) -> bool:
    timeout_types: list[type[BaseException]] = []
    try:
        from openai import APITimeoutError

        timeout_types.append(APITimeoutError)
    except ImportError:
        pass
    try:
        import httpx

        timeout_types.append(httpx.TimeoutException)
    except ImportError:
        pass
    if timeout_types and isinstance(exc, tuple(timeout_types)):
        return True
    return exc.__class__.__name__ in {
        "APITimeoutError",
        "ConnectTimeout",
        "PoolTimeout",
        "ReadTimeout",
        "TimeoutException",
        "WriteTimeout",
    }


class OpenRouterProviderBase:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout_s: float = 5,
        provider_routing: dict | None = None,
    ) -> None:
        """provider_routing is OpenRouter's request-level "provider" object
        (e.g. {"only": ["deepinfra"]} or {"sort": "latency"}) for choosing which
        host serves the model. None -- what production builds -- sends nothing
        and leaves routing to the model id / preset, exactly as before."""
        self._api_key = api_key
        self._model = model
        self._timeout_s = timeout_s
        self._extra_body = {"provider": provider_routing} if provider_routing else None

    def parse(
        self,
        *,
        raw_text: str,
        reference_year: int,
        trigger: str,
        tenant_id: int,
    ) -> LLMOutput | None:
        _ = tenant_id
        raw_json = call_openrouter(
            api_key=self._api_key,
            model=self._model,
            system_prompt=_build_system_prompt(reference_year, trigger),
            user_text=raw_text,
            timeout_s=self._timeout_s,
            extra_body=self._extra_body,
        )
        if raw_json is None:
            return None
        return _parse_llm_output(raw_json)

    def parse_strict(
        self,
        *,
        raw_text: str,
        reference_year: int,
        trigger: str,
        tenant_id: int,
    ) -> LLMOutput:
        _ = tenant_id
        raw_json = call_openrouter_strict(
            api_key=self._api_key,
            model=self._model,
            system_prompt=_build_system_prompt(reference_year, trigger),
            user_text=raw_text,
            timeout_s=self._timeout_s,
            extra_body=self._extra_body,
        )
        return _parse_llm_output_strict(raw_json)


def _parse_llm_output(raw_json: str) -> LLMOutput | None:
    try:
        data = json.loads(raw_json)
    except json.JSONDecodeError:
        logger.warning("LLM provider returned invalid JSON")
        return None
    if not isinstance(data, dict):
        logger.warning("LLM provider returned JSON that is not an object")
        return None
    return _llm_output_from_dict(data)


def _parse_llm_output_strict(raw_json: str) -> LLMOutput:
    try:
        data = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise LLMParseError("LLM provider returned invalid JSON") from exc
    if not isinstance(data, dict):
        raise LLMParseError("LLM provider returned JSON that is not an object")
    return _llm_output_from_dict(data)


def _llm_output_from_dict(data: dict) -> LLMOutput:
    return LLMOutput(
        intent=_intent_or_none(data.get("intent")),
        checkin_date=_date_or_none(data.get("checkin_date")),
        checkout_date=_date_or_none(data.get("checkout_date")),
        adult_count=_int_or_none(data.get("adult_count")),
        child_count=_int_or_none(data.get("child_count")),
        infant_count=_int_or_none(data.get("infant_count")),
        pet_count=_int_or_none(data.get("pet_count")),
        has_pet=_bool_or_none(data.get("has_pet")),
        last_message_text=_str_or_none(data.get("last_message_text")),
        is_booking_intent=_bool_or_none(data.get("is_booking_intent")),
        needs_clarification=_bool_or_false(data.get("needs_clarification")),
        clarification_reason=_clarification_reason_or_none(data.get("clarification_reason")),
        room_count=_int_or_none(data.get("room_count")),
        intents=_intents_or_empty(data.get("intents")),
        wants_bbq=_bool_or_none(data.get("wants_bbq")),
        answer=_answer_or_none(data.get("answer")),
        stay_choice=_int_or_none(data.get("stay_choice")),
        is_urgent=_bool_or_none(data.get("is_urgent")),
        urgency_category=_urgency_category_or_none(data.get("urgency_category")),
        requests=_listed_only(data.get("requests"), REQUEST_KINDS),
        pet_species=_listed_only(data.get("pet_species"), PET_SPECIES),
    )


def _listed_only(value: object, allowed: tuple[str, ...]) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str) and item in allowed]


_ANSWERS = {"yes", "no", "value", "unrelated", "unclear"}
_URGENCY_CATEGORIES = {*URGENCY_KEYWORDS, "other"}


def _urgency_category_or_none(value: object) -> str | None:
    return value if isinstance(value, str) and value in _URGENCY_CATEGORIES else None


def _answer_or_none(value: object) -> str | None:
    return value if isinstance(value, str) and value in _ANSWERS else None


def _intent_or_none(value: object) -> str | None:
    return value if isinstance(value, str) and value in _ALLOWED_INTENTS else None


def _date_or_none(value: object) -> str | None:
    return value if isinstance(value, str) and _DATE_RE.fullmatch(value) else None


def _int_or_none(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def _bool_or_none(value: object) -> bool | None:
    return value if isinstance(value, bool) else None


def _bool_or_false(value: object) -> bool:
    return value if isinstance(value, bool) else False


def _str_or_none(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _clarification_reason_or_none(value: object) -> str | None:
    return value if value == _CLARIFICATION_REASON else None


def _intents_or_empty(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [
        item
        for item in value
        if isinstance(item, str)
        and (item in _ALLOWED_INTENTS or re.fullmatch(r"faq:[a-z_]+", item))
    ]


def _build_system_prompt(reference_year: int, trigger: str) -> str:
    collision_instruction = ""
    if trigger == "type_3_faq_booking_collision":
        collision_instruction = """

本次是 FAQ topic 與訂房線索同時出現的語意衝突。判斷意圖:
- 若客人在詢問名詞定義、規則或附加服務政策,回 intent "faq"、
  is_booking_intent false。
- 若客人在用該詞表達想訂住宿或查指定日期能否入住,回 intent
  "availability" 或 "booking"、is_booking_intent true。
- 不要判斷實際空房、不要計價、不要產生客人回覆。
- 同時正常抽取日期、人數、寵物、烤肉等欄位(跟其他 trigger 一樣),不要
  因為本次主要任務是判斷意圖就把這些欄位都填 null。
- intents 可列出所有看見的意圖,例如 ["availability", "faq:pets"];
  intent 欄位仍放主要意圖。
"""
    state_continuation_instruction = ""
    if trigger == "type_4_state_continuation_judgment":
        state_continuation_instruction = """

本次情境是客人先前已經在詢問訂房,對話還缺著某些欄位,系統原本要繼續追問缺
的部分。輸入的第一行會用中括號列出已知資訊與還缺什麼,第二行是客人剛剛講的
新的一句話。你只負責判斷:
- 客人是不是還在配合回答/延續這個訂房對話(即使只是簡短回應、或內容跟還缺
  的欄位有關)=> is_booking_intent true。
- 客人已經在講別的事、跟訂房無關(閒聊、道謝、問別的問題、話題轉走)
  => is_booking_intent false。
- 不確定的話,傾向 true(避免漏接真正還在訂房的客人)。
- 不要判斷實際空房、不要計價、不要產生客人回覆。
- 本 trigger 不做欄位抽取;日期、人數、房數、寵物欄位全部填 null。
"""
    bbq_ambiguity_instruction = ""
    if trigger == "type_5_bbq_ambiguity":
        bbq_ambiguity_instruction = """

本次情境是客人訊息裡有提到「烤肉」或「BBQ」,但規則引擎判斷不出客人是要還
是不要。請判斷 wants_bbq:
- 客人明確表示要加烤肉、有烤肉需求 => true。
- 客人明確表示不要烤肉、婉拒烤肉這個服務 => false。
- 只是在問烤肉相關的費用、政策、地點、時段等,沒有明確表態要不要
  => null(不要用「有問到烤肉」自己腦補成 true)。
- 同時正常抽取日期、人數、寵物、意圖等其他欄位。
"""
    unclassified_inquiry_instruction = ""
    if trigger == "type_6_unclassified_inquiry":
        unclassified_inquiry_instruction = """

本次情境是規則引擎判斷不出這句話屬於哪一種分類(訊息看起來像是在問問題,但
不屬於價格/空房/訂房/常見 FAQ 任何一種)。請判斷這句話真正的意圖,並正常抽
取日期、人數、寵物、烤肉等欄位。單純問候、感謝、閒聊(這種訊息通常根本不會
被送進這個 trigger,但如果真的收到)=> intent "other"、is_booking_intent
false。
"""
    question_answer_instruction = ""
    answer_schema = ""
    if trigger == "type_8_question_answer":
        question_answer_instruction = """

本次情境是系統剛問了客人一個問題,客人正在回答。輸入第一行的中括號寫著系統
問的那句話和已知的訂單資料,第二行是客人的回答。你只負責判斷客人怎麼回答這
個問題,填 answer:
- "yes":是非題,客人同意,例如「好」「可以」「OK」「麻煩了」「就照你說的」。
- "no":是非題,客人不同意、要維持原本的,例如「不用」「不要改」「維持原本」。
- "value":客人給了具體的值。
  - 房數(問幾間房,或是非題裡客人自己講了房數,例如「還是3間好了」「開4間」):
    填 room_count,是總共要開幾間。「全部」「全開」「包棟」「整棟」=> 本館總房數。
    房型組合要加總,例如「4人房2間 2人房2間」=> 4;這裡的「4人」是幾人房,不是入住人數。
    像「4/4」的寫法可能是日期,也可能是每間房住幾人(4/4 = 兩間各住 4 人,不是 4 間);
    看不出來就填 "unclear"。
  - 選日期(系統列了幾組日期請客人選):填 stay_choice,第幾組,從 1 開始。
- "unrelated":客人在講跟這個問題無關的事,例如問別的問題、聊別的。
- "unclear":看不出客人的意思。不確定一律填 "unclear",不要猜。
訊息裡沒寫出來的數字,不要自己推一個出來。
本 trigger 只填 answer、room_count、stay_choice;其他欄位全部填 null。
不要判斷實際空房、不要計價、不要產生客人回覆。
answer 一定要填(見下方 JSON schema)。
"""
        answer_schema = (
            ',\n  "answer": "yes|no|value|unrelated|unclear",\n  "stay_choice": "integer|null"'
        )
    urgency_instruction = ""
    if trigger == "type_9_message_triage":
        categories = "|".join([*URGENCY_KEYWORDS, "other"])
        urgency_instruction = """

本次只做分流判斷,填三樣東西:

一、is_urgent:客人是不是在回報「住宿現場、此刻正在發生、需要主人馬上處理」的狀況。
- 是 => true。例如漏水、淹水、水一直流、停電、沒熱水、瓦斯味、門打不開或被鎖在外面、
  有人在民宿受傷、起火或冒煙、有陌生人闖入。看意思判斷,不要只看字眼,
  例如「天花板在滴水」「浴室水龍頭關不起來」都算。
- 否 => false。例如:事情不是發生在民宿,只是在說明取消或改期的原因(家人生病、臨時有事);
  已經解決的事;入住前的一般問題、抱怨、心得、建議、訂房詢問、問候、道謝。
- 不確定 => false。
urgency_category 填最接近的一類;都不像填 "other";is_urgent false 時填 null。

二、requests:這則訊息裡客人要的每一件事,從下面選(可以多個):
- "booking":想訂房、詢價、問某天有沒有空房,或是在補充/回答訂房資料(日期、人數、房數、
  寵物、烤肉、車位數)。還在詢價、沒說已經訂好時,改日期、改人數、改房數也都是 "booking"。
- "faq":問民宿的固定資訊,而且是下列主題之一:早餐、入住與退房時間(含問能不能延後退房、
  怎麼收費)、寵物規定、wifi、停車、包棟方式、設備與備品、烤肉、訂金與保證金、房型與房間數、
  地址與位置。
- "booking_change":客人明講已經訂好或付過訂金的訂房,要變更或要主人處理的事,例如要取消、
  改期、延期、加減人數或服務、通知已匯款、要求先保留;或直接告知要延後退房(不是在問能不能)。
  只是告知已經訂好(例如說在哪裡訂的),沒有要變更或處理任何事 => "info_only"。
- "unsupported":客人在問或要求,但不屬於上面任何一種,例如旅遊補助、優惠或折扣、找真人、
  遺失物、損壞賠償、合作提案、問不存在的方案、問別家民宿、一次要兩種不同的報價。
- "info_only":只是告知(例如幾點到)、問候、道謝、心得,沒有在問或要求任何事。
不確定某個問題算不算 "faq" 時,填 "unsupported"。

三、pet_species:訊息裡客人要帶的每一種動物:"dog"、"cat",明確說是其他動物(兔子、倉鼠、鳥…)
填 "other";有說要帶寵物但沒說是什麼動物(例如「有寵物」「1小隻」)填 "unknown",不要猜。
只是在問規定、沒有說要帶,或沒提到動物 => []。

本 trigger 只填 is_urgent、urgency_category、requests、pet_species;其他欄位全部填 null。
不要產生客人回覆。
"""
        answer_schema += (
            f',\n  "is_urgent": "boolean",\n  "urgency_category": "{categories}|null"'
            ',\n  "requests": ["booking|faq|booking_change|unsupported|info_only"]'
            ',\n  "pet_species": ["dog|cat|other|unknown"]'
        )
    return f"""
你是民宿訂房訊息的欄位抽取器。只輸出 JSON,不要解釋,不要產生給客人的回覆文字。

任務:
- 從客人訊息抽出入住日期、退房日期、人數、寵物、烤肉需求、意圖。
- 日期一律輸出 YYYY-MM-DD。沒有明寫年份時使用 {reference_year}。
- 無法判斷的欄位填 null。
- tenant_id 不在 prompt 中使用,也不可輸出。

trigger: {trigger}
{collision_instruction}{state_continuation_instruction}{bbq_ambiguity_instruction}{unclassified_inquiry_instruction}{question_answer_instruction}{urgency_instruction}

簡寫日期範例:
- "7/28-29" => checkin_date "2026-07-28", checkout_date "2026-07-29"
- "28入住29退房" 若沒有月份脈絡,日期欄位填 null。

裸日期意圖判斷:
- 像訂房或詢價,例如入住退房日期、想詢價、想訂房 => is_booking_intent true。
- 只是提到日期但非訂房,例如合約到期、上次來過 => is_booking_intent false。

範圍太大且無法補出確切日期,例如暑假、下個月:
- needs_clarification true
- clarification_reason "date_range_too_broad"
- 日期欄位填 null

wants_bbq 一律採保守判斷:沒有明確表態要或不要,一律填 null,不要因為訊息
提到「烤肉」就自動猜成 true。

不准猜(寧可填 null,系統會自己去問客人;猜錯會報錯價):
- 人數是範圍或約數,例如「8～12人」「9-13」「20左右」「大概10位」
  => adult_count、child_count 都填 null,不要挑其中一個數字。
- 有寵物但沒寫幾隻,例如「有帶狗」「四個月小狗」=> pet_count 填 null。
- 列舉多個日期,例如「8/15、16、17」「9/5、6」,或給了兩組以上候選日期,
  例如「8/24-8/26、8/25-8/27」=> checkin_date、checkout_date 都填 null。
- 人數、寵物數、房數:訊息裡沒有寫出來的數字,不要自己推一個出來,填 null。

這些「不是猜」,照常換算填入:
- 簡寫或口語但只有一種讀法的日期,例如「7/28-29」「下週五住到禮拜天」。
- 中文數字或口語數量,例如「兩隻狗」=> pet_count 2、「十個大人」=> adult_count 10。

JSON schema:
{{
  "intent": "price|availability|booking|faq|other|unknown|null",
  "intents": ["price|availability|booking|faq|faq:topic|other|unknown"],
  "checkin_date": "YYYY-MM-DD|null",
  "checkout_date": "YYYY-MM-DD|null",
  "adult_count": "integer|null",
  "child_count": "integer|null",
  "infant_count": "integer|null",
  "pet_count": "integer|null",
  "room_count": "integer|null",
  "has_pet": "boolean|null",
  "wants_bbq": "boolean|null",
  "last_message_text": "string|null",
  "is_booking_intent": "boolean|null",
  "needs_clarification": "boolean",
  "clarification_reason": "date_range_too_broad|null"{answer_schema}
}}
""".strip()
