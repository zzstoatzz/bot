"""One-time history for [TYPEAHEAD SEARCH], so her first episode has company.

Computed from typeahead's stored counts for December 8 to 26, 2026, with its own
labels. Run once inside the container; repeating it changes nothing:

    docker exec -i phi python - < scripts/seed_typeahead_episodes.py
"""

from bot.core import operator_reports, typeahead_health

# opened, ended, worst label, answered and failed in the worst 10 minutes
EPISODES: list[tuple[int, int, typeahead_health.State, int, int]] = [
    (1796752200, 1796752500, "failing", 114, 7),
    (1796756700, 1796757300, "failing", 160, 8),
    (1796792100, 1796792400, "failing", 40, 6),
    (1796839500, 1796839800, "failing", 101, 6),
    (1796937900, 1796945400, "failing", 118, 16),
    (1797013500, 1797013800, "failing", 56, 5),
    (1797200700, 1797233400, "down", 190, 190),
    (1797278700, 1797279300, "failing", 115, 12),
    (1797396900, 1797400800, "down", 79, 35),
    (1797519600, 1797520200, "failing", 54, 7),
    (1797787800, 1797788100, "failing", 88, 6),
    (1797795300, 1797799200, "failing", 70, 9),
    (1797807900, 1797811800, "failing", 125, 10),
    (1797833400, 1797835800, "failing", 118, 11),
    (1797856800, 1797867600, "failing", 87, 9),
    (1797872400, 1797876000, "failing", 72, 6),
    (1797880500, 1797881100, "failing", 90, 6),
    (1797899700, 1797900300, "failing", 123, 7),
    (1798277700, 1798278300, "failing", 36, 7),
    (1798309200, 1798309800, "failing", 84, 7),
]


def main() -> None:
    with operator_reports.connect() as db:
        typeahead_health.create_tables(db)
        db.executemany(
            "INSERT OR IGNORE INTO typeahead_episodes VALUES (?,?,?,?,?,'ok',NULL,0,0,0)",
            EPISODES,
        )
        count = db.execute("SELECT COUNT(*) FROM typeahead_episodes").fetchone()[0]
    print(count, "episodes on record")


if __name__ == "__main__":
    main()
