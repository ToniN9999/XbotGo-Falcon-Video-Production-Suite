#!/usr/bin/env python3
"""Scarica i video dalla XbotGo Falcon via Wi-Fi, senza togliere la scheda SD.

La Falcon, quando è collegata al Wi-Fi di casa, espone la cartella `falcon`
della scheda tramite un server web (porta 80). L'elenco delle cartelle è
bloccato, quindi i video si trovano così:
  1. le cartelle giorno (AAAAMMGG) esistono se rispondono 403 invece di 404;
  2. dentro un giorno i file si chiamano VID_AAAAMMGG_HHMMSS_01_NN.mp4 e
     l'orario si trova provando tutti i secondi della giornata sui piccoli
     file di metadati `.data/*.vdata`.

Uso:
  py falcon_sync.py                 scarica tutto ciò che manca
  py falcon_sync.py --list          mostra soltanto cosa c'è sulla camera
  py falcon_sync.py --days 120      cerca più indietro nel tempo
  py falcon_sync.py --date 20261114 solo quel giorno
  py falcon_sync.py --dest "D:\\Video"
"""
import argparse
import datetime as dt
import email.utils
import http.client
import ipaddress
import json
import os
import re
import socket
import sys
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

import falcon_i18n
from falcon_i18n import T


def default_dest():
    """Su Windows il disco G: se esiste, altrimenti la cartella Video dell'utente."""
    if os.name == "nt" and os.path.isdir("G:/"):
        return r"G:\XbotGo Falcon"
    return os.path.join(os.path.expanduser("~"), "Videos", "XbotGo Falcon")


DEFAULT_DEST = default_dest()
STATE_NAME = ".falcon_sync.json"
SCAN_WORKERS = 48
MAX_VIDEOS_PER_DAY = 500
VIDEO_NAME = re.compile(r"VID_\d{8}_\d{6}_\d{2}_\d{2}\.mp4")
DAY_NAME = re.compile(r"\d{8}")
CHUNK = 1024 * 1024
DATA_CONFIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "football_suite_config.json")
DEFAULT_DATA_SUFFIXES = [".cover", ".mark", ".track", ".vdata", "_common_debug_file.tar.gz"]


def load_data_config():
    try:
        with open(DATA_CONFIG, encoding="utf-8") as f:
            cfg = json.load(f)
        download_cfg = cfg.get("download", {}) if isinstance(cfg, dict) else {}
        suffixes = download_cfg.get("data_suffixes", DEFAULT_DATA_SUFFIXES)
        if not isinstance(suffixes, list):
            raise ValueError("download.data_suffixes must be a list")
        suffixes = [x for x in suffixes if isinstance(x, str) and x and "/" not in x and "\\\\" not in x]
        return suffixes or DEFAULT_DATA_SUFFIXES, bool(download_cfg.get("try_directory_listing", True))
    except (OSError, ValueError, TypeError):
        return DEFAULT_DATA_SUFFIXES, True


def discover_recording_data(ip, day, stem):
    # Use an exposed directory index when available; otherwise probe configured suffixes.
    suffixes, try_listing = load_data_config()
    found = set()
    if try_listing:
        status, _, body = request(ip, "GET", f"/{day}/.data/")
        if status == 200:
            page = body.decode("utf-8", errors="replace")
            for href in re.findall(r'href="([^"]+)"', page, flags=re.I):
                candidate = urllib.parse.unquote(href.split("?", 1)[0].split("#", 1)[0]).rstrip("/").split("/")[-1]
                if candidate.startswith(stem) and re.fullmatch(
                    re.escape(stem) + r"(?:\\.[A-Za-z0-9][A-Za-z0-9._-]*|_[A-Za-z0-9][A-Za-z0-9._-]*)",
                    candidate
                ):
                    found.add(candidate)
    for suffix in suffixes:
        candidate = stem + suffix
        if request(ip, "HEAD", f"/{day}/.data/{candidate}")[0] == 200:
            found.add(candidate)
    return sorted(found)


def download_recording_data(ip, day, video, dest_dir, progress=None, cancel=None, log=print):
    # Save every discovered sidecar in the matching date's .data directory.
    if progress is None:
        progress = _print_download
    results = []
    for filename in video.get("data_files", []):
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        results.append(download(
            ip, f"/{day}/.data/{filename}",
            os.path.join(dest_dir, ".data", filename),
            progress=progress, cancel=cancel, log=log
        ))
    return results

_local = threading.local()


class Cancelled(Exception):
    """Operazione interrotta dall'utente."""


def load_state(dest):
    try:
        with open(os.path.join(dest, STATE_NAME), encoding="utf-8") as f:
            state = json.load(f)
    except (OSError, ValueError):
        state = {}
    state.setdefault("days", {})
    return state


def save_state(dest, state):
    os.makedirs(dest, exist_ok=True)
    with open(os.path.join(dest, STATE_NAME), "w", encoding="utf-8") as f:
        json.dump(state, f, indent=1)


def conn_for(ip):
    """Connessione HTTP keep-alive, una per thread."""
    c = getattr(_local, "conn", None)
    if c is None or getattr(_local, "ip", None) != ip:
        c = http.client.HTTPConnection(ip, 80, timeout=8)
        _local.conn, _local.ip = c, ip
    return c


def request(ip, method, path, headers=None, retries=3):
    """Esegue una richiesta e restituisce (status, headers, body)."""
    quoted = urllib.parse.quote(path)
    for attempt in range(retries):
        c = conn_for(ip)
        try:
            c.request(method, quoted, headers=headers or {})
            r = c.getresponse()
            body = r.read()
            return r.status, r.headers, body
        except (OSError, http.client.HTTPException):
            c.close()
            _local.conn = None
            if attempt == retries - 1:
                raise
            time.sleep(0.3 * (attempt + 1))


def parse_json(body):
    """I file della camera possono finire con byte NUL di riempimento."""
    return json.loads(body.rstrip(b"\x00 \r\n").decode("utf-8"))


def is_falcon(ip):
    try:
        c = http.client.HTTPConnection(ip, 80, timeout=1.5)
        c.request("GET", "/.data/match/.lock")
        r = c.getresponse()
        r.read()
        ok = r.status == 200 and "nginx" in (r.getheader("Server") or "")
        c.close()
        return ok
    except (OSError, http.client.HTTPException):
        return False


def local_networks():
    nets = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip.startswith(("127.", "169.254.")):
                continue
            nets.add(ipaddress.ip_network(ip + "/24", strict=False))
    except OSError:
        pass
    try:  # su Linux il nome host spesso risolve solo su 127.0.1.1
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sk:
            sk.connect(("192.0.2.1", 9))  # non invia alcun pacchetto
            ip = sk.getsockname()[0]
        if not ip.startswith(("127.", "169.254.", "0.")):
            nets.add(ipaddress.ip_network(ip + "/24", strict=False))
    except OSError:
        pass
    return nets


def find_camera(state, forced_ip=None, log=print, days=5):
    if forced_ip:
        try:
            if is_falcon(forced_ip) and find_days(forced_ip, days):
                return forced_ip
        except Exception:
            pass
        # A stale manually entered/cached address must not stop LAN discovery.
        log(T("searching_lan"))
    last = state.get("ip")
    if last and is_falcon(last):
        # Do not trust a generic nginx responder/cache entry: confirm a Falcon date folder.
        try:
            if find_days(last, days):
                return last
        except Exception:
            pass
    state.pop("ip", None)
    if not forced_ip:
        log(T("searching_lan"))
    hosts = [str(h) for net in local_networks() for h in net.hosts()]
    with ThreadPoolExecutor(64) as ex:
        for ip, ok in zip(hosts, ex.map(is_falcon, hosts)):
            if ok:
                return ip
    return None


def find_days(ip, days, only_date=None):
    if only_date:
        candidates = [only_date]
    else:
        today = dt.date.today()
        candidates = [(today - dt.timedelta(d)).strftime("%Y%m%d") for d in range(days)]

    def exists(day):
        return request(ip, "HEAD", f"/{day}/")[0] == 403

    with ThreadPoolExecutor(16) as ex:
        return sorted(d for d, ok in zip(candidates, ex.map(exists, candidates)) if ok)


def _print_scan(day, fraction):
    print("\r  " + T("cli_scanning", day=day, pct=int(fraction * 100)), end="\n" if fraction >= 1 else "", flush=True)


def _metadata_for_records(ip, day, records):
    """Fetch recording metadata for a set of discovered recording stems."""
    videos = []
    for rec in sorted(set(records)):
        for part in range(1, 100):  # recordings may be split into _02, _03, ...
            name = f"{rec}_{part:02d}"
            status, _, body = request(ip, "GET", f"/{day}/.data/{name}.vdata")
            if status != 200:
                break
            try:
                meta = parse_json(body)
            except ValueError:
                meta = {}
            raw_name = meta.get("file_name") if isinstance(meta, dict) else None
            safe_name = raw_name if isinstance(raw_name, str) and VIDEO_NAME.fullmatch(raw_name) else name + ".mp4"
            data_files = discover_recording_data(ip, day, safe_name[:-4])
            video = sanitize({
                "day": day,
                "file": raw_name,
                "size": meta.get("size") if isinstance(meta, dict) else None,
                "duration": meta.get("duration") if isinstance(meta, dict) else None,
                "match_id": meta.get("match_id") if isinstance(meta, dict) else None,
                "data_files": data_files,
            }, day, name + ".mp4")
            if video:
                videos.append(video)
    return videos


def scan_day(ip, day, progress=_print_scan, cancel=None, method_callback=None, diagnostic_callback=None):
    """Discover recordings using the reliable timestamp scan."""
    if cancel is not None and cancel.is_set():
        raise Cancelled()

    # Compatibility fallback for firmware where directory indexes are disabled.
    done = [0]

    def probe(sec):
        if cancel is not None and cancel.is_set():
            return None
        hms = "%02d%02d%02d" % (sec // 3600, sec // 60 % 60, sec % 60)
        rec = f"VID_{day}_{hms}_01"
        status = request(ip, "HEAD", f"/{day}/.data/{rec}_01.vdata")[0]
        done[0] += 1
        if done[0] % 2000 == 0 and done[0] < 86400:
            progress(day, done[0] / 86400)
        return rec if status == 200 else None

    with ThreadPoolExecutor(SCAN_WORKERS) as ex:
        records = [r for r in ex.map(probe, range(86400)) if r]
    if cancel is not None and cancel.is_set():
        raise Cancelled()
    progress(day, 1.0)

    if len(records) > MAX_VIDEOS_PER_DAY:
        raise RuntimeError(T("not_a_falcon"))
    result = _metadata_for_records(ip, day, records)
    return result


def sanitize(video, day, fallback_name=None):
    """Rende sicuri i dati letti dalla rete o dal file di stato.

    Il nome del file arriva dal dispositivo e finisce in un percorso sul disco:
    si accetta solo il formato atteso, così non può uscire dalla destinazione."""
    name = video.get("file") if isinstance(video, dict) else None
    if not isinstance(name, str) or not VIDEO_NAME.fullmatch(name):
        name = fallback_name
    if not isinstance(name, str) or not VIDEO_NAME.fullmatch(name):
        return None
    size, duration, match_id = video.get("size"), video.get("duration"), video.get("match_id")
    stem = name[:-4]
    raw_files = video.get("data_files", [])
    data_files = []
    if isinstance(raw_files, list):
        for item in raw_files:
            if isinstance(item, str) and re.fullmatch(
                re.escape(stem) + r"(?:\.[A-Za-z0-9][A-Za-z0-9._-]*|_[A-Za-z0-9][A-Za-z0-9._-]*)",
                item
            ):
                data_files.append(item)
    return {
        "day": day,
        "file": name,
        "size": size if isinstance(size, int) and not isinstance(size, bool) and size >= 0 else None,
        "duration": float(duration) if isinstance(duration, (int, float)) and not isinstance(duration, bool) else None,
        "match_id": match_id if isinstance(match_id, int) and not isinstance(match_id, bool) and match_id > 0 else None,
        "data_files": sorted(set(data_files)),
    }


def sanitize_all(videos, day):
    if not isinstance(videos, list):
        return []
    return [v for v in (sanitize(x, day) for x in videos) if v]


def match_info(ip, match_id, cache):
    if not match_id:
        return None
    if match_id not in cache:
        status, _, body = request(ip, "GET", f"/.data/match/{match_id}.match")
        try:
            info = parse_json(body) if status == 200 else None
        except ValueError:
            info = None
        if not (isinstance(info, dict) and isinstance(info.get("MatchInfo"), dict)):
            info = None
        elif not isinstance(info["MatchInfo"].get("MatchName", ""), str):
            info["MatchInfo"]["MatchName"] = ""
        cache[match_id] = info
    return cache[match_id]


def human(n):
    return f"{n / 1e9:.2f} GB" if n >= 1e9 else f"{n / 1e6:.0f} MB"


def _print_download(have, total, speed):
    eta = (total - have) / speed if speed else 0
    print(f"\r    {have * 100 // total:3d}%  {human(have)} / {human(total)}"
          f"  {speed / 1e6:5.1f} MB/s  {T('remaining', m=int(eta // 60), s=int(eta % 60))}   ",
          end="\n" if have >= total else "", flush=True)


def download(ip, remote_path, dest_path, progress=_print_download, cancel=None, log=print):
    """Scarica con ripresa. Restituisce 'saltato', 'scaricato' o solleva errore.

    Se interrotto resta un file .part da cui il download successivo riprende."""
    status, headers, _ = request(ip, "HEAD", remote_path)
    if status != 200:
        raise RuntimeError(T("http_error", status=status, path=remote_path))
    total = int(headers["Content-Length"])
    if os.path.exists(dest_path) and os.path.getsize(dest_path) == total:
        return "saltato"

    part = dest_path + ".part"
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    for attempt in range(8):
        have = os.path.getsize(part) if os.path.exists(part) else 0
        if have > total:
            os.remove(part)
            have = 0
        if have == total:
            break
        try:
            c = http.client.HTTPConnection(ip, 80, timeout=30)
            c.request("GET", urllib.parse.quote(remote_path), headers={"Range": f"bytes={have}-"})
            r = c.getresponse()
            if r.status not in (200, 206):
                raise RuntimeError(f"HTTP {r.status}")
            if r.status == 200:
                have = 0
            t0, start, last = time.time(), have, 0.0
            with open(part, "r+b" if have else "wb") as f:
                f.seek(have)
                while True:
                    if cancel is not None and cancel.is_set():
                        c.close()
                        raise Cancelled()
                    data = r.read(CHUNK)
                    if not data:
                        break
                    f.write(data)
                    have += len(data)
                    now = time.time()
                    if now - last > 0.5:
                        last = now
                        speed = (have - start) / max(now - t0, 0.001)
                        if have < total:
                            progress(have, total, speed)
            c.close()
        except (OSError, http.client.HTTPException, RuntimeError) as e:
            log("    " + T("retrying", err=e))
            if cancel is None:
                time.sleep(5)
            elif cancel.wait(5):
                raise Cancelled()
    if os.path.getsize(part) != total:
        raise RuntimeError(T("incomplete"))
    progress(total, total, 0)
    os.replace(part, dest_path)
    lm = headers.get("Last-Modified")
    if lm:
        ts = email.utils.parsedate_to_datetime(lm).timestamp()
        os.utime(dest_path, (ts, ts))
    return "scaricato"


def main():
    for i, arg in enumerate(sys.argv):  # la lingua va scelta prima di costruire l'aiuto
        if arg == "--lang" and i + 1 < len(sys.argv):
            falcon_i18n.set_lang(sys.argv[i + 1])
        elif arg.startswith("--lang="):
            falcon_i18n.set_lang(arg[7:])
    ap = argparse.ArgumentParser(description=T("cli_desc"))
    ap.add_argument("--dest", default=DEFAULT_DEST, help=T("cli_dest", d=DEFAULT_DEST))
    ap.add_argument("--days", type=int, default=5, help=T("cli_days"))
    ap.add_argument("--date", help=T("cli_date"))
    ap.add_argument("--ip", help=T("cli_ip"))
    ap.add_argument("--list", action="store_true", help=T("cli_list"))
    ap.add_argument("--rescan", action="store_true", help=T("cli_rescan"))
    ap.add_argument("--lang", choices=falcon_i18n.LANGS, help=T("cli_lang"))
    args = ap.parse_args()
    if args.date and not DAY_NAME.fullmatch(args.date):
        sys.exit(T("bad_date"))

    state = load_state(args.dest)

    ip = find_camera(state, args.ip, days=args.days)
    if not ip:
        state.pop("ip", None)
        save_state(args.dest, state)
        sys.exit(T("not_found"))
    print(T("cli_found", ip=ip))
    state["ip"] = ip
    save_state(args.dest, state)

    days = find_days(ip, args.days, args.date)
    if not days:
        sys.exit(T("cli_no_days"))
    print(T("cli_days_found", days=", ".join(days)))

    today = dt.date.today().strftime("%Y%m%d")
    videos, matches = [], {}
    for day in days:
        cached = state["days"].get(day)
        if cached is not None and not args.rescan and day != today and all(isinstance(v, dict) and "data_files" in v for v in cached):
            day_videos = sanitize_all(cached, day)
        else:
            day_videos = [v for v in scan_day(ip, day) if v]
            state["days"][day] = day_videos
            save_state(args.dest, state)
        videos += day_videos

    total = sum(v["size"] or 0 for v in videos)
    print("\n" + T("summary", n=len(videos), size=human(total)) + ":")
    for v in videos:
        m = match_info(ip, v["match_id"], matches)
        title = m["MatchInfo"].get("MatchName", "") if m else ""
        mins = f"{v['duration'] / 60:.0f} min" if v.get("duration") else ""
        present = (os.path.exists(os.path.join(args.dest, v["file"])) and all(os.path.exists(os.path.join(args.dest, ".data", n)) for n in v.get("data_files", [])))
        print(f"  {v['day']}  {v['file']}  {human(v['size'] or 0):>9}  {mins:>7}  {title}"
              f"{'  ' + T('cli_already') if present else ''}")
    if args.list:
        return

    print()
    counts = {"scaricato": 0, "saltato": 0, "errore": 0}
    for i, v in enumerate(videos, 1):
        dest_dir = args.dest
        print(f"[{i}/{len(videos)}] {v['file']}")
        try:
            result = download(ip, f"/{v['day']}/{v['file']}", os.path.join(dest_dir, v["file"]))
            if result == "saltato":
                print("    " + T("cli_present"))
            counts[result] += 1
            sidecars = download_recording_data(ip, v["day"], v, dest_dir)
            if sidecars:
                print(f"    .data: {len(sidecars)} sidecar files checked/downloaded")
        except (OSError, RuntimeError, http.client.HTTPException) as e:
            print("    " + T("cli_error", err=e))
            counts["errore"] += 1
            continue
        m = match_info(ip, v["match_id"], matches)
        if m:
            with open(os.path.join(dest_dir, f"{v['match_id']}.match.json"), "w", encoding="utf-8") as f:
                json.dump(m, f, indent=1, ensure_ascii=False)

    print("\n" + T("cli_done", ok=counts["scaricato"], skip=counts["saltato"], err=counts["errore"], dest=args.dest))
    if counts["errore"]:
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\n" + T("cli_interrupted"))
