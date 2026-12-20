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
import subprocess
import sys
import threading
import time
import urllib.parse
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

import falcon_i18n
from falcon_i18n import T


def default_dest():
    """Su Windows il disco G: se esiste, altrimenti la cartella Video dell'utente."""
    if os.name == "nt" and os.path.isdir("G:/"):
        return r"G:\XbotGo Falcon"
    return os.path.join(os.path.expanduser("~"), "Videos", "XbotGo Falcon")


DEFAULT_DEST = default_dest()
LEGACY_STATE_NAME = ".falcon_sync.json"
SCAN_WORKERS = 48
MAX_VIDEOS_PER_DAY = 500
VIDEO_NAME = re.compile(r"VID_\d{8}_\d{6}_\d{2}_\d{2}\.mp4")
DAY_NAME = re.compile(r"\d{8}")
CHUNK = 1024 * 1024
DATA_CONFIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "football_suite_config.json")
DEFAULT_DATA_SUFFIXES = [".cover", ".mark", ".track", ".vdata", "_common_debug_file.tar.gz"]


def load_data_config(config_path=None):
    try:
        with open(config_path or DATA_CONFIG, encoding="utf-8") as f:
            cfg = json.load(f)
        download_cfg = cfg.get("download", {}) if isinstance(cfg, dict) else {}
        suffixes = download_cfg.get("data_suffixes", DEFAULT_DATA_SUFFIXES)
        if not isinstance(suffixes, list):
            raise ValueError("download.data_suffixes must be a list")
        suffixes = [x for x in suffixes if isinstance(x, str) and x and "/" not in x and "\\\\" not in x]
        return suffixes or DEFAULT_DATA_SUFFIXES, bool(download_cfg.get("try_directory_listing", True))
    except (OSError, ValueError, TypeError):
        return DEFAULT_DATA_SUFFIXES, True


def discover_recording_data(ip, day, stem, config_path=None):
    # Use an exposed directory index when available; otherwise probe configured suffixes.
    suffixes, try_listing = load_data_config(config_path)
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


def load_state(dest, log=None):
    """Create per-search in-memory state and remove the obsolete disk cache.

    The previous .falcon_sync.json lived inside each match's Raw Files folder,
    so it was not reusable for the next match. It also retained a DHCP address
    that could have been reassigned. Discovery and date metadata are now held
    only in memory for the duration of the current search.
    """
    legacy_path = os.path.join(dest, LEGACY_STATE_NAME)
    try:
        if os.path.isfile(legacy_path):
            os.remove(legacy_path)
            if callable(log):
                log(f"Removed obsolete per-match scan cache: {legacy_path}")
    except OSError as exc:
        if callable(log):
            log(f"Could not remove obsolete scan cache {legacy_path}: {exc}")
    return {"days": {}}


def save_state(dest, state):
    """Compatibility no-op: scan state is deliberately not persisted to disk."""
    return None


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


def is_falcon(ip, log=None):
    """Identify a Falcon using its root-level match lock, not nginx alone.

    Other devices on the LAN (including routers) can also run nginx and may
    return the same HTTP 200 single-page HTML fallback for every unknown URL.
    The Falcon stores its match metadata under ``/.data/match`` at the SD-card
    root. Its ``.lock`` endpoint must therefore resolve to a non-HTML resource.
    """
    def diag(message):
        if callable(log):
            log(message)

    try:
        status, headers, body = request(ip, "GET", "/.data/match/.lock", retries=1)
        server = str(headers.get("Server", "") or "").lower()
        content_type = str(headers.get("Content-Type", "") or "").lower()
        sample = body.lstrip()[:256].lower()
        looks_html = (
            "text/html" in content_type
            or sample.startswith(b"<!doctype html")
            or sample.startswith(b"<html")
            or b"<html" in sample[:128]
        )
        if status != 200:
            diag(f"{ip}: Falcon signature rejected; /.data/match/.lock returned HTTP {status}.")
            return False
        if "nginx" not in server:
            diag(f"{ip}: Falcon signature rejected; HTTP server header was {server or 'missing'}.")
            return False
        if looks_html:
            diag(
                f"{ip}: nginx responded, but /.data/match/.lock returned an HTML fallback "
                f"(Content-Type={content_type or 'unknown'}, Content-Length={headers.get('Content-Length', len(body))}); not a Falcon."
            )
            return False
        diag(
            f"{ip}: Falcon SD-card signature confirmed at /.data/match/.lock "
            f"(HTTP 200, Content-Type={content_type or 'unknown'}, Content-Length={headers.get('Content-Length', len(body))})."
        )
        return True
    except (OSError, http.client.HTTPException) as exc:
        diag(f"{ip}: Falcon signature probe failed: {exc}")
        return False


def local_networks(log=lambda _message: None):
    """Return likely local IPv4 networks, including Windows Wi-Fi adapters.

    Windows hostname resolution can omit secondary adapters (commonly Wi-Fi
    when Ethernet is also connected). Query Get-NetIPAddress as an additional
    source, while retaining the portable socket-based fallbacks.
    """
    nets = set()

    def add_network(ip_text, prefix=24, source="interface"):
        try:
            ip = ipaddress.ip_address(str(ip_text).strip())
            if ip.version != 4 or ip.is_loopback or ip.is_link_local or str(ip).startswith("0."):
                return
            network = ipaddress.ip_network(f"{ip}/{int(prefix)}", strict=False)
            # Do not sweep very large routed networks. A /24 around each
            # assigned adapter address is a safer and useful discovery range.
            if network.num_addresses > 1024:
                network = ipaddress.ip_network(f"{ip}/24", strict=False)
            nets.add(network)
        except (ValueError, TypeError):
            return

    # Windows: explicitly enumerate active IPv4 addresses on all adapters.
    if os.name == "nt":
        command = (
            "$ErrorActionPreference='SilentlyContinue'; "
            "Get-NetIPAddress -AddressFamily IPv4 | "
            "Where-Object { $_.IPAddress -notlike '127.*' -and "
            "$_.IPAddress -notlike '169.254.*' -and "
            "$_.AddressState -in @('Preferred','Deprecated') } | "
            'ForEach-Object { "$($_.IPAddress)/$($_.PrefixLength)" }'
        )
        try:
            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                capture_output=True, text=True, timeout=8, check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            for line in result.stdout.splitlines():
                line = line.strip()
                if "/" in line:
                    address, prefix = line.rsplit("/", 1)
                    add_network(address, prefix, "Get-NetIPAddress")
            if result.returncode != 0 and result.stderr.strip():
                log(f"Windows adapter enumeration warning: {result.stderr.strip()}")
        except (OSError, subprocess.SubprocessError) as exc:
            log(f"Windows adapter enumeration unavailable: {exc}")

    # Portable hostname-based enumeration (may include multiple addresses).
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith(("127.", "169.254.")):
                add_network(ip, 24, "hostname")
    except OSError as exc:
        log(f"Hostname IPv4 enumeration warning: {exc}")

    # Include the adapter selected by the OS default route.
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sk:
            sk.connect(("192.0.2.1", 9))  # route selection only; no packet is sent
            ip = sk.getsockname()[0]
        add_network(ip, 24, "default route")
    except OSError as exc:
        log(f"Default-route adapter discovery warning: {exc}")

    ordered = sorted(nets, key=lambda n: (int(n.network_address), n.prefixlen))
    if ordered:
        log("Local IPv4 networks to scan: " + ", ".join(str(n) for n in ordered))
    else:
        log("No usable local IPv4 networks found. Check that the PC is connected to the same Wi-Fi/LAN as the Falcon.")
    return set(ordered)


def find_camera(state, forced_ip=None, log=print, days=5, progress=None, cancel=None):
    """Find a Falcon by validating its SD-card signature before accepting it.

    A generic nginx responder is only a candidate when it exposes the real
    root-level ``.data/match/.lock`` resource. Each host is validated as its
    probe completes; discovery stops as soon as the first verified Falcon is found.
    """
    def check_cancelled():
        if cancel is not None and cancel.is_set():
            raise Cancelled()

    check_cancelled()
    if forced_ip:
        log(f"Testing manually configured Falcon IP {forced_ip} on TCP port 80...")
        manual_ok = is_falcon(forced_ip, log=log)
        check_cancelled()
        if manual_ok:
            log(f"Falcon SD-card signature confirmed at manually configured IP {forced_ip}.")
            if progress:
                progress(1, 1, True)
            return forced_ip
        log(f"Manual IP {forced_ip} did not pass the Falcon SD-card signature check; continuing with network discovery.")

    last = state.get("ip")
    if last:
        log(f"Testing previously discovered camera IP {last}...")
        cached_ok = is_falcon(last, log=log)
        check_cancelled()
        if cached_ok:
            log(f"Cached IP {last} passed the Falcon SD-card signature check.")
            if progress:
                progress(1, 1, True)
            return last
        log(f"Cached IP {last} is not a verified Falcon; continuing with full network discovery.")
    state.pop("ip", None)

    networks = local_networks(log=log)
    hosts = sorted({str(host) for network in networks for host in network.hosts()},
                   key=lambda value: tuple(int(part) for part in value.split(".")))
    if not hosts:
        log("Camera discovery stopped: there are no IPv4 hosts to probe.")
        if progress:
            progress(0, 0, True)
        return None

    log(f"Searching {len(hosts)} IPv4 addresses across {len(networks)} network(s) for the Falcon SD-card signature (TCP 80)...")
    checked = 0
    from concurrent.futures import FIRST_COMPLETED, wait
    pool = ThreadPoolExecutor(max_workers=64)
    futures = {pool.submit(is_falcon, ip): ip for ip in hosts}
    pending = set(futures)
    selected = None
    try:
        while pending:
            check_cancelled()
            completed, pending = wait(pending, timeout=0.2, return_when=FIRST_COMPLETED)
            if not completed:
                continue
            for future in completed:
                check_cancelled()
                checked += 1
                ip = futures[future]
                try:
                    ok = future.result()
                except Exception as exc:
                    ok = False
                    log(f"Probe error for {ip}: {exc}")
                if progress:
                    progress(checked, len(hosts), False)
                if checked % 64 == 0 or checked == len(hosts):
                    log(f"Network discovery progress: {checked}/{len(hosts)} addresses checked.")
                if ok:
                    # is_falcon() has already validated the Falcon-specific lock
                    # resource. No need to wait for unrelated hosts on the LAN.
                    selected = ip
                    log(f"Falcon camera verified at {ip}; stopping discovery after {checked}/{len(hosts)} addresses.")
                    break
            if selected:
                break
    finally:
        # Cancel probes that have not started. Running socket probes are
        # allowed to finish in their worker threads without blocking the UI.
        for future in pending:
            future.cancel()
        pool.shutdown(wait=False, cancel_futures=True)

    if progress:
        progress(checked, len(hosts), True)

    if selected:
        log(f"Falcon camera identified at {selected} using the root-level SD-card metadata signature.")
        return selected

    log("No Falcon SD-card signature found on the discovered local networks. Generic nginx HTML fallback pages were excluded. Confirm the PC and Falcon are on the same network, or enter the Falcon IP in Settings → Camera Download.")
    return None


def _looks_like_recording_directory_listing(day, body):
    """Return true only for a directory index that visibly lists Falcon data.

    Some nginx configurations return the same HTTP 200 fallback page for
    unknown paths. A status code alone therefore cannot establish that a
    date directory exists.
    """
    text = body.decode("utf-8", errors="replace")
    if re.search(rf"VID_{re.escape(day)}_\d{{6}}_\d{{2}}_\d{{2}}\.mp4", text, re.I):
        return True
    if re.search(r'href=[\"\'][^\"\']*\.data/?[\"\']', text, re.I):
        return True
    return False


def find_days(ip, days, only_date=None, log=None, cancel=None):
    """Find date folders without mistaking an nginx HTTP 200 fallback page for one.

    The known Falcon firmware returns 403 for an existing directory when
    directory listing is disabled. If a server returns 200, require a real
    directory listing containing Falcon recording names or the .data folder.
    """
    if only_date:
        candidates = [only_date]
    else:
        today = dt.date.today()
        candidates = [(today - dt.timedelta(d)).strftime("%Y%m%d") for d in range(days)]

    def probe(day):
        try:
            status, headers, _ = request(ip, "HEAD", f"/{day}/")
            if status == 403:
                return day, True, f"{day}: HTTP 403 (existing Falcon date folder; directory listing disabled)"
            if status == 200:
                get_status, get_headers, body = request(ip, "GET", f"/{day}/")
                if get_status == 200 and _looks_like_recording_directory_listing(day, body):
                    return day, True, f"{day}: HTTP 200 (verified Falcon directory listing)"
                content_type = headers.get("Content-Type", "unknown")
                length = headers.get("Content-Length", "unknown")
                server = headers.get("Server", "unknown")
                return day, False, (f"{day}: HTTP 200 (not counted; no Falcon recording-directory listing; "
                                    f"Server={server}, Content-Type={content_type}, Content-Length={length})")
            return day, False, f"{day}: HTTP {status} (no recording folder detected)"
        except Exception as exc:
            return day, False, f"{day}: request failed: {exc}"

    if callable(log):
        log(f"Checking {len(candidates)} calendar date folder(s) on Falcon {ip}...")
    ex = ThreadPoolExecutor(max_workers=min(16, max(1, len(candidates))))
    futures = {ex.submit(probe, day): day for day in candidates}
    pending = set(futures)
    results = []
    try:
        while pending:
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            completed, pending = wait(pending, timeout=0.2, return_when=FIRST_COMPLETED)
            for future in completed:
                if cancel is not None and cancel.is_set():
                    raise Cancelled()
                result = future.result()
                results.append(result)
                if callable(log):
                    log("Date-folder check: " + result[2])
    finally:
        for future in pending:
            future.cancel()
        ex.shutdown(wait=False, cancel_futures=True)

    found = sorted(day for day, exists, _ in results if exists)
    if callable(log):
        log(f"Date-folder scan complete: {len(found)} confirmed recording folder(s) found out of {len(candidates)} checked.")
        if not found:
            log("No date folders were confirmed. HTTP 200 fallback pages are deliberately excluded.")
    return found


def _print_scan(day, fraction):
    print("\r  " + T("cli_scanning", day=day, pct=int(fraction * 100)), end="\n" if fraction >= 1 else "", flush=True)


def _metadata_for_records(ip, day, records, config_path=None):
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
            data_files = discover_recording_data(ip, day, safe_name[:-4], config_path=config_path)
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


def _http_header_signature(headers):
    """Stable identifying headers used to recognise a server's generic 200 page."""
    names = ("Content-Length", "Content-Type", "Last-Modified", "ETag", "Location", "Server")
    return tuple((name.lower(), (headers.get(name) or "").strip().lower()) for name in names)


def _valid_recording_metadata(body, day, rec):
    """Reject HTML/fallback pages that happen to return HTTP 200."""
    try:
        meta = parse_json(body)
    except (ValueError, UnicodeDecodeError, TypeError):
        return False
    if not isinstance(meta, dict) or not meta:
        return False
    known_fields = ("file_name", "size", "duration", "match_id")
    if not any(key in meta for key in known_fields):
        return False
    raw_name = meta.get("file_name")
    if raw_name is not None:
        if not isinstance(raw_name, str) or not VIDEO_NAME.fullmatch(raw_name):
            return False
        if not raw_name.startswith(rec + "_"):
            return False
    return True


def scan_day(ip, day, progress=_print_scan, cancel=None, method_callback=None, diagnostic_callback=None, config_path=None):
    """Discover recordings while validating HTTP 200 metadata responses.

    A generic nginx fallback page can return HTTP 200 for a missing .vdata
    path. Probe one deliberately impossible filename first and compare its
    response headers with candidate metadata paths. Candidate responses that
    differ are fetched and must contain plausible Falcon .vdata JSON before
    being counted as recordings.
    """
    if cancel is not None and cancel.is_set():
        raise Cancelled()

    def diag(message):
        if callable(diagnostic_callback):
            diagnostic_callback(message)

    sentinel_path = f"/{day}/.data/__fmps_missing_probe__.vdata"
    try:
        sentinel_status, sentinel_headers, _ = request(ip, "HEAD", sentinel_path)
        sentinel_signature = _http_header_signature(sentinel_headers) if sentinel_status == 200 else None
        diag(f"Metadata response validation: impossible-path probe returned HTTP {sentinel_status}.")
    except Exception as exc:
        sentinel_status, sentinel_signature = None, None
        diag(f"Metadata response validation: impossible-path probe failed ({exc}); validating candidate JSON bodies.")

    done = [0]
    counters = {"http200": 0, "fallback": 0, "invalid": 0, "valid": 0}
    counters_lock = threading.Lock()

    def probe(sec):
        if cancel is not None and cancel.is_set():
            return None
        hms = "%02d%02d%02d" % (sec // 3600, sec // 60 % 60, sec % 60)
        rec = f"VID_{day}_{hms}_01"
        path = f"/{day}/.data/{rec}_01.vdata"
        status, headers, _ = request(ip, "HEAD", path)
        done[0] += 1
        if done[0] % 2000 == 0 and done[0] < 86400:
            progress(day, done[0] / 86400)
        if status != 200:
            return None
        with counters_lock:
            counters["http200"] += 1

        signature = _http_header_signature(headers)
        if sentinel_status == 200 and sentinel_signature == signature:
            with counters_lock:
                counters["fallback"] += 1
            return None

        get_status, _, body = request(ip, "GET", path)
        if get_status != 200 or not _valid_recording_metadata(body, day, rec):
            with counters_lock:
                counters["invalid"] += 1
            return None
        with counters_lock:
            counters["valid"] += 1
        return rec

    # Keep only a small bounded number of probes queued. The previous
    # executor.map implementation eagerly queued all 86,400 seconds, which
    # made Stop appear unresponsive while the queue drained.
    pool = ThreadPoolExecutor(max_workers=SCAN_WORKERS)
    pending = set()
    next_second = 0
    records = []
    completed_count = 0
    queue_limit = SCAN_WORKERS * 4
    try:
        while next_second < min(86400, queue_limit):
            pending.add(pool.submit(probe, next_second))
            next_second += 1

        while pending:
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            completed, pending = wait(
                pending, timeout=0.2, return_when=FIRST_COMPLETED
            )
            for future in completed:
                if cancel is not None and cancel.is_set():
                    raise Cancelled()
                record = future.result()
                if record:
                    records.append(record)
                completed_count += 1
                if completed_count % 2000 == 0:
                    progress(day, completed_count / 86400)
                if next_second < 86400:
                    pending.add(pool.submit(probe, next_second))
                    next_second += 1
    except Exception:
        for future in pending:
            future.cancel()
        pool.shutdown(wait=False, cancel_futures=True)
        raise
    else:
        pool.shutdown(wait=True)

    if cancel is not None and cancel.is_set():
        raise Cancelled()
    progress(day, 1.0)

    diag("Metadata scan response summary: "
         f"HTTP 200 candidates={counters['http200']}, "
         f"generic fallback responses ignored={counters['fallback']}, "
         f"invalid metadata responses ignored={counters['invalid']}, "
         f"valid recording metadata={counters['valid']}.")

    if len(records) > MAX_VIDEOS_PER_DAY:
        raise RuntimeError(
            f"Safety limit reached: more than {MAX_VIDEOS_PER_DAY} valid Falcon recording metadata files "
            f"were identified for {day}. The scan was stopped to avoid an incorrect result."
        )
    result = _metadata_for_records(ip, day, records, config_path=config_path)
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


def download(ip, remote_path, dest_path, progress=_print_download, cancel=None, log=print, reconnect_prompt=None):
    """Download with resume support and an optional UI retry decision.

    When the camera disappears mid-transfer, the .part file is retained. In
    the integrated GUI, reconnect_prompt asks the user to check camera power
    and choose Try Again or Cancel before another attempt is made.
    """
    if cancel is not None and cancel.is_set():
        raise Cancelled()

    # HEAD may fail if the camera was powered down between the scan and download.
    head_error=None
    for head_attempt in range(8):
        try:
            status, headers, _ = request(ip, "HEAD", remote_path)
            if status != 200:
                raise RuntimeError(T("http_error", status=status, path=remote_path))
            total=int(headers["Content-Length"])
            if head_error is not None:
                log("Falcon connection restored; resuming download setup.")
            break
        except (OSError, http.client.HTTPException) as exc:
            head_error=exc
            log(f"Camera connection interrupted while preparing {os.path.basename(dest_path)}: {exc}")
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            if reconnect_prompt is not None:
                if not reconnect_prompt(str(exc), head_attempt+1):
                    raise Cancelled()
            else:
                if head_attempt >= 7:
                    raise
                if cancel is None:
                    time.sleep(5)
                elif cancel.wait(5):
                    raise Cancelled()
    else:
        raise RuntimeError(f"Could not reconnect to Falcon before downloading {remote_path}: {head_error}")

    if os.path.exists(dest_path) and os.path.getsize(dest_path) == total:
        return "saltato"

    part = dest_path + ".part"
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    last_connection_error=None
    for attempt in range(8):
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        have = os.path.getsize(part) if os.path.exists(part) else 0
        if have > total:
            os.remove(part)
            have = 0
        if have == total:
            break
        c=None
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
            if last_connection_error is not None:
                log(f"Falcon connection restored; transfer resumed at {human(have)} / {human(total)}.")
                last_connection_error=None
            break
        except Cancelled:
            if c:
                try: c.close()
                except Exception: pass
            raise
        except (OSError, http.client.HTTPException) as exc:
            if c:
                try: c.close()
                except Exception: pass
            last_connection_error=exc
            log(f"Camera connection interrupted during {os.path.basename(dest_path)}: {exc}")
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            if reconnect_prompt is not None:
                if not reconnect_prompt(str(exc), attempt+1):
                    raise Cancelled()
            else:
                if attempt >= 7:
                    raise
                if cancel is None:
                    time.sleep(5)
                elif cancel.wait(5):
                    raise Cancelled()
        except RuntimeError as exc:
            if c:
                try: c.close()
                except Exception: pass
            raise
    else:
        raise RuntimeError(f"Download retry limit reached for {remote_path}.")

    if not os.path.exists(part) or os.path.getsize(part) != total:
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

    state = load_state(args.dest, log=print)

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

    print("\n" + T("cli_done", ok=counts["scaricato"], skip=counts["saltato"], err=counts["errore"], dest=args.dest))
    if counts["errore"]:
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\n" + T("cli_interrupted"))