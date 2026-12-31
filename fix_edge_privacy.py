import argparse
import glob
import json
import os
import shutil
import sqlite3
import subprocess
import time
from datetime import datetime

CONSENT_NAMES = ("OptanonAlertBoxClosed", "OptanonConsent", "eupubconsent-v2")
USER_DATA = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Edge", "User Data")
NET_TYPES = ("NetworkService", "StorageService")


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


def classify(cmd):
    if "network.mojom.NetworkService" in cmd:
        return "NetworkService"
    if "storage.mojom.StorageService" in cmd:
        return "StorageService"
    if "gpu-process" in cmd:
        return "GPU"
    if "renderer" in cmd:
        return "Renderer"
    if "crashpad-handler" in cmd:
        return "Crashpad"
    if "--no-startup-window" in cmd:
        return "Background"
    return "Main"


def parse_started(value):
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def age_label(started):
    if started is None:
        return "?"
    age = (datetime.now() - started).total_seconds()
    if age < 0:
        return "?"
    if age < 60:
        return f"{int(age)}s"
    if age < 3600:
        return f"{int(age // 60)}m"
    return f"{int(age // 3600)}h"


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


def describe(proc):
    return classify(proc.get("CommandLine") or "")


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
        kind = describe(p)
        age = age_label(parse_started(p.get("CreationDate")))
        print(f"  PID {p.get('ProcessId')}  {p.get('CreationDate')}  age {age}  [{kind}]  {cmd}")

    orphans = []
    if args.close_edge and procs:
        print("Terminating msedge processes...")
        subprocess.run(["taskkill", "/F", "/IM", "msedge.exe"], capture_output=True)
        time.sleep(3)
        after = list_edge_processes()
        before_pids = {str(p.get("ProcessId")) for p in procs}
        orphans = [p for p in after if str(p.get("ProcessId")) in before_pids]
        print(f"Remaining Edge processes: {len(after)}")
        for p in orphans:
            print(f"  ORPHAN PID {p.get('ProcessId')}  [{describe(p)}]  {((p.get('CommandLine') or '')[:120])}")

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

    net_orphans = [p for p in orphans if describe(p) in NET_TYPES]
    print(f"Done. Consent cookies removed: {total}")
    if net_orphans:
        print("WARNING: 无法结束的网络服务残留进程仍在运行:")
        for p in net_orphans:
            print(f"  - PID {p.get('ProcessId')} [{describe(p)}]")
        print("请重启电脑释放这些进程；重启后直接打开 Edge，横幅弹出时点一次「我接受」即可。")
    elif not args.dry_run:
        print("重开 Edge，横幅弹出时点一次「我接受」，关闭再重开验证是否还弹。")


if __name__ == "__main__":
    main()
