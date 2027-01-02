"""Only Phi writes to the operator.

The rake, stepped on four times: 2160fbd (July, workflow failures ordered a
post), a3c8899 (Dec 31, typeahead thresholds as fixed sentences, reverted by
4b0dabf), 8c2456d (Jan 1, ecosystem links DMed as a fixed receipt), and the
provider, recovery and noti watches, which formatted their own DMs. Each
watcher had the delivery function in reach. Watchers now hand Phi a signal
(services/signals.py); the functions that put text in the operator's DMs are
called only from her tools.
"""

import re
from pathlib import Path

SRC = Path(__file__).parent.parent / "src" / "bot"
SENDERS = re.compile(
    r"\b(send_report|_send_text|respond|send_message|add_reaction)\s*\("
)
ALLOWED = {
    SRC / "core" / "operator_reports.py",  # defines them
    SRC / "tools" / "operator_reports.py",  # report_operator, reply/react_operator_dm
}


def test_only_phis_tools_message_the_operator():
    offenders = [
        f"{path.relative_to(SRC)}:{n}: {line.strip()}"
        for path in SRC.rglob("*.py")
        if path not in ALLOWED
        for n, line in enumerate(path.read_text().splitlines(), 1)
        if SENDERS.search(line)
    ]
    assert not offenders, (
        "a watcher is writing to the operator itself; hand Phi a signal "
        "with bot.services.signals.deliver instead:\n" + "\n".join(offenders)
    )
