"""Seed two suburban kiosks, original-copy crates and limited refill runs."""
from datetime import date,timedelta


def seed(conn):
    conn.execute(
        """
        INSERT INTO news_kiosks(code,description,service_route) VALUES
         ('CB-STOP','池北车站书报亭','OUTER-W'),('TR-STOP','塘西小报亭','OUTER-E') ON CONFLICT(code) DO NOTHING
        """
    )
    conn.execute(
        """
        INSERT INTO press_editions(code,publication,publication_day,arrival_block) VALUES
          ('SUB-1130','郊讯早刊','2026-11-30','dawn') ON CONFLICT(code) DO NOTHING
        """
    )
    conn.execute(
        """
        INSERT INTO refill_vans(code,service_route,service_day,departure,copy_capacity) VALUES
          ('VAN-W-A','OUTER-W','2026-11-30','2026-11-30T10:15:00+08:00',2),
          ('VAN-W-B','OUTER-W','2026-11-30','2026-11-30T12:20:00+08:00',3),
          ('VAN-E-A','OUTER-E','2026-11-30','2026-11-30T10:05:00+08:00',2) ON CONFLICT(code) DO NOTHING
        """
    )
    previous = date(2026,11,30)
    values = (0,2,1,3,1,4,2,3,1,3,5,2,4,0)
    with conn.cursor() as cursor:
        for code, prefix in (("CB-STOP","CB"),("TR-STOP","TR")):
            cursor.executemany(
                """
                INSERT INTO morning_manifest(serial,kiosk,edition,crate_ref) VALUES (%s,%s,'SUB-1130',%s)
                ON CONFLICT(serial) DO NOTHING
                """, [(f"{prefix}-{i:02}",code,f"{prefix}-CRATE-00") for i in range(1,6)],
            )
            cursor.executemany(
                """
                INSERT INTO archived_shortages(kiosk,service_day,arrival_block,missing_count) VALUES (%s,%s,%s,%s)
                ON CONFLICT(kiosk,service_day,arrival_block) DO NOTHING
                """, [(code,previous-timedelta(days=7*ix),block,value if block=="dawn" else value+2)
                      for ix,value in enumerate(values,1) for block in ("dawn","noon")],
            )
