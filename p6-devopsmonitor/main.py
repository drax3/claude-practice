import time
import sys
from pathlib import Path
from agent.agent import analyse_logs
from memory.store import init_db, get_incidents

LOG_FILE     = Path("/data/logs/app.log")
WATCH_INTERVAL = 10    # seconds between checks
CHUNK_SIZE     = 50    # lines to feed the agent at once


def tail_log(filepath: Path, last_position: int) -> tuple[str, int]:
    """Read new lines added since last check.
    Returns new content and updated file position."""
    try:
        with open(filepath, "r") as f:
            f.seek(last_position)
            new_content  = f.read()
            new_position = f.tell()
        return new_content, new_position
    except Exception as e:
        return "", last_position


def run_watch_mode():
    """Continuously watch the log file and analyse new entries."""
    init_db()
    print("DevOps Monitoring Agent")
    print(f"Watching: {LOG_FILE}")
    print(f"Check interval: {WATCH_INTERVAL}s")
    print("Press Ctrl+C to stop.\n")
    print("─" * 50)

    if not LOG_FILE.exists():
        print(f"Log file not found: {LOG_FILE}")
        print("Create logs/app.log or mount a log file.")
        return

    last_position = 0

    # On startup — analyse the whole existing log
    print("[STARTUP] Analysing existing log file...")
    with open(LOG_FILE) as f:
        content = f.read()
        last_position = len(content.encode("utf-8"))

    if content.strip():
        print(f"[STARTUP] Found {len(content.splitlines())} lines")
        result = analyse_logs(content)
        print(f"\n[STARTUP ANALYSIS]\n{result}\n")
        print("─" * 50)
    else:
        print("[STARTUP] Log file is empty — watching for new entries...")

    # Watch loop — check for new lines every N seconds
    print(f"\n[WATCHING] Checking every {WATCH_INTERVAL} seconds...\n")
    while True:
        try:
            time.sleep(WATCH_INTERVAL)
            new_content, last_position = tail_log(LOG_FILE, last_position)

            if new_content.strip():
                lines = new_content.strip().split("\n")
                print(f"[NEW LINES] {len(lines)} new log entries detected")
                result = analyse_logs(new_content)
                print(f"[ANALYSIS DONE]\n{result}\n")
                print("─" * 50)
            else:
                print(f"[WATCHING] No new entries... "
                      f"({time.strftime('%H:%M:%S')})")

        except KeyboardInterrupt:
            print("\n\n[STOPPED] Monitoring agent stopped.")
            print("\nIncidents recorded this session:")
            for inc in get_incidents(limit=10):
                print(f"  [{inc['severity'].upper()}] "
                      f"{inc['description'][:60]} "
                      f"— {inc['timestamp'][:19]}")
            break
        except Exception as e:
            print(f"[ERROR] Watch loop error: {e}")
            time.sleep(5)


def run_interactive_mode():
    """Analyse a specific log snippet interactively."""
    init_db()
    print("DevOps Monitor — Interactive Mode")
    print("Paste log lines, type END on a new line when done.\n")

    while True:
        try:
            query = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if query.lower() in ("quit", "exit"):
            break

        if query.lower() == "incidents":
            incidents = get_incidents()
            if not incidents:
                print("No incidents recorded yet.")
            for inc in incidents:
                print(f"[{inc['severity'].upper()}] "
                      f"{inc['description']} — {inc['timestamp'][:19]}")
            continue

        # Collect multiline log input
        if query.lower() == "paste":
            print("Paste log lines (type END to finish):")
            lines = []
            while True:
                line = input()
                if line.strip() == "END":
                    break
                lines.append(line)
            log_text = "\n".join(lines)
        else:
            log_text = query

        if log_text:
            result = analyse_logs(log_text)
            print(f"\nAnalysis:\n{result}\n")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "watch"
    if mode == "interactive":
        run_interactive_mode()
    else:
        run_watch_mode()