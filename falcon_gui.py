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
import queue
import shutil
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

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


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        cfg = load_config()
        parser = argparse.ArgumentParser(add_help=False)
        parser.add_argument("--dest", default=None)
        parser.add_argument("--suite-config", default=None)
        args, _ = parser.parse_known_args()
        self.suite_config_path = args.suite_config
        if self.suite_config_path:
            global CONFIG_PATH
            CONFIG_PATH = self.suite_config_path
            App._suite_mode = True
            try:
                suite_cfg = json.loads(open(CONFIG_PATH, encoding="utf-8").read())
                cfg = suite_cfg.get("download_gui", {})
            except Exception:
                cfg = {}
        if cfg.get("lang") in falcon_i18n.LANGS:
            falcon_i18n.set_lang(cfg["lang"])

        self.geometry("1000x600")
        self.minsize(780, 420)

        self.dest_var = tk.StringVar(value=args.dest or cfg.get("dest") or fs.DEFAULT_DEST)
        self.days_var = tk.IntVar(value=cfg.get("days", 5))
        self.ip_var = tk.StringVar(value=cfg.get("ip", ""))
        self.rescan_var = tk.BooleanVar(value=False)
        self.lang_var = tk.StringVar(value=LANG_NAMES[falcon_i18n.LANG])
        self.status_var = tk.StringVar(value=T("hint"))
        self.file_var = tk.StringVar(value="")

        self.events = queue.Queue()
        self.cancel = threading.Event()
        self.worker = None
        self.busy = False
        self.camera_ip = None
        self.video_list = []  # video trovati dall'ultima ricerca
        self.videos = {}      # id riga -> dati del video

        self._build()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(100, self._poll)

    # ------------------------------------------------------------------ UI
    def _build(self):
        self.title(T("title"))
        pad = {"padx": 6, "pady": 4}
        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        top.columnconfigure(1, weight=1)

        ttk.Label(top, text=T("dest")).grid(row=0, column=0, sticky="w", **pad)
        ttk.Entry(top, textvariable=self.dest_var).grid(row=0, column=1, columnspan=6, sticky="ew", **pad)
        ttk.Button(top, text=T("browse"), command=self._browse).grid(row=0, column=7, **pad)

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

        buttons = ttk.Frame(self, padding=(8, 0))
        buttons.pack(fill="x")
        self.btn_search = ttk.Button(buttons, text=T("btn_search"), command=self._search)
        self.btn_all = ttk.Button(buttons, text=T("btn_missing"), command=lambda: self._download(False))
        self.btn_sel = ttk.Button(buttons, text=T("btn_selected"), command=lambda: self._download(True))
        self.btn_stop = ttk.Button(buttons, text=T("btn_stop"), command=self._stop)
        self.btn_open = ttk.Button(buttons, text=T("btn_open"), command=self._open_dest)
        for b in (self.btn_search, self.btn_all, self.btn_sel, self.btn_stop):
            b.pack(side="left", padx=4, pady=6)
        self.btn_open.pack(side="right", padx=4, pady=6)

        mid = ttk.Frame(self, padding=(8, 0))
        mid.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(mid, columns=[c[0] for c in COLUMNS], show="headings", selectmode="extended")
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
        ttk.Label(bottom, textvariable=self.file_var).pack(fill="x")
        self.bar_file = ttk.Progressbar(bottom, maximum=1000)
        self.bar_file.pack(fill="x", pady=(2, 6))
        self.bar_total = ttk.Progressbar(bottom, maximum=1000)
        self.bar_total.pack(fill="x", pady=(0, 6))
        ttk.Label(bottom, textvariable=self.status_var).pack(fill="x")

        self._set_busy(self.busy)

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
        self.lang_box.configure(state="disabled" if busy else "readonly")

    def _browse(self):
        start = self.dest_var.get()
        path = filedialog.askdirectory(initialdir=start if os.path.isdir(start) else os.path.expanduser("~"),
                                       title=T("choose_dest"))
        if path:
            self.dest_var.set(os.path.normpath(path))

    def _open_dest(self):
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
        cfg.update({"dest": dest, "days": days, "ip": ip})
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
        except (OSError, RuntimeError, http.client.HTTPException) as e:
            self.events.put(("status", T("error_msg", err=e)))
        finally:
            self.events.put(("idle",))

    def _stop(self):
        self.cancel.set()
        self.status_var.set(T("stopping"))

    def _search(self):
        settings = self._settings()
        if settings:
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
        put(("status", T("searching")))
        state = fs.load_state(dest)
        ip = fs.find_camera(state, forced_ip, log=lambda m: put(("status", m)), days=days)
        if not ip:
            # Remove any stale cached address so a failed search never pins the next attempt.
            state.pop("ip", None)
            fs.save_state(dest, state)
            put(("status", T("not_found")))
            return
        self.camera_ip = ip
        state["ip"] = ip
        fs.save_state(dest, state)

        put(("status", T("found_looking_days", ip=ip)))
        found = fs.find_days(ip, days)
        if not found:
            put(("videos", []))
            put(("status", T("no_recordings", days=days)))
            return

        today = dt.date.today().strftime("%Y%m%d")
        videos, matches = [], {}
        for n, day in enumerate(found):
            if self.cancel.is_set():
                raise fs.Cancelled()
            cached = state["days"].get(day)
            if cached is not None and not rescan and day != today and all(isinstance(v, dict) and "data_files" in v for v in cached):
                day_videos = fs.sanitize_all(cached, day)
            else:
                def progress(d, fraction, n=n):
                    put(("scan", d, (n + fraction) / len(found)))
                day_videos = [v for v in fs.scan_day(
                    ip, day, progress=progress, cancel=self.cancel) if v]
                state["days"][day] = day_videos
                fs.save_state(dest, state)
            videos += day_videos
        for v in videos:
            m = fs.match_info(ip, v.get("match_id"), matches)
            v["match"] = m["MatchInfo"].get("MatchName", "") if m else ""
            v["match_json"] = m
        put(("videos", videos))
        total = sum(v["size"] or 0 for v in videos)
        put(("status", T("summary", n=len(videos), size=fs.human(total)) + "."))

    def _download_worker(self, dest, rows):
        put = self.events.put
        ip = self.camera_ip
        sizes = [self.videos[r]["size"] or 0 for r in rows]
        grand, before = sum(sizes) or 1, 0
        ok = errors = 0
        for i, row in enumerate(rows):
            if self.cancel.is_set():
                raise fs.Cancelled()
            v = self.videos[row]
            target = os.path.join(dest, v["file"])
            put(("row", row, T("st_running"), ""))

            def progress(have, total, speed, v=v, i=i, before=before):
                put(("progress", v["file"], i + 1, len(rows), have, total, speed, (before + have) / grand))

            try:
                fs.download(ip, f"/{v['day']}/{v['file']}", target, progress=progress, cancel=self.cancel,
                            log=lambda m: put(("status", m.strip())))
                for sidecar in v.get("data_files", []):
                    if self.cancel.is_set():
                        raise fs.Cancelled()
                    put(("status", f"Downloading .data/{sidecar}"))
                    fs.download(ip, f"/{v['day']}/.data/{sidecar}",
                                os.path.join(dest, ".data", sidecar),
                                progress=progress, cancel=self.cancel,
                                log=lambda m: put(("status", m.strip())))
            except fs.Cancelled:
                put(("row", row, T("st_stopped"), ""))
                raise
            except (OSError, RuntimeError, http.client.HTTPException) as e:
                errors += 1
                put(("row", row, T("st_error", err=e), "error"))
                before += sizes[i]
                continue
            if v.get("match_json"):
                with open(os.path.join(dest, f"{v['match_id']}.match.json"), "w", encoding="utf-8") as f:
                    json.dump(v["match_json"], f, indent=1, ensure_ascii=False)
            ok += 1
            before += sizes[i]
            put(("row", row, T("st_done"), "done"))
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
        elif kind == "idle":
            self._set_busy(False)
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
        elif kind == "progress":
            _, name, idx, count, have, total, speed, overall = ev
            eta = (total - have) / speed if speed else 0
            self.file_var.set(f"[{idx}/{count}] {name}   {fs.human(have)} / {fs.human(total)}"
                              f"   {speed / 1e6:.1f} MB/s   {T('remaining', m=int(eta // 60), s=int(eta % 60))}")
            self.bar_file["value"] = have * 1000 / total if total else 0
            self.bar_total["value"] = overall * 1000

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
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
