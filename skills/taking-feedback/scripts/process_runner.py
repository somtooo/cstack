"""Own a test process group until it is stopped; callers may then restore source."""
import os
import signal
import subprocess


def execute_command(command, timeout, *, shell=False, cwd=None):
    proc = subprocess.Popen(command, shell=shell, cwd=cwd,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            start_new_session=True)
    try:
        output, _ = proc.communicate(timeout=timeout)
        return proc.returncode, output
    finally:
        # This also runs on SIGINT/SIGTERM handlers raising SystemExit. Stop
        # children before either mutation caller restores its source file.
        # Detached services/sessions are outside this process group's scope.
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.communicate()
