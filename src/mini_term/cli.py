import os
import pty
import select
import signal
import sys
import termios
import tty
import fcntl
import struct

def _set_pty_size(fd):
    """Sync PTY window size with current terminal size."""
    try:
        rows, cols = os.get_terminal_size(0)
        size = struct.pack("HHHH", rows, cols, 0, 0)
        fcntl.ioctl(fd, termios.TIOCSWINSZ, size)
    except OSError:
        pass

def main():
    shell = os.environ.get("SHELL", "/bin/bash")

    pid, master_fd = pty.fork()

    if pid == 0:
        # Child process: run shell
        os.execvp(shell, [shell])

    # Parent process: relay stdin/stdout between user terminal and PTY
    old_tty = termios.tcgetattr(sys.stdin.fileno())
    tty.setraw(sys.stdin.fileno())

    def on_winch(signum, frame):
        _set_pty_size(master_fd)

    signal.signal(signal.SIGWINCH, on_winch)
    _set_pty_size(master_fd)

    try:
        while True:
            r, _, _ = select.select([sys.stdin.fileno(), master_fd], [])
            if sys.stdin.fileno() in r:
                data = os.read(sys.stdin.fileno(), 1024)
                if not data:
                    break
                os.write(master_fd, data)
            if master_fd in r:
                data = os.read(master_fd, 1024)
                if not data:
                    break
                os.write(sys.stdout.fileno(), data)
    except KeyboardInterrupt:
        pass
    finally:
        termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, old_tty)
        try:
            os.close(master_fd)
        except OSError:
            pass
