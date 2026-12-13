#!/usr/bin/env python3
"""Deterministic scratch-tree modifications for the polkit-qt-1 0.103.0 build.

Run INSIDE the kuaternity-dev container.  Baseline is a pristine tarball
extract + scripts/rename_kqt.py (which already renames Qt4 -> KQt4 in
CMake and Qt class names in C++); this script adds only the Kuaternity
compatibility changes that become packages/polkit-qt-1/patches/*.patch.
"""
from pathlib import Path
import re

ROOT = Path("/tmp/polkit-qt-1-work/polkit-qt-1-v0.103.0")


def edit(rel, old, new, count=1):
    p = ROOT / rel
    s = p.read_text()
    n = s.count(old)
    if n < count:
        raise SystemExit(f"MISSING in {rel}: {old[:90]!r} (found {n}, want {count})")
    p.write_text(s.replace(old, new, count if count else -1))


def rewrite(rel, fn):
    p = ROOT / rel
    s = p.read_text()
    s2 = fn(s)
    if s2 != s:
        p.write_text(s2)


# ---- CMake 4.x minimum-version hygiene ------------------------------------
for p in sorted(ROOT.rglob("CMakeLists.txt")) + sorted(ROOT.rglob("*.cmake")):
    rewrite(str(p.relative_to(ROOT)),
            lambda s: re.sub(r"cmake_minimum_required\s*\(\s*VERSION\s+(?:2\.[0-9]+(?:\.[0-9]+)?)(?:\s+FATAL_ERROR)?\s*\)",
                             "cmake_minimum_required(VERSION 3.10)", s))


# ---- include(${KQT_USE_FILE}) -> no-op ------------------------------------
# rename_kqt.py already rewrote include (${QT_USE_FILE}) to
# include (${KQT_USE_FILE}).  FindKQt4.cmake sets KQT_USE_FILE to
# ${CMAKE_ROOT}/Modules/UseQt4.cmake, which does not exist for Kqt.
# All include directories and definitions are set explicitly below the
# include() call, so it is safe to drop.
edit("CMakeLists.txt",
     "include (${KQT_USE_FILE})\n",
     "# Kuaternity: no KQT_USE_FILE for isolated Kqt; include dirs are set explicitly below.\n")

# ---- ${KQT_QTXML_INCLUDE_DIR} -> KQt include path --------------------------
# rename_kqt.py already rewrote ${QT_QTXML_INCLUDE_DIR} to
# ${KQT_QTXML_INCLUDE_DIR}.  FindKQt4.cmake does not set this variable, so
# point it at the installed KQtXml headers instead.
edit("CMakeLists.txt",
     "${KQT_QTXML_INCLUDE_DIR}",
     "${KQT_INSTALL_HEADERS}/KQtXml")

# ---- add KQtCore include path ----------------------------------------------
# polkit-qt-1's include_directories() does not include ${KQT_INSTALL_HEADERS}
# or ${KQT_INSTALL_HEADERS}/KQtCore, so <KQtCore/KQGlobal> etc. are not found.
# Add them alongside the existing KQtXml path.
edit("CMakeLists.txt",
     "${KQT_INSTALL_HEADERS}/KQtXml\n",
     "${KQT_INSTALL_HEADERS}/KQtXml\n"
     "    ${KQT_INSTALL_HEADERS}\n"
     "    ${KQT_INSTALL_HEADERS}/KQtCore\n")

# ---- Fix GObject reference counting along the agent callback path ----------
# libpolkit-agent-1 (polkit 124+) hands `details`, the elements of
# `identities` and `cancellable` to
# PolkitAgentListener::initiate_authentication as BORROWED references and
# g_object_unref()s them itself once the vfunc returns.  polkit-qt-1 0.103.0's
# Details wrapper stored the borrowed PolkitDetails* without taking a
# reference, while its KQSharedData destructor calls g_object_unref().  The
# temporary stack wrapper created in listeneradapter.cpp therefore freed
# polkit's own object and libpolkit-agent-1 crashed in g_object_unref() right
# after the handler returned:
#
#   Thread 1 "polkit-kde-auth" received signal SIGSEGV
#   #0 g_type_check_instance_is_fundamentally_a ()
#   #1 g_object_unref ()
#   #2 ??? () at /usr/lib/libpolkit-agent-1.so.0
#
# Subject has the same borrowed/unref mismatch.  Take a reference in both
# pointer constructors (and guard every unref), mirroring polkit-qt-1 0.112+.

# Details: initialise the pointer, take a reference, guard every unref.
edit("core/polkitqt1-details.cpp",
     "    Data() {}\n"
     "    Data(const Data &other)\n"
     "        : KQSharedData(other)\n"
     "        , polkitDetails(other.polkitDetails)\n"
     "    {\n"
     "        g_object_ref(polkitDetails);\n"
     "    }\n"
     "    ~Data()\n"
     "    {\n"
     "        g_object_unref(polkitDetails);\n"
     "    }\n",
     "    Data() : polkitDetails(0) {}\n"
     "    Data(const Data &other)\n"
     "        : KQSharedData(other)\n"
     "        , polkitDetails(other.polkitDetails)\n"
     "    {\n"
     "        if (polkitDetails) {\n"
     "            g_object_ref(polkitDetails);\n"
     "        }\n"
     "    }\n"
     "    ~Data()\n"
     "    {\n"
     "        if (polkitDetails) {\n"
     "            g_object_unref(polkitDetails);\n"
     "        }\n"
     "    }\n")

edit("core/polkitqt1-details.cpp",
     "Details::Details(PolkitDetails *pkDetails)\n"
     "        : d(new Data)\n"
     "{\n"
     "    g_type_init();\n"
     "    d->polkitDetails = pkDetails;\n"
     "}\n",
     "Details::Details(PolkitDetails *pkDetails)\n"
     "        : d(new Data)\n"
     "{\n"
     "    g_type_init();\n"
     "    d->polkitDetails = pkDetails;\n"
     "    // PolkitDetails is borrowed from libpolkit-agent-1 (it unrefs it\n"
     "    // itself after initiate_authentication returns): own a reference.\n"
     "    if (d->polkitDetails) {\n"
     "        g_object_ref(d->polkitDetails);\n"
     "    }\n"
     "}\n")

# Guard the raw polkit_details_*() accessors against a NULL details object so
# a null-backed wrapper can never trip a GLib critical inside the agent.
edit("core/polkitqt1-details.cpp",
     "KQString Details::lookup(const KQString &key) const\n"
     "{\n"
     "    const gchar *result = polkit_details_lookup(d->polkitDetails, key.toUtf8().data());\n",
     "KQString Details::lookup(const KQString &key) const\n"
     "{\n"
     "    if (!d->polkitDetails) {\n"
     "        return KQString();\n"
     "    }\n"
     "    const gchar *result = polkit_details_lookup(d->polkitDetails, key.toUtf8().data());\n")

edit("core/polkitqt1-details.cpp",
     "void Details::insert(const KQString &key, const KQString &value)\n"
     "{\n"
     "    polkit_details_insert(d->polkitDetails, key.toUtf8().data(), value.toUtf8().data());\n"
     "}\n",
     "void Details::insert(const KQString &key, const KQString &value)\n"
     "{\n"
     "    if (!d->polkitDetails) {\n"
     "        return;\n"
     "    }\n"
     "    polkit_details_insert(d->polkitDetails, key.toUtf8().data(), value.toUtf8().data());\n"
     "}\n")

# Guard polkit_details_get_keys() against a NULL details object.
edit("core/polkitqt1-details.cpp",
     "KQStringList Details::keys() const\n"
     "{\n"
     "    gchar **result = polkit_details_get_keys(d->polkitDetails);\n"
     "    KQStringList list;\n"
     "    int len = g_strv_length(result);\n",
     "KQStringList Details::keys() const\n"
     "{\n"
     "    KQStringList list;\n"
     "    if (!d->polkitDetails) {\n"
     "        return list;\n"
     "    }\n"
     "    gchar **result = polkit_details_get_keys(d->polkitDetails);\n"
     "    if (!result) {\n"
     "        return list;\n"
     "    }\n"
     "    int len = g_strv_length(result);\n")

# Subject: same borrowed/unref mismatch.  PolkitSubject* comes either from
# polkit (borrowed, e.g. UnixProcessSubject(PolkitUnixProcess*)) or from a
# polkit_*_new() factory that returns its own reference - the constructor
# wraps a borrowed pointer (so it must ref), setSubject() adopts an owned one
# (so it must not ref but must release the previous one).  This matches
# polkit-qt-1 0.112+.
edit("core/polkitqt1-subject.cpp",
     "    Data(const Data& other)\n"
     "        : KQSharedData(other)\n"
     "        , subject(other.subject)\n"
     "    {\n"
     "        g_object_ref(subject);\n"
     "    }\n"
     "    ~Data()\n"
     "    {\n"
     "        g_object_unref(subject);\n"
     "    }\n",
     "    Data(const Data& other)\n"
     "        : KQSharedData(other)\n"
     "        , subject(other.subject)\n"
     "    {\n"
     "        if (subject) {\n"
     "            g_object_ref(subject);\n"
     "        }\n"
     "    }\n"
     "    ~Data()\n"
     "    {\n"
     "        if (subject) {\n"
     "            g_object_unref(subject);\n"
     "        }\n"
     "    }\n")

edit("core/polkitqt1-subject.cpp",
     "Subject::Subject(PolkitSubject *subject)\n"
     "        : d(new Data)\n"
     "{\n"
     "    g_type_init();\n"
     "    d->subject = subject;\n"
     "}\n",
     "Subject::Subject(PolkitSubject *subject)\n"
     "        : d(new Data)\n"
     "{\n"
     "    g_type_init();\n"
     "    d->subject = subject;\n"
     "    // Borrowed reference (see the class comment above); own one.\n"
     "    if (d->subject) {\n"
     "        g_object_ref(d->subject);\n"
     "    }\n"
     "}\n")

edit("core/polkitqt1-subject.cpp",
     "void Subject::setSubject(PolkitSubject *subject)\n"
     "{\n"
     "    d->subject = subject;\n"
     "}\n",
     "void Subject::setSubject(PolkitSubject *subject)\n"
     "{\n"
     "    if (d->subject == subject) {\n"
     "        return;\n"
     "    }\n"
     "    // Ownership of the new reference is transferred to the wrapper (the\n"
     "    // factory functions return a fresh object), so do not ref it here.\n"
     "    if (d->subject) {\n"
     "        g_object_unref(d->subject);\n"
     "    }\n"
     "    d->subject = subject;\n"
     "}\n")

# Session(PolkitAgentSession*): the pointer is borrowed, ref it like the
# identity/cookie constructor's freshly created session.
edit("agent/polkitqt1-agent-session.cpp",
     "    d->polkitAgentSession = pkAgentSession;\n"
     "    g_signal_connect(G_OBJECT(d->polkitAgentSession), \"completed\", G_CALLBACK(Private::completed), this);\n",
     "    d->polkitAgentSession = pkAgentSession;\n"
     "    // Borrowed reference; own one so the destructor can unref it.\n"
     "    if (d->polkitAgentSession) {\n"
     "        g_object_ref(d->polkitAgentSession);\n"
     "    }\n"
     "    g_signal_connect(G_OBJECT(d->polkitAgentSession), \"completed\", G_CALLBACK(Private::completed), this);\n")

# TemporaryAuthorization's constructor consumes (unrefs) the
# PolkitTemporaryAuthorization* it is given, but the two authority
# enumeration loops unref it a second time -> double free.  The constructor
# owns the reference; drop the callers' unref (upstream 0.112+ layout).
edit("core/polkitqt1-authority.cpp",
     "        result.append(TemporaryAuthorization((PolkitTemporaryAuthorization *) glist2->data));\n"
     "        g_object_unref(glist2->data);\n",
     "        result.append(TemporaryAuthorization((PolkitTemporaryAuthorization *) glist2->data));\n"
     "        // TemporaryAuthorization's constructor consumes the reference.\n")

edit("core/polkitqt1-authority.cpp",
     "        res.append(TemporaryAuthorization((PolkitTemporaryAuthorization *) glist2->data));\n"
     "        g_object_unref(glist2->data);\n",
     "        res.append(TemporaryAuthorization((PolkitTemporaryAuthorization *) glist2->data));\n"
     "        // TemporaryAuthorization's constructor consumes the reference.\n")

# Session::Private's raw members were never initialised; the
# Session(PolkitAgentSession*) constructor does not touch d->result, so
# result() returned an uninitialised pointer (and the destructor's null check
# on polkitAgentSession was meaningless).  Zero-initialise both.
edit("agent/polkitqt1-agent-session.cpp",
     "class Session::Private\n"
     "{\n"
     "public:\n"
     "    Private() {}\n"
     "    ~Private();\n",
     "class Session::Private\n"
     "{\n"
     "public:\n"
     "    Private() : result(0), polkitAgentSession(0) {}\n"
     "    ~Private();\n")

# AsyncResult owns the GSimpleAsyncResult reference created by
# g_simple_async_result_new() in polkitqtlistener.cpp: its destructor and
# setCompleted() release it exactly once.  Adding another g_object_ref() here
# (the 0.103.0-2 attempt) simply leaked one reference per authentication and
# did not address the crash, which was Details, above.  Keep upstream's
# single-owner form.
#
# polkitqtlistener.cpp: attach the cancellation handler to the borrowed
# GCancellable *before* the adapter runs.  g_cancellable_connect() stores the
# handler on the cancellable object itself (no extra reference is needed,
# unlike a raw g_signal_connect() on a borrowed object) and invokes it at most
# once.  libpolkit-agent-1 drops its cancellable reference as soon as the
# vfunc returns, so connecting afterwards was also a latent use-after-free.
edit("agent/polkitqtlistener.cpp",
     "    // The result of asynchronous method will be created here and it will be pushed to the listener.\n"
     "    GSimpleAsyncResult *result = g_simple_async_result_new((GObject *) listener, callback, user_data, agent_listener);\n"
     "    kqDebug() << \"GSimpleAsyncResult:\" << result;\n"
     "\n"
     "    ListenerAdapter::instance()->polkit_qt_listener_initiate_authentication(agent_listener,\n"
     "            action_id,\n"
     "            message,\n"
     "            icon_name,\n"
     "            details,\n"
     "            cookie,\n"
     "            identities,\n"
     "            cancellable,\n"
     "            result);\n"
     "\n"
     "    if (cancellable != NULL) {\n"
     "        g_signal_connect(cancellable,\n"
     "                         \"cancelled\",\n"
     "                         G_CALLBACK(cancelled_cb),\n"
     "                         agent_listener);\n"
     "    }\n"
     "\n"
     "}\n",
     "    // Connect to the borrowed GCancellable before the adapter runs: the\n"
     "    // agent may complete synchronously, and libpolkit-agent-1 releases its\n"
     "    // own reference to the cancellable as soon as this function returns.\n"
     "    if (cancellable != NULL) {\n"
     "        g_cancellable_connect(cancellable,\n"
     "                              G_CALLBACK(cancelled_cb),\n"
     "                              agent_listener,\n"
     "                              NULL);\n"
     "    }\n"
     "\n"
     "    // The result of asynchronous method will be created here and it will be pushed to the listener.\n"
     "    GSimpleAsyncResult *result = g_simple_async_result_new((GObject *) listener, callback, user_data, agent_listener);\n"
     "    kqDebug() << \"GSimpleAsyncResult:\" << result;\n"
     "\n"
     "    ListenerAdapter::instance()->polkit_qt_listener_initiate_authentication(agent_listener,\n"
     "            action_id,\n"
     "            message,\n"
     "            icon_name,\n"
     "            details,\n"
     "            cookie,\n"
     "            identities,\n"
     "            cancellable,\n"
     "            result);\n"
     "\n"
     "}\n")

from pathlib import Path as _P
import shutil as _shutil
src = _P("/opt/kuaternity/share/apps/cmake/modules/FindKQt4.cmake")
dst = ROOT / "cmake/modules" / "FindKQt4.cmake"
dst.parent.mkdir(parents=True, exist_ok=True)
_shutil.copy2(src, dst)
print("  copied FindKQt4.cmake into cmake/modules/")

print("polkit-qt-1 scratch modifications applied")
