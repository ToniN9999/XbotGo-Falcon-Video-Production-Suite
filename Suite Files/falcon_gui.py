#!/usr/bin/env python3
"""Interfaccia grafica per scaricare i video dalla XbotGo Falcon via Wi-Fi.

Funziona su Windows e Linux con il solo Python (tkinter).
Su Linux tkinter va installato a parte: sudo apt install python3-tk
La lingua (italiano o inglese) segue quella del sistema e si cambia dalla finestra.
"""
import datetime as dt
import argparse
import http.client
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import threading
import traceback
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from lucide_icons import tk_photo_image

import falcon_i18n
import falcon_sync as fs
from falcon_i18n import T

CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".falcon_sync_gui.json")
LANG_NAMES = {"it": "Italiano", "en": "English"}
COLUMNS = (
    ("day", "col_day", 90, "center"),
    ("time", "col_time", 70, "center"),
    ("file", "col_file", 260, "w"),
    ("size", "col_size", 90, "e"),
    ("duration", "col_duration", 70, "e"),
    ("match", "col_match", 200, "w"),
    ("status", "col_status", 150, "w"),
)


def load_config():
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            data = json.load(f)
        if getattr(App, "_suite_mode", False):
            return data.get("download_gui", {}) if isinstance(data, dict) else {}
        return data
    except (OSError, ValueError):
        return {}


def save_config(cfg):
    try:
        if getattr(App, "_suite_mode", False):
            try:
                with open(CONFIG_PATH, encoding="utf-8") as f:
                    data = json.load(f)
            except (OSError, ValueError):
                data = {}
            data["download_gui"] = cfg
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        else:
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=1)
    except OSError:
        pass


class App(ttk.Frame):
    """Falcon downloader UI, usable standalone or embedded in the main suite."""
    def __init__(self, master=None, *, suite_config_path=None, destination_provider=None,
                 on_download_complete=None, on_log=None):
        self._owns_root = master is None
        if self._owns_root:
            master = tk.Tk()
        self.root = master.winfo_toplevel()
        super().__init__(master)
        self._icon_images = {}
        self._icon_color = "#526b84"
        if self._owns_root:
            self.pack(fill="both", expand=True)
        self.destination_provider = destination_provider
        self.on_download_complete = on_download_complete
        self.on_log = on_log

        parser = argparse.ArgumentParser(add_help=False)
        parser.add_argument("--dest", default=None)
        parser.add_argument("--suite-config", default=None)
        args, _ = parser.parse_known_args() if self._owns_root else (argparse.Namespace(dest=None, suite_config=None), [])
        self.suite_config_path = str(suite_config_path or args.suite_config or "")
        if self.suite_config_path:
            global CONFIG_PATH
            CONFIG_PATH = self.suite_config_path
            App._suite_mode = True
            try:
                suite_cfg = json.loads(open(CONFIG_PATH, encoding="utf-8").read())
                cfg = suite_cfg.get("download_gui", {})
            except Exception:
                cfg = {}
        else:
            cfg = load_config()
        if cfg.get("lang") in falcon_i18n.LANGS:
            falcon_i18n.set_lang(cfg["lang"])

        if self._owns_root:
            self.root.geometry("1000x600")
            self.root.minsize(780, 420)

        self.dest_var = tk.StringVar(master=self, value=args.dest or cfg.get("dest") or fs.DEFAULT_DEST)
        self.days_var = tk.IntVar(master=self, value=cfg.get("days", 5))
        self.ip_var = tk.StringVar(master=self, value=cfg.get("ip", ""))
        self.rescan_var = tk.BooleanVar(master=self, value=bool(cfg.get("rescan", False)))
        self.lang_var = tk.StringVar(master=self, value=LANG_NAMES[falcon_i18n.LANG])
        self.status_var = tk.StringVar(master=self, value=T("hint"))
        self.file_var = tk.StringVar(master=self, value="")

        self.events = queue.Queue()
        self.cancel = threading.Event()
        self.worker = None
        self.busy = False
        self.camera_ip = None
        self.video_list = []  # video trovati dall'ultima ricerca
        self.videos = {}      # id riga -> dati del video

        self._build()
        if self._owns_root:
            self.root.protocol("WM_DELETE_WINDOW", self._on_close)
            self.root.title(T("title"))
        self.after(100, self._poll)

    def _tk_icon(self, name, size=17):
        key = (name, size, self._icon_color)
        if key not in self._icon_images:
            self._icon_images[key] = tk_photo_image(self, name, size=size, color=self._icon_color)
        return self._icon_images[key]

    def _icon_button(self, parent, icon_name, **kwargs):
        image = self._tk_icon(icon_name, 17)
        if image is not None:
            kwargs["image"] = image
            kwargs["compound"] = "left"
        button = ttk.Button(parent, **kwargs)
        button._lucide_icon_name = icon_name
        button._lucide_icon_size = 17
        return button

    def _icon_label(self, parent, text, icon_name, size=17, **kwargs):
        image = self._tk_icon(icon_name, size)
        if image is not None:
            kwargs["image"] = image
            kwargs["compound"] = "left"
        label = ttk.Label(parent, text=text, **kwargs)
        label._lucide_icon_name = icon_name
        label._lucide_icon_size = size
        return label

    def set_icon_color(self, color):
        """Refresh embedded downloader icons after the parent suite changes theme."""
        self._icon_color = color
        def refresh(widget):
            name = getattr(widget, "_lucide_icon_name", None)
            size = getattr(widget, "_lucide_icon_size", 17)
            if name:
                image = self._tk_icon(name, size)
                if image is not None:
                    try:
                        widget.configure(image=image, compound="left")
                    except tk.TclError:
                        pass
            for child in widget.winfo_children():
                refresh(child)
        refresh(self)

    # ------------------------------------------------------------------ UI
    def _build(self):
        if self._owns_root:
            self.root.title(T("title"))
        pad = {"padx": 6, "pady": 4}
        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        top.columnconfigure(1, weight=1)

        if self.destination_provider is None:
            ttk.Label(top, text=T("dest")).grid(row=0, column=0, sticky="w", **pad)
            ttk.Entry(top, textvariable=self.dest_var).grid(row=0, column=1, columnspan=6, sticky="ew", **pad)
            self._icon_button(top, "folder-open", text=T("browse"), command=self._browse).grid(row=0, column=7, **pad)
            ttk.Label(top, text=T("days_back")).grid(row=1, column=0, sticky="w", **pad)
            ttk.Spinbox(top, from_=1, to=730, width=6, textvariable=self.days_var).grid(row=1, column=1, sticky="w", **pad)
            ttk.Label(top, text=T("camera_ip")).grid(row=1, column=2, sticky="e", **pad)
            ttk.Entry(top, textvariable=self.ip_var, width=16).grid(row=1, column=3, sticky="w", **pad)
            ttk.Checkbutton(top, text=T("rescan"), variable=self.rescan_var).grid(row=1, column=4, sticky="w", **pad)
            ttk.Label(top, text=T("language")).grid(row=1, column=5, sticky="e", **pad)
            self.lang_box = ttk.Combobox(top, textvariable=self.lang_var, values=list(LANG_NAMES.values()),
                                         state="readonly", width=9)
            self.lang_box.grid(row=1, column=6, columnspan=2, sticky="w", **pad)
            self.lang_box.bind("<<ComboboxSelected>>", self._change_lang)
        else:
            ttk.Label(top, text="Download destination (the match folder's Raw Files directory)",
                      font=("Segoe UI", 9, "bold")).grid(row=0, column=0, sticky="w", **pad)
            ttk.Entry(top, textvariable=self.dest_var, state="readonly").grid(
                row=0, column=1, columnspan=7, sticky="ew", **pad)

        buttons = ttk.Frame(self, padding=(8, 0))
        buttons.pack(fill="x")
        self.btn_search = self._icon_button(buttons, "search", text=T("btn_search"), command=self._search)
        self.btn_all = self._icon_button(buttons, "download", text=T("btn_missing"), command=lambda: self._download(False))
        self.btn_sel = self._icon_button(buttons, "list-checks", text=T("btn_selected"), command=lambda: self._download(True))
        self.btn_stop = self._icon_button(buttons, "circle-stop", text=T("btn_stop"), command=self._stop)
        self.btn_open = self._icon_button(buttons, "folder-open", text=T("btn_open"), command=self._open_dest)
        for b in (self.btn_search, self.btn_all, self.btn_sel, self.btn_stop):
            b.pack(side="left", padx=4, pady=6)
        self.btn_open.pack(side="right", padx=4, pady=6)

        mid = ttk.Frame(self, padding=(8, 0))
        mid.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(mid, columns=[c[0] for c in COLUMNS], show="headings", selectmode="extended", height=6)
        for key, title, width, anchor in COLUMNS:
            self.tree.heading(key, text=T(title))
            self.tree.column(key, width=width, anchor=anchor, stretch=key in ("file", "match"))
        scroll = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.tag_configure("done", foreground="#2e7d32")
        self.tree.tag_configure("error", foreground="#c62828")

        bottom = ttk.Frame(self, padding=8)
        bottom.pack(fill="x")
        self._icon_label(bottom, "Camera discovery progress", "wifi").pack(anchor="w")
        self.discovery_var = tk.StringVar(master=self, value="Not searching")
        ttk.Label(bottom, textvariable=self.discovery_var).pack(anchor="w")
        self.bar_discovery = ttk.Progressbar(bottom, maximum=1000)
        self.bar_discovery.pack(fill="x", pady=(2, 5))
        ttk.Label(bottom, textvariable=self.file_var).pack(fill="x")
        self._icon_label(bottom, "Current file transfer progress", "download").pack(anchor="w", pady=(3, 0))
        self.bar_file = ttk.Progressbar(bottom, maximum=1000)
        self.bar_file.pack(fill="x", pady=(2, 5))
        self._icon_label(bottom, "Overall selected video progress (MP4 files)", "file-video").pack(anchor="w")
        self.bar_total = ttk.Progressbar(bottom, maximum=1000)
        self.bar_total.pack(fill="x", pady=(2, 5))
        ttk.Label(bottom, textvariable=self.status_var, wraplength=1100).pack(fill="x")

        self._set_busy(self.busy)

    def save_settings(self, show_confirmation=True):
        """Persist downloader preferences in the suite's download_gui config section."""
        try:
            days = max(1, int(self.days_var.get()))
        except (tk.TclError, ValueError):
            messagebox.showerror("Invalid setting", "Days back must be a whole number from 1 to 730.", parent=self.root)
            return False
        cfg = load_config()
        cfg.update({"days": min(730, days), "ip": self.ip_var.get().strip(),
                    "rescan": bool(self.rescan_var.get()),
                    "lang": next((code for code, label in LANG_NAMES.items() if label == self.lang_var.get()), falcon_i18n.LANG)})
        save_config(cfg)
        if show_confirmation:
            messagebox.showinfo("Settings saved", "Camera Download settings have been saved.", parent=self.root)
        return True

    def _change_lang(self, _event=None):
        chosen = next(code for code, name in LANG_NAMES.items() if name == self.lang_var.get())
        if chosen == falcon_i18n.LANG:
            return
        falcon_i18n.set_lang(chosen)
        cfg = load_config()
        cfg["lang"] = chosen
        save_config(cfg)
        for child in self.winfo_children():
            child.destroy()
        self._build()
        self._fill(self.video_list)
        if self.video_list:
            total = sum(v["size"] or 0 for v in self.video_list)
            self.status_var.set(T("summary", n=len(self.video_list), size=fs.human(total)) + ".")
        else:
            self.status_var.set(T("hint"))

    def _set_busy(self, busy):
        self.busy = busy
        has_videos = bool(self.videos)
        self.btn_search.configure(state="disabled" if busy else "normal")
        self.btn_all.configure(state="normal" if has_videos and not busy else "disabled")
        self.btn_sel.configure(state="normal" if has_videos and not busy else "disabled")
        self.btn_stop.configure(state="normal" if busy else "disabled")
        if hasattr(self, "lang_box"):
            self.lang_box.configure(state="disabled" if busy else "readonly")

    def _browse(self):
        start = self.dest_var.get()
        path = filedialog.askdirectory(initialdir=start if os.path.isdir(start) else os.path.expanduser("~"),
                                       title=T("choose_dest"))
        if path:
            self.dest_var.set(os.path.normpath(path))

    def _open_dest(self):
        if self.destination_provider is not None:
            supplied = self.destination_provider()
            if not supplied:
                return
            self.dest_var.set(os.path.normpath(os.fspath(supplied)))
        dest = self.dest_var.get().strip()
        if not os.path.isdir(dest):
            messagebox.showinfo(T("dlg_folder"), T("no_folder_yet"))
            return
        if os.name == "nt":
            os.startfile(dest)
        else:
            subprocess.Popen(["xdg-open", dest])

    def _settings(self):
        """Legge e valida i campi; restituisce None se non validi."""
        if self.destination_provider is not None:
            supplied = self.destination_provider()
            if not supplied:
                return None
            dest = os.path.normpath(os.fspath(supplied))
            self.dest_var.set(dest)
        else:
            dest = self.dest_var.get().strip()
        if not dest:
            messagebox.showerror(T("dlg_dest"), T("need_dest"))
            return None
        try:
            days = max(1, int(self.days_var.get()))
        except (tk.TclError, ValueError):
            messagebox.showerror(T("dlg_days"), T("bad_days"))
            return None
        try:
            os.makedirs(dest, exist_ok=True)
        except OSError as e:
            messagebox.showerror(T("dlg_dest"), T("cant_create", err=e))
            return None
        ip = self.ip_var.get().strip()
        cfg = load_config()
        cfg.update({"dest": dest, "days": days, "ip": ip, "rescan": bool(self.rescan_var.get())})
        save_config(cfg)
        return dest, days, ip or None

    # ------------------------------------------------------------- azioni
    def _start(self, target, *args):
        self.cancel.clear()
        self._set_busy(True)
        self.worker = threading.Thread(target=self._guard, args=(target,) + args, daemon=True)
        self.worker.start()

    def _guard(self, target, *args):
        try:
            target(*args)
        except fs.Cancelled:
            self.events.put(("status", T("stopped_msg")))
        except Exception as e:
            self.events.put(("log", "ERROR", f"Downloader operation failed: {e}\n{traceback.format_exc()}"))
            self.events.put(("status", T("error_msg", err=e)))
        finally:
            self.events.put(("idle",))

    def _stop(self):
        self.cancel.set()
        self.status_var.set(T("stopping"))

    def _search(self):
        settings = self._settings()
        if settings:
            # A new search must never inherit completed scan/download bars.
            self.discovery_var.set("Preparing camera search...")
            self.bar_discovery["value"] = 0
            self.file_var.set("")
            self.bar_file["value"] = 0
            self.bar_total["value"] = 0
            self.status_var.set("Starting Falcon camera search...")
            self._start(self._search_worker, *settings, self.rescan_var.get())

    def _download(self, only_selected):
        settings = self._settings()
        if not settings:
            return
        dest = settings[0]
        rows = list(self.tree.selection()) if only_selected else [
            r for r in self.tree.get_children() if not self._present(dest, self.videos[r])]
        if not rows:
            self.status_var.set(T("select_one") if only_selected else T("nothing_to_do"))
            return
        need = sum(self.videos[r]["size"] or 0 for r in rows if not self._present(dest, self.videos[r]))
        try:
            free = shutil.disk_usage(dest).free
        except OSError:
            free = None
        if free is not None and need > free:
            messagebox.showerror(T("dlg_space"), T("no_space", need=fs.human(need), free=fs.human(free)))
            return
        self._start(self._download_worker, dest, rows)

    # ---------------------------------------------- lavoro in background
    def _search_worker(self, dest, days, forced_ip, rescan):
        put = self.events.put
        put(("status", "Starting Falcon camera search..."))
        put(("log", "INFO", f"Camera search started: destination={dest}; days_back={days}; camera_ip={forced_ip or 'automatic discovery'}; rescan={rescan}"))
        state = fs.load_state(dest, log=lambda m: put(("log", "INFO", m)))
        ip = fs.find_camera(
            state, forced_ip,
            log=lambda m: put(("log", "INFO", m)),
            days=days,
            progress=lambda checked, total, complete=False: put(("discovery", checked, total, complete)),
            cancel=self.cancel,
        )
        if not ip:
            # Remove any stale cached address so a failed search never pins the next attempt.
            state.pop("ip", None)
            fs.save_state(dest, state)
            put(("log", "ERROR", "Falcon discovery failed: no compatible HTTP service was found on the detected local IPv4 networks."))
            put(("status", T("not_found")))
            return
        if self.cancel.is_set():
            raise fs.Cancelled()
        self.camera_ip = ip
        put(("log", "INFO", f"Falcon camera identified at {ip}. Beginning recording date-folder discovery."))
        state["ip"] = ip
        fs.save_state(dest, state)

        put(("status", T("found_looking_days", ip=ip)))
        found = fs.find_days(ip, days, log=lambda m: put(("log", "INFO", m)), cancel=self.cancel)
        if not found:
            put(("videos", []))
            put(("log", "WARNING", f"Falcon responded at {ip}, but no recording date folders were detected in the last {days} calendar day(s). Review the HTTP date-folder responses above; if they are all 404, verify the camera's clock and recording dates."))
            put(("status", T("no_recordings", days=days) + f" Camera detected at {ip}; see Logs for HTTP folder responses."))
            return
        put(("log", "INFO", f"Found recording date folders: {', '.join(found)}"))

        today = dt.date.today().strftime("%Y%m%d")
        videos, matches = [], {}
        for n, day in enumerate(found):
            if self.cancel.is_set():
                raise fs.Cancelled()
            cached = state["days"].get(day)
            if cached is not None and not rescan and day != today and all(isinstance(v, dict) and "data_files" in v for v in cached):
                put(("log", "INFO", f"Using cached scan results for {day}: {len(cached)} recording(s)."))
                day_videos = fs.sanitize_all(cached, day)
            else:
                put(("log", "INFO", f"Scanning Falcon recording metadata for {day} (timestamp search across the day)."))
                def progress(d, fraction, n=n):
                    put(("scan", d, (n + fraction) / len(found)))
                day_videos = [v for v in fs.scan_day(
                    ip, day, progress=progress, cancel=self.cancel,
                    diagnostic_callback=lambda message: put(("log", "INFO", message))) if v]
                state["days"][day] = day_videos
                fs.save_state(dest, state)
                put(("log", "INFO", f"Metadata scan for {day} completed: {len(day_videos)} video(s) identified."))
            videos += day_videos
        for v in videos:
            m = fs.match_info(ip, v.get("match_id"), matches)
            v["match"] = m["MatchInfo"].get("MatchName", "") if m else ""
            v["match_json"] = m  # kept in memory for the list only; no local copy is required
            # Remove the redundant local metadata copy written by older downloader builds.
            match_id=v.get("match_id")
            if match_id:
                legacy_match_json=Path(dest)/f"{match_id}.match.json"
                if legacy_match_json.is_file():
                    try:
                        legacy_match_json.unlink()
                        put(("log","INFO",f"Removed obsolete match metadata copy: {legacy_match_json.name}"))
                    except OSError as exc:
                        put(("log","WARNING",f"Could not remove obsolete match metadata copy {legacy_match_json.name}: {exc}"))
        put(("videos", videos))
        total = sum(v["size"] or 0 for v in videos)
        put(("status", T("summary", n=len(videos), size=fs.human(total)) + "."))

    def _download_worker(self, dest, rows):
        put = self.events.put
        ip = self.camera_ip
        sizes = [self.videos[r]["size"] or 0 for r in rows]
        grand, before = sum(sizes) or 1, 0
        ok = errors = 0
        completed_files = []
        for i, row in enumerate(rows):
            if self.cancel.is_set():
                raise fs.Cancelled()
            v = self.videos[row]
            target = os.path.join(dest, v["file"])
            put(("row", row, T("st_running"), ""))
            put(("file_start", v["file"], i + 1, len(rows)))

            def reconnect_prompt(reason, attempt, filename):
                response=threading.Event()
                choice={"retry":False}
                put(("reconnect_prompt", filename, str(reason), attempt, response, choice))
                while not response.wait(0.2):
                    if self.cancel.is_set():
                        return False
                return bool(choice.get("retry"))

            def progress(have, total, speed, v=v, i=i, before=before, aggregate=True):
                # The overall bar tracks the selected MP4 files only; sidecars
                # have their own current-file progress but are not in the MP4 byte total.
                overall=(before + have) / grand if aggregate else before / grand
                put(("progress", v["file"], i + 1, len(rows), have, total, speed, overall))

            try:
                fs.download(ip, f"/{v['day']}/{v['file']}", target, progress=progress, cancel=self.cancel,
                            log=lambda m: put(("status", m.strip())),
                            reconnect_prompt=lambda reason, attempt: reconnect_prompt(reason, attempt, v["file"]))
                for sidecar in v.get("data_files", []):
                    if self.cancel.is_set():
                        raise fs.Cancelled()
                    put(("status", f"Downloading .data/{sidecar}"))
                    put(("file_start", f".data/{sidecar}", i + 1, len(rows)))
                    sidecar_progress=lambda have,total,speed,filename=sidecar,v=v,i=i,before=before: progress(have,total,speed,v,i,before,False)
                    fs.download(ip, f"/{v['day']}/.data/{sidecar}",
                                os.path.join(dest, ".data", sidecar),
                                progress=sidecar_progress, cancel=self.cancel,
                                log=lambda m: put(("status", m.strip())),
                                reconnect_prompt=lambda reason, attempt, filename=sidecar: reconnect_prompt(reason, attempt, filename))
            except fs.Cancelled:
                put(("row", row, T("st_stopped"), ""))
                raise
            except (OSError, RuntimeError, http.client.HTTPException) as e:
                errors += 1
                put(("row", row, T("st_error", err=e), "error"))
                before += sizes[i]
                continue
            ok += 1
            completed_files.append(target)
            before += sizes[i]
            put(("overall", min(1.0, before / grand)))
            put(("row", row, T("st_done"), "done"))
        put(("download_complete", dest, completed_files, errors))
        if errors:
            put(("status", T("finished_err", ok=ok, dest=dest, err=errors)))
        else:
            put(("status", T("finished", ok=ok, dest=dest)))

    # ------------------------------------------------ eventi dal worker
    def _present(self, dest, v):
        path = os.path.join(dest, v["file"])
        video_ok = os.path.exists(path) and (not v.get("size") or os.path.getsize(path) == v["size"])
        data_ok = all(os.path.exists(os.path.join(dest, ".data", n))
                      for n in v.get("data_files", []))
        return video_ok and data_ok

    def _poll(self):
        try:
            while True:
                self._handle(self.events.get_nowait())
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def _handle(self, ev):
        kind = ev[0]
        if kind == "status":
            self.status_var.set(ev[1])
            if callable(self.on_log):
                self.on_log("INFO", f"Camera Download: {ev[1]}")
        elif kind == "log":
            if callable(self.on_log):
                self.on_log(ev[1], f"Camera Download: {ev[2]}")
        elif kind == "idle":
            self._set_busy(False)
        elif kind == "discovery":
            _, checked, total, complete = ev
            self.bar_discovery["value"] = (1000 if complete else (checked / total * 1000 if total else 0))
            if complete and checked < total:
                self.discovery_var.set(f"Falcon found — checked {checked} of {total} addresses; remaining addresses skipped")
            else:
                self.discovery_var.set(f"Checking network addresses: {checked} / {total} ({checked / total * 100:.0f}%)" if total else "No network addresses to check")
        elif kind == "scan":
            self.file_var.set(T("scanning_day", day=ev[1]))
            self.bar_file["value"] = 0
            self.bar_total["value"] = ev[2] * 1000
        elif kind == "videos":
            self.video_list = ev[1]
            self._fill(ev[1])
        elif kind == "row":
            _, row, text, tag = ev
            self.tree.set(row, "status", text)
            self.tree.item(row, tags=(tag,) if tag else ())
        elif kind == "file_start":
            _, name, idx, count = ev
            self.file_var.set(f"[{idx}/{count}] {name}")
            self.bar_file["value"] = 0
        elif kind == "download_complete":
            if callable(self.on_download_complete):
                self.on_download_complete(ev[1], ev[2], errors=(ev[3] if len(ev) > 3 else 0))
        elif kind == "reconnect_prompt":
            self._show_reconnect_prompt(*ev[1:])
        elif kind == "overall":
            self.bar_total["value"] = max(0.0,min(1.0,float(ev[1]))) * 1000
        elif kind == "progress":
            _, name, idx, count, have, total, speed, overall = ev
            eta = (total - have) / speed if speed else 0
            self.file_var.set(f"[{idx}/{count}] {name}   {fs.human(have)} / {fs.human(total)}"
                              f"   {speed / 1e6:.1f} MB/s   {T('remaining', m=int(eta // 60), s=int(eta % 60))}")
            self.bar_file["value"] = have * 1000 / total if total else 0
            self.bar_total["value"] = overall * 1000

    def _show_reconnect_prompt(self, filename, reason, attempt, response, choice):
        """Ask the user whether to retry after the Falcon becomes unreachable."""
        win=tk.Toplevel(self.root)
        win.title("Falcon connection interrupted")
        win.transient(self.root)
        win.resizable(False,False)
        win.grab_set()
        body=ttk.Frame(win,padding=18); body.pack(fill="both",expand=True)
        self._icon_label(body,"Camera connection interrupted","triangle-alert",size=22,font=("Segoe UI",12,"bold")).pack(anchor="w",pady=(0,8))
        ttk.Label(body,text=f"The download of {filename} was interrupted.\n\nCheck that the Falcon is powered on, close to the Wi-Fi router and connected to the same network.\n\nAttempt: {attempt}\nDetails: {reason}",wraplength=520,justify="left").pack(anchor="w")
        actions=ttk.Frame(body); actions.pack(fill="x",pady=(16,0))
        def finish(retry):
            choice["retry"]=bool(retry)
            if not retry:
                self.cancel.set()
            response.set()
            try: win.grab_release()
            except tk.TclError: pass
            win.destroy()
        self._icon_button(actions,"refresh-cw",text="Try Again",command=lambda:finish(True)).pack(side="left")
        self._icon_button(actions,"circle-x",text="Cancel Download",command=lambda:finish(False)).pack(side="right")
        win.protocol("WM_DELETE_WINDOW",lambda:finish(False))
        win.update_idletasks()
        x=self.root.winfo_rootx()+(self.root.winfo_width()-win.winfo_width())//2
        y=self.root.winfo_rooty()+(self.root.winfo_height()-win.winfo_height())//2
        win.geometry(f"+{x}+{y}")

    def _fill(self, videos):
        self.tree.delete(*self.tree.get_children())
        self.videos = {}
        self.file_var.set("")
        self.bar_file["value"] = self.bar_total["value"] = 0
        dest = self.dest_var.get().strip()
        for v in videos:
            day, name = v["day"], v["file"]
            parts = name.split("_")
            hms = parts[2] if len(parts) > 2 and len(parts[2]) == 6 else ""
            present = self._present(dest, v)
            date = f"{day[6:8]}/{day[4:6]}/{day[:4]}" if falcon_i18n.LANG == "it" else f"{day[:4]}-{day[4:6]}-{day[6:8]}"
            row = self.tree.insert("", "end", values=(
                date,
                f"{hms[:2]}:{hms[2:4]}" if hms else "",
                name,
                fs.human(v["size"] or 0),
                T("minutes", n=f"{v['duration'] / 60:.0f}") if v.get("duration") else "",
                v.get("match", ""),
                T("st_have") if present else T("st_todo"),
            ), tags=("done",) if present else ())
            self.videos[row] = v
        self._set_busy(self.busy)

    def _on_close(self):
        if self.worker and self.worker.is_alive():
            if not messagebox.askyesno(T("dlg_quit"), T("ask_quit")):
                return
            self.cancel.set()
            self.worker.join(timeout=5)
        if self._owns_root:
            self.root.destroy()
        else:
            self.destroy()


if __name__ == "__main__":
    app = App()
    app.root.mainloop()