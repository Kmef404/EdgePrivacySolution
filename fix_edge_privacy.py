import argparse
import glob
import json
import os
import shutil
import sqlite3
import subprocess
import time

CONSENT_NAMES = ("OptanonAlertBoxClosed", "OptanonConsent", "eupubconsent-v2")
USER_DATA = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Edge", "User Data")


def list_edge_processes():
    ps = (
        "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
        "Select-Object ProcessId,"
        "@{n='CreationDate';e={$_.CreationDate.ToString('yyyy-MM-dd HH:mm:ss')}},"
        "CommandLine | ConvertTo-Json -Depth 2"
    )
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, text=True, encoding="utf-8", timeout=20,
        )
        data = json.loads(r.stdout) if r.stdout.strip() else []
    except Exception:
        data = []
    if isinstance(data, dict):
        data = [data]
    return data


def profile_dirs():
    if not os.path.isdir(USER_DATA):
        return []
    out = [os.path.join(USER_DATA, "Default")]
    out += sorted(glob.glob(os.path.join(USER_DATA, "Profile *")))
    return [p for p in out if os.path.isdir(p)]


def backup_cookies(cookies_path, profile, stamp, backup_root):
    dst_dir = os.path.join(backup_root, f"{profile}_{stamp}")
    os.makedirs(dst_dir, exist_ok=True)
    dst = os.path.join(dst_dir, "Cookies")
    shutil.copy2(cookies_path, dst)
    return dst


def clean_profile(profile, dry_run, backup_root, stamp):
    cookies_path = os.path.join(profile, "Network", "Cookies")
    base = os.path.basename(profile)
    if not os.path.isfile(cookies_path):
        return {"profile": base, "status": "no-cookies", "deleted": 0}
    backup = None
    try:
        if not dry_run:
            backup = backup_cookies(cookies_path, base, stamp, backup_root)
        conn = sqlite3.connect(cookies_path)
        conn.execute("PRAGMA journal_mode=MEMORY")
        ph = ",".join("?" for _ in CONSENT_NAMES)
        if dry_run:
            pending = conn.execute(
                f"select count(*) from cookies where name in ({ph})", CONSENT_NAMES
            ).fetchone()[0]
            deleted = 0
        else:
            cur = conn.execute(
                f"delete from cookies where name in ({ph})", CONSENT_NAMES
            )
            conn.commit()
            deleted = cur.rowcount
            pending = 0
        remaining = conn.execute(
            f"select count(*) from cookies where name in ({ph})", CONSENT_NAMES
        ).fetchone()[0]
        conn.close()
        return {"profile": base, "status": "ok", "deleted": deleted,
                "pending": pending, "remaining": remaining, "backup": backup}
    except (sqlite3.OperationalError, PermissionError, OSError) as e:
        return {"profile": base, "status": "locked", "error": str(e)}


def main():
    ap = argparse.ArgumentParser(description="Clean Edge MSN privacy consent cookies.")
    ap.add_argument("--close-edge", action="store_true", help="Terminate all msedge processes before cleaning.")
    ap.add_argument("--dry-run", action="store_true", help="Report matching cookies without deleting.")
    ap.add_argument("--backup-dir", default=None, help="Backup directory for Cookies copies.")
    args = ap.parse_args()

    procs = list_edge_processes()
    print(f"Edge processes running: {len(procs)}")
    for p in procs:
        cmd = (p.get("CommandLine") or "")[:120]
        print(f"  PID {p.get('ProcessId')}  {p.get('CreationDate')}  {cmd}")

    if args.close_edge and procs:
        print("Terminating msedge processes...")
        subprocess.run(["taskkill", "/F", "/IM", "msedge.exe"], capture_output=True)
        time.sleep(3)
        procs = list_edge_processes()
        print(f"Remaining Edge processes: {len(procs)}")

    if procs and not args.close_edge:
        print("Edge is running. Cookies may be locked. Close Edge first, or rerun with --close-edge.")

    if not os.path.isdir(USER_DATA):
        print("Edge User Data directory not found.")
        return

    stamp = time.strftime("%Y%m%d_%H%M%S")
    backup_root = args.backup_dir or os.path.join(os.path.dirname(os.path.abspath(__file__)), "backups")
    total = 0
    for prof in profile_dirs():
        res = clean_profile(prof, args.dry_run, backup_root, stamp)
        print(json.dumps(res, ensure_ascii=False))
        if isinstance(res.get("deleted"), int):
            total += res["deleted"]
    print(f"Done. Consent cookies removed: {total}")


if __name__ == "__main__":
    main()
