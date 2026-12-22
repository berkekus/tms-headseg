"""One opt-in local sign-in per Workbench profile, backed by the OS credential store."""
from hashlib import sha256
import hmac
import json
from secrets import token_hex
import sys
import time

from workspace_store import Account

DAYS = 7


def native_vault():
    # Select only a native backend. Never fall back to a file-based password store.
    if sys.platform == "darwin":
        from keyring.backends.macOS import Keyring
        return Keyring()
    if sys.platform == "win32":
        from keyring.backends.Windows import WinVaultKeyring
        vault = WinVaultKeyring()
        vault.persist = "local machine"
        return vault
    raise OSError("No supported credential store")


def service(store):
    profile = sha256(str(store.path.resolve()).encode()).hexdigest()[:24]
    return "MRI Workbench session " + profile


def proof(token, row, expiry):
    fields = [row["id"], row["username"], row["role"], expiry, row["password_hash"].hex()]
    return hmac.digest(token.encode(), json.dumps(fields).encode(), "sha256").hex()


def forget(store):
    # Commit revocation before touching a vault that may be locked or unavailable.
    with store.connection() as db:
        removed = db.execute("DELETE FROM settings WHERE key='remembered_session'").rowcount
    if removed:
        try:
            native_vault().delete_password(service(store), "session")
        except Exception:
            pass  # Without the local verifier, the orphaned token cannot sign in.


def remember(store, account):
    forget(store)
    with store.connection() as db:
        store.require_account(db, account)
        row = db.execute("SELECT * FROM accounts WHERE id=?", (account.id,)).fetchone()
    expiry = int(time.time()) + DAYS * 86400
    token = token_hex(32)
    try:
        native_vault().set_password(service(store), "session", token)
    except Exception as error:
        raise OSError("The system credential store is unavailable.") from error
    record = json.dumps([account.id, expiry, proof(token, row, expiry)])
    with store.connection() as db:
        db.execute("INSERT OR REPLACE INTO settings VALUES ('remembered_session', ?)", (record,))


def restore(store):
    with store.connection() as db:
        saved = db.execute("SELECT value FROM settings WHERE key='remembered_session'").fetchone()
        if saved is None:
            return None
        try:
            user, expiry, verifier = json.loads(saved["value"])
            if not isinstance(user, str) or type(expiry) is not int or not isinstance(verifier, str):
                raise ValueError
        except (ValueError, TypeError, RecursionError):
            return None
        row = db.execute("SELECT * FROM accounts WHERE id=?", (user,)).fetchone()
    if not row or not 0 < expiry - time.time() <= DAYS * 86400:
        forget(store)
        return None
    try:
        token = native_vault().get_password(service(store), "session")
    except Exception:
        return None
    if not token or not hmac.compare_digest(verifier.encode(), proof(token, row, expiry).encode()):
        forget(store)
        return None
    return Account(row["id"], row["username"], row["role"])
