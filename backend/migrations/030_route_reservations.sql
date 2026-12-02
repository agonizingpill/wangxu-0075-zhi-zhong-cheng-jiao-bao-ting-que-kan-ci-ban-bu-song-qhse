CREATE TABLE refill_reservations(
    van text NOT NULL REFERENCES refill_vans(code),
    edition text NOT NULL REFERENCES press_editions(code),
    kiosks text[] NOT NULL,
    slots integer NOT NULL CHECK(slots>=0),
    sample_days date[] NOT NULL,
    forecast_job bigint NOT NULL REFERENCES jobs(id),
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(van,edition)
);
