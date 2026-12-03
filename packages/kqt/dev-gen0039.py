#!/usr/bin/env python3
"""Generate packages/kqt/patches/0039-qdbusmessage-sanitize-error-name.patch.

kqt 4.8.7-6 (patch 0037) made KQDBusMessagePrivate::toDBusMessage() reject an
invalid D-Bus error name (validate it even when parametersValidated is set), so
libdbus' dbus_message_set_error_name() no longer aborts the process with

    dbus[<pid>]: arguments to dbus_message_set_error_name() were incorrect

Rejecting is only half a fix, though: toDBusMessage() returns 0 and
QDBusConnectionPrivate::send() warns

    QDBusConnection: error: could not send error message to service "": Invalid error name: ...

so the D-Bus caller never receives a reply and waits for its full timeout
(default 25s) instead.  This patch sanitizes the name to a well-known valid one
instead of dropping the reply, which is also what upstream QtDBus assumes for
its built-in names.

Run inside kuaturity-dev:
    python3 dev-gen0039.py            # writes the patch file next to this script
"""
from __future__ import annotations

import difflib
from pathlib import Path

REL = "src/dbus/qdbusmessage.cpp"
PATCH = Path(__file__).with_name("patches") / \
    "0039-qdbusmessage-sanitize-error-name.patch"

OLD = '''    case DBUS_MESSAGE_TYPE_ERROR:
        // error name can't be empty.  Kuaternion (kqt): the validation must run
        // even when parametersValidated is set - QDBusMessage::createErrorReply()
        // presets that flag because the built-in KQDBusError names are assumed
        // valid, and libdbus aborts the process (assertion in
        // dbus_message_set_error_name) when it is handed anything else.
        if (!KQDBusUtil::checkErrorName(d_ptr->name, KQDBusUtil::EmptyNotAllowed, error))
            return 0;

        msg = q_dbus_message_new(DBUS_MESSAGE_TYPE_ERROR);
        q_dbus_message_set_error_name(msg, d_ptr->name.toUtf8());
        if (!d_ptr->localMessage) {
            q_dbus_message_set_destination(msg, q_dbus_message_get_sender(d_ptr->reply));
            q_dbus_message_set_reply_serial(msg, q_dbus_message_get_serial(d_ptr->reply));
        }
        break;
'''

NEW = '''    case DBUS_MESSAGE_TYPE_ERROR:
    {   // braced block: C++ forbids jumping over the KQString initialisation
        // below into another case label
        // The error name can't be empty.  Kuaturity (kqt, patch 0039): an
        // *invalid* name must never reach q_dbus_message_set_error_name() -
        // libdbus aborts the whole process there ("arguments to
        // dbus_message_set_error_name() were incorrect").  Patch 0037 used to
        // reject such messages outright (return 0), but a rejected message can
        // never be sent: the D-Bus caller waits for a reply that never
        // arrives (default timeout 25s) and only gets the kqWarning.  So the
        // name is sanitized to a well-known valid one and the error reply is
        // delivered with that name instead.
        // The check runs even when parametersValidated is set, because
        // QDBusMessage::createErrorReply() presets that flag.
        KQString errorName = d_ptr->name;
        if (!KQDBusUtil::isValidErrorName(errorName))
            errorName = KQLatin1String("org.freedesktop.DBus.Error.Failed");

        msg = q_dbus_message_new(DBUS_MESSAGE_TYPE_ERROR);
        q_dbus_message_set_error_name(msg, errorName.toUtf8());
        if (!d_ptr->localMessage) {
            q_dbus_message_set_destination(msg, q_dbus_message_get_sender(d_ptr->reply));
            q_dbus_message_set_reply_serial(msg, q_dbus_message_get_serial(d_ptr->reply));
        }
        break;
    }
'''


def main() -> None:
    src = Path(__file__).with_name("src") / \
        "qt-everywhere-opensource-src-4.8.7" / REL
    text = src.read_text()
    if text.count(OLD) != 1:
        if text.count(NEW) == 1:
            print(f"{src}: already contains the 0039 change; "
                  f"the patch file was generated when the tree was still "
                  f"pre-0039. Regenerate it from a freshly extracted tree if "
                  f"the patch file must be rebuilt.")
            return
        raise SystemExit(
            f"{src}: expected exactly one ERROR branch to replace, "
            f"found {text.count(OLD)}")
    patched = text.replace(OLD, NEW, 1)

    diff = difflib.unified_diff(
        text.splitlines(keepends=True), patched.splitlines(keepends=True),
        fromfile="a/" + REL, tofile="b/" + REL, n=3)
    body = "".join(diff)
    if not body:
        raise SystemExit("no diff produced")
    PATCH.parent.mkdir(parents=True, exist_ok=True)
    PATCH.write_text(body)
    print(f"wrote {PATCH} ({len(body.splitlines())} lines)")


if __name__ == "__main__":
    main()