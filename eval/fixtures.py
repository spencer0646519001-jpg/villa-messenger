"""
Environment reconstruction for one eval case: real tenant seeding, a deterministic
availability stub, and turn-by-turn timestamp/operation-mode reconstruction.

Every stub here is keyed off data already present in the case row (production_reference,
gold.expected_action) -- never off live Calendar/LINE/LLM, and never off
gold.expected_fields (which would hand the answer to the thing under test). See the
eval plan's "Key design decisions" section for the rationale on each of these.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from app.clients.taiwan_holiday_client import TaiwanHolidayError
from app.repositories.holiday_calendar_repository import HolidayCalendarRepository
from app.repositories.manual_hold_repository import ManualHoldRepository
from app.repositories.operation_state_repository import OperationStateRepository
from app.repositories.tenant_repository import TenantRepository
from app.services.holiday_calendar_service import HolidayCalendarService
from app.services.operation_mode_service import OperationModeService
from app.services.tenant_config_loaders import make_tenant_special_dates_loader

TENANT_SLUG = "zhen123-house"
TENANT_TIMEZONE = "Asia/Taipei"

# Anchor for the replay's "now": a fixed, daytime Taipei timestamp so
# night-window / stale-off-reconfirm logic behaves deterministically regardless of
# when the eval actually runs.
#
# It must also sit BEFORE every stay date the dataset asks about. These are real
# customer conversations, so each one was written while its dates were still
# ahead; parsing now resolves a bare "8/10" to the next time it occurs, and an
# anchor later than the dataset (this was 2026-08-17, past 43 of the 55 gold
# date fields) would roll almost every case into the following year and score
# the harness rather than the app. Gold dates span 2026-07-11..2026-10-26, so
# early July clears them all while keeping the year -- and therefore the summer
# and holiday price rules that apply -- exactly as before.
_ANCHOR_LOCAL = datetime(2026, 7, 1, 14, 0, tzinfo=ZoneInfo(TENANT_TIMEZONE))
ANCHOR_NOW_UTC = _ANCHOR_LOCAL.astimezone(timezone.utc)

_STALE_RECONFIRM_LABEL = "stale_context_reconfirm"


def seed_tenant(database_path: str | Path) -> int:
    """Create the one real tenant (zhen123-house) this eval replays against.
    Reuses the real, checked-in data/tenants/zhen123-house/config.json via the same
    loaders production uses -- read-only, no network."""
    return TenantRepository(database_path).create_tenant(
        slug=TENANT_SLUG,
        name=TENANT_SLUG.title(),
        timezone=TENANT_TIMEZONE,
        default_language="zh-TW",
        emergency_phone="0975-639-757",
    )


@dataclass(frozen=True)
class AvailabilityOutcome:
    status: str
    result: Any = None
    error_reason: str | None = None


class FakeAvailabilityService:
    """Deterministic AvailabilityServiceLike stub. Blocks any checkin date whose
    ISO string is in `blocked_checkin_dates` -- built per-case from the case's OWN
    gold.expected_action (see build_availability_service), never from live Calendar
    and never from gold.expected_fields."""

    enabled = True

    def __init__(self, blocked_checkin_dates: frozenset[str] = frozenset()) -> None:
        self._blocked = blocked_checkin_dates

    def check(self, *, checkin_date: date, checkout_date: date) -> AvailabilityOutcome:
        if checkin_date.isoformat() in self._blocked:
            return AvailabilityOutcome(status="blocked")
        return AvailabilityOutcome(status="available")


def build_availability_service(case: dict) -> FakeAvailabilityService:
    """A case is treated as a full-house scenario purely from its own
    gold.expected_action (an explicit, human-labeled ground truth about what this
    case is testing) -- sanctioned by the eval spec's section 4 ("use ... an isolated
    deterministic fake/stub according to the case's gold expectation"). Every other
    case gets an always-available calendar, matching evaluate_availability_gate's own
    default behavior when no calendar is configured."""
    expected_action = case.get("gold", {}).get("expected_action") or ""
    if "full_house" not in expected_action:
        return FakeAvailabilityService()
    checkin = (case.get("gold", {}).get("expected_fields") or {}).get("checkin_date")
    blocked = frozenset({checkin}) if checkin else frozenset()
    return FakeAvailabilityService(blocked)


def customer_turns(case: dict) -> list[dict]:
    """The history turns to replay: the customer's own messages only. eval v2
    keeps the bot's recorded actions as role="assistant" entries for the human
    labeler; replaying those as customer text would invent messages."""
    return [h for h in case.get("history") or [] if h.get("role", "user") == "user"]


def turn_timestamps(case: dict) -> list[datetime]:
    """One UTC timestamp per replayed turn (customer history..., final), oldest first.

    eval v2 cases carry each message's real send time (`created_at` on history
    turns, `input_created_at` on the final one) and are replayed at that time,
    so "明天", "明年" and a bare "1/1" resolve the way they did for the customer.

    v1 cases have no real times: consecutive turns are `session_gap_hours`
    apart (6h in that dataset), counting backward from ANCHOR_NOW_UTC so the
    FINAL turn always lands exactly on the anchor -- a documented
    approximation (eval plan decision 4)."""
    history = customer_turns(case)
    real = [h.get("created_at") for h in history] + [case.get("input_created_at")]
    if all(real):
        return [datetime.fromisoformat(t).astimezone(timezone.utc) for t in real]
    gap_hours = case.get("session_gap_hours", 6)
    total_turns = len(history) + 1
    return [
        ANCHOR_NOW_UTC - timedelta(hours=gap_hours * (total_turns - 1 - i))
        for i in range(total_turns)
    ]


PAUSED_BY_OWNER = "paused_by_owner"


def turn_operation_modes(case: dict) -> list[str]:
    """One of "on"/"off"/"paused_by_owner" per replayed turn.

    eval v2 states the mode explicitly (`replay_mode`):
      "on"          -- every turn on: "what should the bot have said?"
      "as_recorded" -- each turn in the state it really had; paused_by_owner
                       means the system was on but the owner had taken this
                       customer over (manual hold).
    v1 cases have no replay_mode and keep the original rule below."""
    replay_mode = case.get("replay_mode")
    history = customer_turns(case)
    if replay_mode == "on":
        return ["on"] * (len(history) + 1)
    if replay_mode == "as_recorded":
        final = (case.get("production_reference") or {}).get("system_state_at_time") or "on"
        return [h.get("system_state_at_time") or "on" for h in history] + [final]
    return _v1_turn_operation_modes(case)


def _v1_turn_operation_modes(case: dict) -> list[str]:
    """One of "on"/"off" per replayed turn (history..., final), matching
    turn_timestamps' ordering.

    Default: every turn (history and final alike) uses the CURRENT case row's own
    `production_reference.system_state_at_time` -- data already present per case, not
    fabricated. The one documented exception: cases whose gold.expected_action names
    the stale-context-reconfirm scenario, whose gold.notes explicitly describe an
    off-mode history followed by an on-mode current turn; the dataset has no
    per-history-turn state field, so history turns there are reconstructed as "off"
    and only the final turn uses the case's own declared state (eval plan decision 3).
    """
    history = case.get("history") or []
    final_mode = (case.get("production_reference") or {}).get("system_state_at_time") or "on"
    expected_action = case.get("gold", {}).get("expected_action") or ""
    history_mode = "off" if _STALE_RECONFIRM_LABEL in expected_action else final_mode
    return [history_mode] * len(history) + [final_mode]


def build_operation_mode_service(
    database_path: str | Path, *, now: datetime
) -> OperationModeService:
    """A fresh service bound to a fixed `now`. Callers call turn_on/turn_off
    immediately before replaying a turn (with this same service) so
    is_system_active() reflects that turn's reconstructed mode regardless of
    manual-override expiry windows computed at a different `now`."""
    return OperationModeService(
        repo=OperationStateRepository(database_path),
        now_provider=lambda: now,
    )


def apply_operation_mode(
    service: OperationModeService,
    *,
    tenant_id: int,
    mode: str,
    database_path: str | Path,
    platform_user_id: str,
    now: datetime,
) -> None:
    """Put the system in this turn's mode. paused_by_owner is the system ON
    with this one customer under the owner's manual hold -- the same hold the
    owner's "/<顯示名稱>" command writes -- so the bot must stay quiet for them."""
    # Never cleared here: the pipeline places holds of its own (repeat-question
    # and declined-suggestion handoffs), and a replayed turn must not lift them.
    if mode == PAUSED_BY_OWNER:
        ManualHoldRepository(database_path).upsert_pause(
            tenant_id=tenant_id,
            platform="line",
            platform_user_id=platform_user_id,
            paused_until_iso=(now + timedelta(hours=12)).isoformat(),
            owner_id=None,
        )
    if mode == "off":
        service.turn_off(tenant_id=tenant_id, tenant_timezone=TENANT_TIMEZONE)
    else:
        service.turn_on(tenant_id=tenant_id, tenant_timezone=TENANT_TIMEZONE)


# The government working-day calendars production had cached on 2026-12-06,
# copied verbatim from its holiday_calendar_cache (public data, no customer
# content). Seeding them lets the replay take production's real pricing path --
# fetched national calendar merged under the tenant's config, plus the gate
# that refuses to price an uncovered year -- with no network access.
_HOLIDAY_DATA_DIR = Path(__file__).parent / "data"


class _OfflineHolidayClient:
    """Network is never available in eval: a year missing from the seeded
    cache fails exactly as a production fetch outage would."""

    def fetch_year(self, year: int):
        raise TaiwanHolidayError(f"eval replay is offline; no calendar for {year}")


def build_holiday_calendar_service(database_path: str | Path) -> HolidayCalendarService:
    repository = HolidayCalendarRepository(database_path)
    for path in sorted(_HOLIDAY_DATA_DIR.glob("holiday_calendar_*.json")):
        year = int(path.stem.rsplit("_", 1)[1])
        repository.save_payload(year, json.loads(path.read_text(encoding="utf-8")))
    return HolidayCalendarService(
        repository=repository,
        client=_OfflineHolidayClient(),
        tenant_config_special_dates_loader=make_tenant_special_dates_loader(database_path),
    )
