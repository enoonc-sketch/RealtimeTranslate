"""单实例守卫：Linux 上用 fcntl 锁文件；Windows 互斥体 + 窗口轮询/进程兜底；失败时 fail-open。"""
import ctypes
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import single_instance as si

res = []


def ok(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    res.append(bool(cond))


# 默认互斥体名必须与 desktop_translator.MUTEX_NAME、installer.iss AppMutex 一致
ok("default mutex name is RealtimeTranslate_SingleInstance",
   si.DEFAULT_MUTEX_NAME == "RealtimeTranslate_SingleInstance")
ok("SingleInstance() default name matches",
   si.SingleInstance().name == "RealtimeTranslate_SingleInstance")
ok("default lock path is realtimetranslate.lock in tempdir",
   os.path.basename(si.SingleInstance().lock_path) == "realtimetranslate.lock")

with tempfile.TemporaryDirectory() as tmp:
    lock = os.path.join(tmp, "test.lock")

    first = si.SingleInstance(lock_path=lock)
    ok("first acquire() is True", first.acquire() is True)

    second = si.SingleInstance(lock_path=lock)
    ok("second acquire() on same lock path is False", second.acquire() is False)

    first.release()
    third = si.SingleInstance(lock_path=lock)
    ok("after first release(), third acquire() is True", third.acquire() is True)
    third.release()

    # release() 重复调用不抛错
    try:
        third.release()
        ok("release() twice does not raise", True)
    except Exception:
        ok("release() twice does not raise", False)

    # 锁目录不存在：fail-open，照常启动
    bogus = si.SingleInstance(lock_path=os.path.join(tmp, "no-such-dir", "x.lock"))
    ok("bogus lock dir still returns True (fail-open)", bogus.acquire() is True)
    bogus.release()

    # 不同锁路径互不干扰
    a = si.SingleInstance(lock_path=os.path.join(tmp, "a.lock"))
    b = si.SingleInstance(lock_path=os.path.join(tmp, "b.lock"))
    ok("different lock paths both acquire", a.acquire() is True and b.acquire() is True)
    a.release()
    b.release()

    # ensure_single_instance：取到返回实例，已有返回 None，释放后又能取到
    one = si.ensure_single_instance(lock_path=os.path.join(tmp, "ens.lock"))
    ok("ensure_single_instance() returns instance when free", one is not None)
    two = si.ensure_single_instance(lock_path=os.path.join(tmp, "ens.lock"))
    ok("ensure_single_instance() returns None when held", two is None)
    if one is not None:
        one.release()
    three = si.ensure_single_instance(lock_path=os.path.join(tmp, "ens.lock"))
    ok("ensure_single_instance() works again after release", three is not None)
    if three is not None:
        three.release()

# ensure_single_instance 构造期出错也要 fail-open：_default_lock_path()
# 抛错（如临时目录不可用）时不能让 main() 崩掉
_orig_lock_path = si._default_lock_path
try:
    si._default_lock_path = lambda: (_ for _ in ()).throw(RuntimeError("no tempdir"))
    try:
        broken = si.ensure_single_instance()
        ok("ensure_single_instance() with broken tempdir does not raise", broken is not None)
        ok("fail-open instance reports acquired", bool(getattr(broken, "acquired", False)))
        if broken is not None and hasattr(broken, "release"):
            broken.release()
    except Exception as e:
        print("  got %s: %s" % (type(e).__name__, e))
        ok("ensure_single_instance() with broken tempdir does not raise", False)
        ok("fail-open instance reports acquired", False)
finally:
    si._default_lock_path = _orig_lock_path

# bring_existing_to_front：Linux 上返回 False，不抛错
try:
    ok("bring_existing_to_front() on Linux returns False",
       si.bring_existing_to_front() is False)
except Exception as e:
    print("  got %s: %s" % (type(e).__name__, e))
    ok("bring_existing_to_front() on Linux returns False", False)


# ---- Windows 路径回归测试（通过桩模拟，Linux 沙箱可直接跑） ----
class _FakeFn:
    def __init__(self, fn):
        self._fn = fn
        self.argtypes = None
        self.restype = None

    def __call__(self, *args):
        return self._fn(*args)


class _FakeKernel32:
    def __init__(self, mutex_state):
        self._state = mutex_state
        self.closed = []
        self.CreateMutexW = _FakeFn(self._create_mutex)
        self.CloseHandle = _FakeFn(self._close_handle)

    def _create_mutex(self, _sa, _init, name):
        if name in self._state["held"]:
            self._state["last_error"] = si.ERROR_ALREADY_EXISTS
            return 9001
        self._state["held"].add(name)
        self._state["last_error"] = 0
        return 1001

    def _close_handle(self, handle):
        self.closed.append(handle)
        return True


_orig_platform = sys.platform
_orig_windll = getattr(ctypes, "WinDLL", None)
_orig_last_err = getattr(ctypes, "get_last_error", None)
_orig_find_win = si._find_existing_window
_orig_bring = si.bring_existing_to_front
_orig_has_proc = si._has_other_own_process
_orig_retries = si._WAIT_WINDOW_RETRIES
_orig_interval = si._WAIT_WINDOW_INTERVAL

try:
    mutex_state = {"held": set(), "last_error": 0}
    fake_k32 = _FakeKernel32(mutex_state)
    sys.platform = "win32"
    ctypes.WinDLL = lambda name, use_last_error=False: fake_k32
    ctypes.get_last_error = lambda: mutex_state["last_error"]
    si._WAIT_WINDOW_RETRIES = 4
    si._WAIT_WINDOW_INTERVAL = 0.01

    # 1) 竞态：第一实例占住互斥体，主窗口延迟 2 次轮询后才建出 → 第二实例返回 False 并唤起
    mutex_state["held"].add(si.DEFAULT_MUTEX_NAME)
    find_calls = {"n": 0}
    brought = {"n": 0}

    def _delayed_window():
        find_calls["n"] += 1
        return 0x1234 if find_calls["n"] >= 3 else None

    si._find_existing_window = _delayed_window
    si.bring_existing_to_front = lambda: (brought.__setitem__("n", brought["n"] + 1), True)[1]
    si._has_other_own_process = lambda: False

    w_race = si.SingleInstance()
    ok("win32 race: delayed window still blocks second instance",
       w_race.acquire() is False and find_calls["n"] == 3 and brought["n"] == 1)

    # 2) 互斥体存在、轮询超时无窗口，但存在 RealtimeTranslate.exe 进程 → 返回 False（不开第二实例）
    find_calls["n"] = 0
    brought["n"] = 0
    si._find_existing_window = lambda: (find_calls.__setitem__("n", find_calls["n"] + 1), None)[1]
    si._has_other_own_process = lambda: True

    w_proc = si.SingleInstance()
    ok("win32 process fallback: blocks second instance when exe process alive",
       w_proc.acquire() is False and find_calls["n"] == si._WAIT_WINDOW_RETRIES and brought["n"] == 0)

    # 3) 互斥体存在、无窗口且无对应进程 → fail-open 返回 True
    find_calls["n"] = 0
    si._has_other_own_process = lambda: False

    w_stale = si.SingleInstance()
    ok("win32 stale mutex: fail-open returns True when no window and no process",
       w_stale.acquire() is True and find_calls["n"] == si._WAIT_WINDOW_RETRIES)
finally:
    sys.platform = _orig_platform
    if _orig_windll is None:
        if hasattr(ctypes, "WinDLL"):
            delattr(ctypes, "WinDLL")
    else:
        ctypes.WinDLL = _orig_windll
    if _orig_last_err is None:
        if hasattr(ctypes, "get_last_error"):
            delattr(ctypes, "get_last_error")
    else:
        ctypes.get_last_error = _orig_last_err
    si._find_existing_window = _orig_find_win
    si.bring_existing_to_front = _orig_bring
    si._has_other_own_process = _orig_has_proc
    si._WAIT_WINDOW_RETRIES = _orig_retries
    si._WAIT_WINDOW_INTERVAL = _orig_interval

print("ALL OK" if all(res) else "FAILED")
sys.exit(0 if all(res) else 1)
