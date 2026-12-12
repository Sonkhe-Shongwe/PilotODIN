"""Fixed-schema receipt publication state machine. No live API target or CLI."""
import json
import re
import sqlite3

OP = 'P4-WSL-V21-NATIVE-RECOVERY-20261201'
MARK = '<!-- pilotodin-wsl-v21-native-recovery -->'


def require(ok, code):
    if not ok:
        raise ValueError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True)


def receipt_body(value):
    keys = {'operation','status','package_count','archive_bytes','retained_original','receipt_sha256','acceptance_credit'}
    require(type(value) is dict and set(value) == keys, 'RECEIPT_FIELDS')
    require(value['operation'] == OP and value['status'] == 'PASS_ARCHIVES_STAGED_NOTICE_REVIEW_PENDING'
            and type(value['package_count']) is int and value['package_count'] == 60
            and type(value['archive_bytes']) is int and value['archive_bytes'] == 91443642
            and type(value['retained_original']) is int and value['retained_original'] == 5
            and type(value['acceptance_credit']) is int and value['acceptance_credit'] == 0
            and type(value['receipt_sha256']) is str and re.fullmatch(r'[0-9a-f]{64}',value['receipt_sha256']), 'RECEIPT_SCOPE')
    return MARK + '\nOwner-local recovery summary; not acceptance or licence clearance.\n```json\n' + canonical(value) + '\n```'


class Journal:
    """Use only inside a verified private owner-local directory."""
    def __init__(self, path, receipt):
        self.db = sqlite3.connect(path, timeout=5)
        self.db.execute('PRAGMA synchronous=FULL')
        body = receipt_body(receipt)
        with self.db:
            self.db.execute('CREATE TABLE IF NOT EXISTS publication (id INTEGER PRIMARY KEY CHECK(id=1), state TEXT, body TEXT, comment INTEGER)')
            self.db.execute("INSERT OR IGNORE INTO publication VALUES (1,'READY',?,NULL)", (body,))
        require(self.row()[1] == body, 'RECEIPT_CONFLICT')

    def row(self):
        return self.db.execute('SELECT state,body,comment FROM publication WHERE id=1').fetchone()

    def move(self, old, new, comment=None):
        with self.db:
            n = self.db.execute('UPDATE publication SET state=?,comment=? WHERE id=1 AND state=?', (new,comment,old)).rowcount
            require(n == 1, 'JOURNAL_CONFLICT')

    def close(self):
        self.db.close()


def publish(journal, lookup, post):
    """Injected callbacks must verify exact target/owner and complete lookup; no network in this module."""
    state, body, comment = journal.row()
    require(state in ('READY','POSTING','PUBLISHED'), 'JOURNAL_STATE')
    existing = lookup(body)
    if existing is not None:
        require(type(existing) is int and existing > 0, 'COMMENT_ID')
        if state == 'PUBLISHED':
            require(existing == comment, 'COMMENT_DRIFT')
        else:
            journal.move(state,'PUBLISHED',existing)
        return existing
    require(state == 'READY', 'PUBLICATION_UNCERTAIN_NO_REPLAY')
    journal.move('READY','POSTING')
    posted = post(body)
    require(type(posted) is int and posted > 0 and lookup(body) == posted, 'PUBLICATION_UNCERTAIN_NO_REPLAY')
    journal.move('POSTING','PUBLISHED',posted)
    return posted
