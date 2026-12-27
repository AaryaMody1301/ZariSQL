"""Linux child bootstrap. No fixtures, harness imports, or expected answers."""

import ctypes
import errno
import json
import sys
from importlib import import_module
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path


def restrict_syscalls():
    """Default deny, including files, sockets, subprocesses and other processes."""
    lib = ctypes.CDLL("libseccomp.so.2")
    lib.seccomp_init.restype = ctypes.c_void_p
    deny = 0x00050000 | errno.EPERM  # SCMP_ACT_ERRNO
    allow = 0x7FFF0000  # SCMP_ACT_ALLOW
    ctx = ctypes.c_void_p(lib.seccomp_init(deny))
    if not ctx:
        raise RuntimeError("cannot initialize libseccomp")
    calls = (
        "read write close lseek fstat brk mmap munmap mremap madvise mprotect "
        "futex clock_gettime rt_sigaction rt_sigprocmask rt_sigreturn exit exit_group"
    )
    for name in calls.split():
        number = lib.seccomp_syscall_resolve_name(name.encode("ascii"))
        if number < 0 or lib.seccomp_rule_add(ctx, allow, number, 0):
            raise RuntimeError(f"cannot set syscall rule for {name}")
    if lib.seccomp_load(ctx):
        raise RuntimeError("seccomp unavailable, refusing unrestricted run")
    lib.seccomp_release(ctx)


class StagedSource(SourceFileLoader):
    """Read a fixed dependency now and import it after locking down the child."""

    def __init__(self, stem):
        path = Path("zarisql") / f"{stem}.py"
        super().__init__(f"zarisql.{stem}", str(path))
        self.code = self.source_to_code(path.read_bytes(), path.name)
        self.module = module_from_spec(spec_from_loader(self.name, self))

    def get_code(self, fullname):
        return self.code


def run():
    # -I -S limits initial imports to Python's standard library. Add the
    # private staging directory, containing only Pillow and the reader.
    sys.path.append(".")
    import_module("calendar")
    import_module("PIL.PngImagePlugin")
    modules = [StagedSource(stem) for stem in ("contract", "pixels", "decode")]
    if Path("zarisql/weighted.py").is_file():
        modules.append(StagedSource("weighted"))
    restrict_syscalls()
    try:
        open("input.png", "rb").close()
    except PermissionError:
        pass
    else:
        raise RuntimeError("isolation probe failed")
    for loader in modules:
        sys.modules[loader.name] = loader.module
        loader.exec_module(loader.module)
    result = modules[-1].module.read_panel(sys.stdin.buffer)
    print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    run()
