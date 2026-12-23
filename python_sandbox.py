import json
import subprocess
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / 'private/python-runtime'
SLOTS = threading.BoundedSemaphore(2)
WAITING = threading.BoundedSemaphore(4)


def take_slot():
    if SLOTS.acquire(blocking=False):
        return True
    if not WAITING.acquire(blocking=False):
        return False
    try:
        # Keep the original concurrency cap. Absorb short bursts without
        # running another compiler or exceeding the editor's request timeout.
        return SLOTS.acquire(timeout=1.25)
    finally:
        WAITING.release()


def evaluate(code, stdin, rule):
    if not take_slot():
        raise RuntimeError('Проверка занята. Повторите через несколько секунд.')
    command = [
        '/usr/bin/bwrap', '--unshare-all', '--unshare-user', '--disable-userns', '--die-with-parent',
        '--clearenv', '--setenv', 'PATH', '/usr/bin', '--setenv', 'HOME', '/tmp',
        '--setenv', 'MPLCONFIGDIR', '/tmp', '--setenv', 'MPLBACKEND', 'Agg',
        '--setenv', 'OPENBLAS_NUM_THREADS', '1', '--setenv', 'OMP_NUM_THREADS', '1',
        '--ro-bind', '/usr/share/zoneinfo', '/usr/share/zoneinfo',
        '--ro-bind', '/usr/lib', '/usr/lib', '--symlink', 'usr/lib', '/lib',
        '--symlink', 'usr/lib64', '/lib64', '--ro-bind', '/usr/lib64', '/usr/lib64',
        '--ro-bind', '/usr/bin/python3.14', '/usr/bin/python3.14',
        '--ro-bind', str(RUNTIME / 'check-deps'), '/deps',
        '--ro-bind', str(RUNTIME / 'code_check_engine.py'), '/engine.py',
        '--dev', '/dev', '--size', str(16 * 1024 * 1024), '--tmpfs', '/tmp',
        '--chdir', '/tmp', '/usr/bin/python3.14', '-I', '-B', '-c', _WORKER,
    ]
    try:
        try:
            with tempfile.TemporaryFile() as output:
                result = subprocess.run(
                    command, input=json.dumps([code, stdin, rule]), text=True,
                    stdout=output, stderr=subprocess.DEVNULL,
                    timeout=20, check=False,
                )
                output.seek(0)
                data = output.read(8 * 1024**2)

        except subprocess.TimeoutExpired:
            return dict(phase='code', passed=False, error='Превышено время выполнения.')
        try:
            if result.returncode:
                raise ValueError()
            value = json.loads(data)
            if value.get('phase') not in ('code', 'checked', 'check'):
                raise ValueError()
            return value
        except (ValueError, AttributeError):
            raise RuntimeError('Компилятор не вернул результат. Попытка не засчитана.') from None
    finally:
        SLOTS.release()


_WORKER = """
import ctypes, errno, io, json, os, resource, sys
resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
resource.setrlimit(resource.RLIMIT_AS, (768 * 1024**2, 768 * 1024**2))
resource.setrlimit(resource.RLIMIT_NPROC, (256, 256))
resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024**2, 8 * 1024**2))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
# Allow native library threads while preventing programs from spawning processes.
seccomp = ctypes.CDLL('libseccomp.so.2')
seccomp.seccomp_init.argtypes = [ctypes.c_uint32]
seccomp.seccomp_init.restype = ctypes.c_void_p
seccomp.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
seccomp.seccomp_load.argtypes = [ctypes.c_void_p]
seccomp.seccomp_release.argtypes = [ctypes.c_void_p]
class Compare(ctypes.Structure):
    _fields_ = [('arg', ctypes.c_uint), ('op', ctypes.c_int),
                ('mask', ctypes.c_uint64), ('value', ctypes.c_uint64)]
seccomp.seccomp_rule_add_array.argtypes = [
    ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint, ctypes.POINTER(Compare)]
context = seccomp.seccomp_init(0x7fff0000)
if not context:
    raise RuntimeError('seccomp initialization failed')
for syscall, error in ((b'fork', errno.EPERM), (b'vfork', errno.EPERM),
                       (b'clone3', errno.ENOSYS)):
    number = seccomp.seccomp_syscall_resolve_name(syscall)
    if number >= 0 and seccomp.seccomp_rule_add_array(context, 0x50000 | error, number, 0, None):
        raise RuntimeError('seccomp rule failed')
compare = Compare(0, 7, 0x10000, 0)
clone = seccomp.seccomp_syscall_resolve_name(b'clone')
if clone < 0 or seccomp.seccomp_rule_add_array(
        context, 0x50000 | errno.EPERM, clone, 1, ctypes.byref(compare)):
    raise RuntimeError('seccomp clone rule failed')
if seccomp.seccomp_load(context):
    raise RuntimeError('seccomp load failed')
seccomp.seccomp_release(context)
code, stdin, rule = json.load(sys.stdin)
sys.stdin = io.StringIO(stdin)
output = os.dup(1)
with open('/tmp/process-output', 'wb') as sink:
    os.dup2(sink.fileno(), 1)
    os.dup2(sink.fileno(), 2)
sys.path.insert(0, '/deps')
ns = {}
with open('/engine.py') as source:
    exec(compile(source.read(), '/engine.py', 'exec'), ns)
value = ns['evaluate_code'](code, rule if rule is not None else '')
with os.fdopen(output, 'w') as stream:
    stream.write(value)
"""

