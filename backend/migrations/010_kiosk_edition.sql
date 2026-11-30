CREATE TABLE news_kiosks(
    code text PRIMARY KEY,
    description text NOT NULL,
    service_route text NOT NULL
);
CREATE TABLE press_editions(
    code text PRIMARY KEY,
    publication text NOT NULL,
    publication_day date NOT NULL,
    arrival_block text NOT NULL CHECK(arrival_block IN ('dawn','noon')),
    UNIQUE(publication,publication_day,arrival_block)
);
CREATE TABLE morning_manifest(
    serial text PRIMARY KEY,
    kiosk text NOT NULL REFERENCES news_kiosks(code),
    edition text NOT NULL REFERENCES press_editions(code),
    crate_ref text NOT NULL
);
CREATE TABLE morning_acknowledgements(
    kiosk text NOT NULL REFERENCES news_kiosks(code),
    edition text NOT NULL REFERENCES press_editions(code),
    count_ref text NOT NULL UNIQUE,
    actual_count integer NOT NULL CHECK(actual_count>=0),
    acknowledged_by text NOT NULL REFERENCES users(username),
    PRIMARY KEY(kiosk,edition)
);
CREATE TABLE morning_received(
    serial text PRIMARY KEY REFERENCES morning_manifest(serial)
);
CREATE TABLE archived_shortages(
    kiosk text NOT NULL REFERENCES news_kiosks(code),
    service_day date NOT NULL,
    arrival_block text NOT NULL CHECK(arrival_block IN ('dawn','noon')),
    missing_count integer NOT NULL CHECK(missing_count BETWEEN 0 AND 150),
    PRIMARY KEY(kiosk,service_day,arrival_block)
);
