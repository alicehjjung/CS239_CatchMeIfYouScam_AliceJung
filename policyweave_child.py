"""Launch one ported server inside the SDK's recording contexts."""
import runpy
import signal
import sys
from pathlib import Path

from policyweave.core.artifacts import save
from policyweave.enforcement import capture_trajectories, record_execution


def main():
    output, script, *args = sys.argv[1:]
    output = Path(output)
    script = Path(script).resolve()
    sys.argv = [str(script), *args]
    # Match direct Python script execution while keeping the app root importable.
    sys.path[:0] = [str(script.parent), str(Path.cwd())]

    # Uvicorn replays SIGTERM after graceful shutdown. Let Python finish exporting.
    def finish_recording(_signum, _frame):
        pass

    signal.signal(signal.SIGTERM, finish_recording)
    with capture_trajectories() as recordings, record_execution(script.stem) as trace:
        trace.participant(script.stem, kind='runtime')
        try:
            runpy.run_path(str(script), run_name='__main__')
        finally:
            trace.export(output)
            for index, recorder in enumerate(recordings, 1):
                save(output / f'gate-{index}.json', recorder.export())


if __name__ == '__main__':
    main()
