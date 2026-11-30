CREATE TABLE kiosk_shortages(
    original_serial text PRIMARY KEY REFERENCES morning_manifest(serial),
    report_ref text NOT NULL UNIQUE,
    reported_by text NOT NULL REFERENCES users(username)
);
CREATE TABLE refill_vans(
    code text PRIMARY KEY,
    service_route text NOT NULL,
    service_day date NOT NULL,
    departure timestamptz NOT NULL,
    copy_capacity integer NOT NULL CHECK(copy_capacity BETWEEN 1 AND 250)
);
CREATE TABLE refill_dispatches(
    original_serial text PRIMARY KEY REFERENCES kiosk_shortages(original_serial),
    replacement_serial text NOT NULL UNIQUE,
    van text NOT NULL REFERENCES refill_vans(code),
    forecast_job bigint NOT NULL REFERENCES jobs(id),
    packed_by text NOT NULL REFERENCES users(username),
    CHECK(original_serial<>replacement_serial)
);
CREATE TABLE refill_receipts(
    replacement_serial text PRIMARY KEY REFERENCES refill_dispatches(replacement_serial),
    acceptance_ref text NOT NULL UNIQUE,
    received_at timestamptz NOT NULL,
    checked_by text NOT NULL REFERENCES users(username)
);
