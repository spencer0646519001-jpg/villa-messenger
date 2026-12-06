CREATE TABLE IF NOT EXISTS tenants (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    timezone TEXT NOT NULL,
    default_language TEXT NOT NULL,
    emergency_phone TEXT,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tenant_channels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id INTEGER NOT NULL,
    platform TEXT NOT NULL,
    channel_id TEXT,
    channel_name TEXT,
    access_token_ref TEXT,
    channel_secret_ref TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(platform, channel_id),
    FOREIGN KEY (tenant_id) REFERENCES tenants(id)
);

CREATE TABLE IF NOT EXISTS tenant_owners (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id INTEGER NOT NULL,
    platform TEXT NOT NULL,
    platform_user_id TEXT NOT NULL,
    display_name TEXT,
    role TEXT NOT NULL DEFAULT 'owner',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(tenant_id, platform, platform_user_id),
    FOREIGN KEY (tenant_id) REFERENCES tenants(id)
);

CREATE TABLE IF NOT EXISTS processed_webhook_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id INTEGER NOT NULL,
    webhook_event_id TEXT NOT NULL,
    -- Reserved for future cleanup of old dedupe records; do not remove.
    created_at TEXT NOT NULL,
    UNIQUE(tenant_id, webhook_event_id),
    FOREIGN KEY (tenant_id) REFERENCES tenants(id)
);

CREATE TABLE IF NOT EXISTS contacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id INTEGER NOT NULL,
    platform TEXT NOT NULL,
    platform_user_id TEXT NOT NULL,
    display_name TEXT,
    role TEXT NOT NULL DEFAULT 'guest',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(tenant_id, platform, platform_user_id),
    FOREIGN KEY (tenant_id) REFERENCES tenants(id)
);

CREATE TABLE IF NOT EXISTS reservations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id INTEGER NOT NULL,
    booking_code TEXT NOT NULL,
    guest_name TEXT,
    checkin_date TEXT,
    checkout_date TEXT,
    room_name TEXT,
    status TEXT NOT NULL DEFAULT 'active',
    notes TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(tenant_id, booking_code),
    FOREIGN KEY (tenant_id) REFERENCES tenants(id)
);

CREATE TABLE IF NOT EXISTS conversation_links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id INTEGER NOT NULL,
    contact_id INTEGER NOT NULL,
    reservation_id INTEGER NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(tenant_id, contact_id, reservation_id),
    FOREIGN KEY (tenant_id) REFERENCES tenants(id),
    FOREIGN KEY (contact_id) REFERENCES contacts(id),
    FOREIGN KEY (reservation_id) REFERENCES reservations(id)
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id INTEGER NOT NULL,
    platform TEXT NOT NULL,
    platform_user_id TEXT NOT NULL,
    contact_id INTEGER,
    reservation_id INTEGER,
    customer_display_name TEXT,
    message_text TEXT NOT NULL,
    category TEXT NOT NULL,
    risk_level INTEGER,
    reply_text TEXT,
    is_night INTEGER NOT NULL,
    is_urgent INTEGER NOT NULL DEFAULT 0,
    needs_manual_followup INTEGER NOT NULL DEFAULT 0,
    send_alert_to_owner INTEGER NOT NULL DEFAULT 0,
    handled INTEGER NOT NULL DEFAULT 0,
    system_state_at_time TEXT NOT NULL DEFAULT 'unknown',
    created_at TEXT NOT NULL,
    raw_log_payload TEXT,
    FOREIGN KEY (tenant_id) REFERENCES tenants(id),
    FOREIGN KEY (contact_id) REFERENCES contacts(id),
    FOREIGN KEY (reservation_id) REFERENCES reservations(id)
);

CREATE TABLE IF NOT EXISTS inquiries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id INTEGER NOT NULL,
    contact_id INTEGER,
    message_id INTEGER,
    platform TEXT NOT NULL,
    platform_user_id TEXT NOT NULL,
    checkin_date TEXT,
    checkout_date TEXT,
    nights INTEGER,
    adult_count INTEGER,
    child_count INTEGER,
    infant_count INTEGER,
    guest_count INTEGER,
    has_pet INTEGER NOT NULL DEFAULT 0,
    pet_count INTEGER,
    pet_type TEXT,
    pet_fee_per_pet INTEGER,
    pet_fee_total INTEGER,
    needs_pet_count_confirmation INTEGER NOT NULL DEFAULT 0,
    inquiry_type TEXT NOT NULL,
    estimated_lodging_price INTEGER,
    long_stay_discount INTEGER,
    estimated_total_price INTEGER,
    price_basis TEXT,
    availability_status TEXT DEFAULT 'needs_manual_confirmation',
    status TEXT NOT NULL DEFAULT 'new',
    original_message TEXT NOT NULL,
    reply_text TEXT,
    needs_owner_confirmation INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    FOREIGN KEY (tenant_id) REFERENCES tenants(id),
    FOREIGN KEY (contact_id) REFERENCES contacts(id),
    FOREIGN KEY (message_id) REFERENCES messages(id)
);

CREATE TABLE IF NOT EXISTS tenant_operation_state (
    tenant_id INTEGER PRIMARY KEY,
    auto_schedule_enabled INTEGER NOT NULL DEFAULT 1,
    auto_on_start_time TEXT NOT NULL DEFAULT '23:00',
    auto_on_end_time TEXT NOT NULL DEFAULT '08:00',
    manual_mode TEXT,
    manual_set_at TEXT,
    manual_valid_until TEXT,
    last_changed_by_owner_id INTEGER,
    last_digest_sent_date TEXT,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (tenant_id) REFERENCES tenants(id)
);

-- Per-customer manual handoff: owner pauses ONE customer via a LINE command
-- (see /<display name> toggle in the webhook route) so the schedule-driven
-- auto-on window does not barge into a conversation the owner is handling.
-- One row per paused customer; resuming deletes the row (absence == not paused).
CREATE TABLE IF NOT EXISTS conversation_manual_holds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id INTEGER NOT NULL,
    platform TEXT NOT NULL,
    platform_user_id TEXT NOT NULL,
    paused_until TEXT NOT NULL,
    created_by_owner_id INTEGER,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(tenant_id, platform, platform_user_id),
    FOREIGN KEY (tenant_id) REFERENCES tenants(id)
);

CREATE TABLE IF NOT EXISTS conversation_states (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id INTEGER NOT NULL,
    platform TEXT NOT NULL,
    platform_user_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'in_progress',
    intent TEXT,
    checkin_date TEXT,
    checkout_date TEXT,
    adult_count INTEGER,
    child_count INTEGER,
    infant_count INTEGER,
    room_count INTEGER,
    pet_count INTEGER,
    has_pet INTEGER NOT NULL DEFAULT 0,
    wants_bbq INTEGER NOT NULL DEFAULT 0,
    last_message_text TEXT,
    -- Set when a slot update happened while the tenant was off/paused (schedule
    -- off OR a per-customer handoff pause), so the reply composer can nudge the
    -- customer to reconfirm stale context once the bot wakes back up, instead of
    -- silently quoting from data collected while nobody was actually listening.
    accumulated_while_off INTEGER NOT NULL DEFAULT 0,
    last_off_mode_update_at TEXT,
    -- The last question the bot asked in this conversation and how many times
    -- in a row; the third identical ask hands the customer to the owner
    -- instead (docs/design_repeat_question_handoff_2026-12.md).
    last_question_key TEXT,
    last_question_repeats INTEGER NOT NULL DEFAULT 0,
    -- How a completed conversation ended ('quote' / 'full_house' / NULL for a
    -- handover or a row from before this column) and when, by the service
    -- clock: a follow-up within a few hours of a quote continues it
    -- (docs/design_requote_after_quote_2026-12.md).
    completed_by TEXT,
    completed_at TEXT,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (tenant_id) REFERENCES tenants(id)
);

CREATE INDEX IF NOT EXISTS idx_conv_states_lookup
    ON conversation_states (tenant_id, platform_user_id, status);

-- At most one active (in_progress) conversation per user. Completed/expired
-- rows are excluded from the constraint, so history accumulates freely.
CREATE UNIQUE INDEX IF NOT EXISTS idx_conv_states_one_active
    ON conversation_states (tenant_id, platform, platform_user_id)
    WHERE status = 'in_progress';

-- One row per calendar year of the Taiwan government working-day calendar.
-- Holds the payload as fetched rather than the derived holiday lists, so the
-- derivation rule in app/domain/holiday_calendar.py can change without a
-- refetch. Not tenant-scoped: it is national data, identical for every tenant.
--
-- This is a brand-new table, so init_db()'s CREATE TABLE IF NOT EXISTS is the
-- whole migration -- no _ensure_column backfill needed. An existing deployed
-- database still has to run init_db() once for the table to appear.
CREATE TABLE IF NOT EXISTS holiday_calendar_cache (
    year       INTEGER PRIMARY KEY,
    payload    TEXT NOT NULL,
    fetched_at TEXT NOT NULL
);
