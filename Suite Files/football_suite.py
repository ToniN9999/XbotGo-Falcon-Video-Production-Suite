#!/usr/bin/env python3
"""Legacy Tkinter production workspace for XbotGO Football Match Production Suite."""
from __future__ import annotations
import importlib.util, json, os, subprocess, sys, threading, shutil, time, tempfile, logging
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from lucide_icons import icon_for_label, tk_photo_image

APP_DIR = Path(__file__).resolve().parent
# In the distributable layout, the launcher and per-user config stay in the
# parent folder while all application files live in "Suite Files".
PROJECT_ROOT = APP_DIR.parent if APP_DIR.name.casefold() == "suite files" else APP_DIR
ROOT = APP_DIR  # Internal Python modules and tools live beside this file.
CONFIG_PATH = PROJECT_ROOT / "football_suite_config.json"
APP_VERSION = "4.1.7"
LOCAL_FFMPEG_BIN = APP_DIR / "tools" / "ffmpeg" / "bin"
if LOCAL_FFMPEG_BIN.is_dir():
    os.environ["PATH"] = str(LOCAL_FFMPEG_BIN) + os.pathsep + os.environ.get("PATH", "")
DEFAULT_CONFIG = {
    "ui_theme": "Light",
    "recording_destination": str(Path.home() / "Videos" / "Football Recordings"),
    "highlights": {"before_seconds": 10, "after_seconds": 3, "highlight_merge_gap_seconds": 8, "output_folder": "Highlights Clips"}
}

def read_config():
    try:
        data=json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return {**DEFAULT_CONFIG, **(data if isinstance(data,dict) else {})}
    except (OSError, ValueError):
        return dict(DEFAULT_CONFIG)

def write_config(data):
    CONFIG_PATH.write_text(json.dumps(data,indent=2),encoding="utf-8")

def load_highlights():
    spec=importlib.util.spec_from_file_location("falcon_highlights", ROOT/"falcon_highlights.py")
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod

def workflow_output_paths(source_video, match_name, highlights_settings=None):
    """Return canonical output paths for a match selected in Match Workflow."""
    video=Path(source_video).expanduser()
    match_root=video.parent.parent if video.parent.name.casefold()=="raw files" else video.parent
    settings=highlights_settings if isinstance(highlights_settings,dict) else {}
    configured=Path(str(settings.get("output_folder","Highlights Clips"))).expanduser()
    clips_dir=configured if configured.is_absolute() else (video.parent/configured).resolve()
    raw_name=str(match_name or "").strip()
    safe_name=Path(raw_name).stem if raw_name else video.stem
    return {
        "video":video,
        "match_root":match_root,
        "clips_dir":clips_dir,
        "combined":match_root/f"Highlights - {safe_name}.mp4",
        "full":match_root/f"Full Match - {safe_name}.mp4",
        "name":safe_name,
    }


def workflow_marker_clip_window(marker_seconds, before_seconds, after_seconds, duration_seconds):
    """Return a marker-centred preview window, clamped to the recording duration."""
    marker=float(marker_seconds)
    before=float(before_seconds)
    after=float(after_seconds)
    duration=float(duration_seconds)
    if before < 0 or after < 0 or duration <= 0:
        raise ValueError("Pre/post values must be non-negative and video duration must be positive.")
    start=max(0.0,marker-before)
    end=min(duration,marker+after)
    if end <= start:
        raise ValueError("The selected marker is outside the usable video duration.")
    return start,end-start


def workflow_config_with_selection(config, after_combined=None):
    """Persist workflow preferences only; active recording and match name are session-only."""
    cfg=dict(config) if isinstance(config,dict) else {}
    current=cfg.get("workflow",{})
    workflow=dict(current) if isinstance(current,dict) else {}
    mode=after_combined if after_combined is not None else workflow.get("after_combined","combined_only")
    if mode not in ("combined_only","combined_then_full"):
        mode="combined_only"
    workflow.pop("source_video",None)
    workflow.pop("match_name",None)
    workflow["after_combined"]=mode
    cfg.pop("camera_match_name",None)
    cfg.pop("video_base_name",None)
    full_match=cfg.get("full_match",{})
    if isinstance(full_match,dict):
        full_match=dict(full_match)
        full_match.pop("video_base_name",None)
        cfg["full_match"]=full_match
    cfg["workflow"]=workflow
    return cfg


def workflow_auto_full_match_enabled(mode):
    """Return whether a successful workflow Combined Highlights export should chain to Full Match."""
    return str(mode or "").strip().casefold() == "combined_then_full"


def workflow_scrollbar_needed(content_height, viewport_height, tolerance=3):
    """Return whether a vertical scrollbar is needed for the current content height.

    A zero-height viewport occurs before Tk has completed laying out a page.
    Treat that as not yet measurable rather than pretending the viewport is one
    pixel tall and displaying a scrollbar prematurely.
    """
    try:
        content=int(content_height)
        viewport=int(viewport_height)
        margin=int(tolerance)
    except (TypeError,ValueError):
        return False
    if content < 0 or viewport <= 0 or margin < 0:
        return False
    return content > viewport + margin


def workflow_mousewheel_units(delta):
    """Convert a Windows/macOS wheel delta to Tk canvas scroll units."""
    try:
        value=float(delta)
    except (TypeError,ValueError):
        return 0
    if value == 0:
        return 0
    steps=max(1,int(round(abs(value)/120.0)))
    return -steps if value > 0 else steps


class Suite(tk.Tk):
    def __init__(self):
        super().__init__()
        self._tk_icon_images = {}
        self.title(f"XbotGO Football Match Production Suite — Legacy workspace v{APP_VERSION}")
        self.log_path = APP_DIR / "logs" / "football_suite.log"
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger("football_suite")
        self.logger.setLevel(logging.INFO)
        self.logger.handlers.clear()
        handler = logging.FileHandler(self.log_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        self.logger.addHandler(handler)
        self.logger.info(f"Application started; version {APP_VERSION}")
        self.geometry("1200x850"); self.minsize(850,600)
        # Start maximised on Windows; retain a sensible resizable fallback elsewhere.
        try:
            self.state("zoomed")
        except tk.TclError:
            self.update_idletasks()
            self.geometry(f"{min(1400, self.winfo_screenwidth())}x{min(900, self.winfo_screenheight())}")
        if not CONFIG_PATH.exists():
            write_config(dict(DEFAULT_CONFIG))
        cfg=read_config()
        hi_cfg=cfg.get("highlights",{})
        self.highlight_before=tk.StringVar(value=str(hi_cfg.get("before_seconds",10)))
        self.highlight_after=tk.StringVar(value=str(hi_cfg.get("after_seconds",3)))
        self.highlight_merge_gap=tk.StringVar(value=str(hi_cfg.get("highlight_merge_gap_seconds",8)))
        self.highlight_output_folder=tk.StringVar(value=str(hi_cfg.get("output_folder","Highlights Clips")))
        self.highlight_track_delta=tk.StringVar(value=str(hi_cfg.get("track_max_match_delta_seconds",0.15)))
        self.highlight_include_start=tk.BooleanVar(value=bool(hi_cfg.get("include_start_marker",False)))
        self.highlight_require_track=tk.BooleanVar(value=bool(hi_cfg.get("require_track_file",True)))
        self.highlight_overwrite=tk.BooleanVar(value=bool(hi_cfg.get("overwrite",False)))
        combined_cfg=cfg.get("combined_highlights",{})
        self.combined_intro1=tk.StringVar(value=str(combined_cfg.get("intro_1","")))
        self.combined_intro2=tk.StringVar(value=str(combined_cfg.get("intro_2","")))
        self.combined_outro=tk.StringVar(value=str(combined_cfg.get("outro","")))
        self.combined_music_file=tk.StringVar(value=str(combined_cfg.get("music_file","")))
        self.combined_music_enabled=tk.BooleanVar(value=bool(combined_cfg.get("music_enabled",False)))
        self.combined_original_audio=tk.BooleanVar(value=bool(combined_cfg.get("original_audio_enabled",True)))
        self.combined_cleanup=tk.BooleanVar(value=bool(combined_cfg.get("delete_clips_after_export",False)))
        self.combined_transition=tk.StringVar(value=str(combined_cfg.get("transition","Cross dissolve")))
        self.combined_transition_seconds=tk.StringVar(value=str(combined_cfg.get("transition_seconds",0.5)))
        self.combined_music_volume=tk.StringVar(value=str(combined_cfg.get("music_volume",0.35)))
        self.combined_music_fade=tk.StringVar(value=str(combined_cfg.get("music_fade_out",5)))
        self.combined_thumbnail_time=tk.StringVar(value=str(combined_cfg.get("thumbnail_time_seconds",1.1)))
        self.combined_video_bitrate=tk.StringVar(value=str(combined_cfg.get("video_bitrate_kbps",27500)))
        self.combined_gpu_encoding=tk.BooleanVar(value=bool(combined_cfg.get("use_gpu_encoding",False)))
        full_cfg=cfg.get("full_match",{})
        self.full_intro1=tk.StringVar(value=str(full_cfg.get("intro_1",combined_cfg.get("intro_1",""))))
        self.full_intro2=tk.StringVar(value=str(full_cfg.get("intro_2",combined_cfg.get("intro_2",""))))
        self.full_outro=tk.StringVar(value=str(full_cfg.get("outro",combined_cfg.get("outro",""))))
        self.full_audio_mode=tk.StringVar(value=str(full_cfg.get("audio_mode","none")))
        self.full_music_file=tk.StringVar(value=str(full_cfg.get("music_file","")))
        self.full_music_volume=tk.StringVar(value=str(full_cfg.get("music_volume",0.35)))
        self.full_thumbnail_time=tk.StringVar(value=str(full_cfg.get("thumbnail_time_seconds",1.1)))
        self.full_preset=tk.StringVar(value=str(full_cfg.get("preset","veryfast")))
        self.full_crf=tk.StringVar(value=str(full_cfg.get("crf",18)))
        self.full_export_mode=tk.StringVar(value=("YouTube Optimised" if str(full_cfg.get("export_mode","youtube_optimised")).lower()=="youtube_optimised" else "Original Quality"))
        self.full_youtube_bitrate=tk.StringVar(value=str(full_cfg.get("youtube_bitrate_kbps",27700)))
        # Full Match selection is independent of the Highlight Generation tab.
        self.full_video=tk.StringVar(value=str(full_cfg.get("source_video","")))
        self.full_video_base_name=tk.StringVar(value="")
        self.dest=tk.StringVar(value=cfg["recording_destination"])
        self.match_name=tk.StringVar(value="")
        self.video_base_name=tk.StringVar(value="")
        self.match_folder=None
        workflow_cfg=cfg.get("workflow",{}) if isinstance(cfg.get("workflow",{}),dict) else {}
        after_combined=str(workflow_cfg.get("after_combined","combined_only"))
        if after_combined not in ("combined_only","combined_then_full"):
            after_combined="combined_only"
        self.workflow_after_combined=tk.StringVar(value=after_combined)
        self._workflow_auto_full_match_pending=False
        self.video=tk.StringVar(value="")
        self.ui_theme=tk.StringVar(value=str(cfg.get("ui_theme","Light")).title())
        if self.ui_theme.get() not in ("Light","Dark"):
            self.ui_theme.set("Light")
        self.status=tk.StringVar(value="Ready")
        self.clip_status=tk.StringVar(value="Ready to preview and generate highlight clips.")
        self.clip_elapsed=tk.StringVar(value="Elapsed: 00:00")
        self.clip_eta=tk.StringVar(value="Remaining: estimating…")
        self.clip_progress=tk.DoubleVar(value=0); self.overall_progress=tk.DoubleVar(value=0)
        self.make_btn=None
        self.export_btn=None
        self.downloader_panel=None
        self.export_progress=tk.DoubleVar(value=0)
        self.export_status=tk.StringVar(value="Ready to export combined highlights.")
        self.full_progress=tk.DoubleVar(value=0)
        self.full_status=tk.StringVar(value="Ready to export the full match.")
        self.full_detail=tk.StringVar(value="")
        self.full_elapsed=tk.StringVar(value="Elapsed: 00:00")
        self.full_eta=tk.StringVar(value="Remaining: estimating…")
        self.preview_jobs=[]
        self._highlight_started_at=None
        self.clip_cancel = threading.Event()
        self.combined_cancel = threading.Event()
        self.full_cancel = threading.Event()
        self._last_combined_logged_pct = -1
        self._workflow_pipeline_active = False
        self._workflow_force_clip_overwrite = False
        self._full_timer_running=False
        self.export_elapsed=tk.StringVar(value="Elapsed: 00:00")
        self.export_eta=tk.StringVar(value="Remaining: estimating…")
        self._build()
        self.video.trace_add("write", self._workflow_selection_changed)
        self.video_base_name.trace_add("write", self._workflow_selection_changed)
        self.protocol("WM_DELETE_WINDOW", self._on_app_close)
        self._workflow_refresh()

    def _tk_icon(self, name, size=17):
        if not name:
            return None
        theme = self.ui_theme.get().strip().title() if hasattr(self, "ui_theme") else "Light"
        color = "#dbe5f5" if theme == "Dark" else "#405b78"
        cache_key = (name, size, color)
        if cache_key not in self._tk_icon_images:
            self._tk_icon_images[cache_key] = tk_photo_image(self, name, size=size, color=color)
        return self._tk_icon_images[cache_key]

    def _icon_button(self, parent, **kwargs):
        """Create a normal ttk button with a shared Lucide icon when available."""
        text = kwargs.get("text", "")
        icon_name = kwargs.pop("icon", None) or icon_for_label(text)
        image = self._tk_icon(icon_name, 17) if icon_name else None
        if image is not None:
            kwargs["image"] = image
            kwargs.setdefault("compound", "left")
        button = ttk.Button(parent, **kwargs)
        if icon_name:
            button._lucide_icon_name = icon_name
            button._lucide_icon_size = 17
        return button

    def _icon_label(self, parent, text, icon_name, size=20, **kwargs):
        image = self._tk_icon(icon_name, size)
        if image is not None:
            kwargs["image"] = image
            kwargs["compound"] = "left"
        label = ttk.Label(parent, text=text, **kwargs)
        label._lucide_icon_name = icon_name
        label._lucide_icon_size = size
        return label

    def _refresh_lucide_icons(self):
        """Rebuild icon images after a Light/Dark theme change."""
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
        notebook = getattr(self, "settings_notebook", None)
        for index, icon_name in enumerate(getattr(self, "settings_tab_icons", [])):
            if notebook is not None:
                image = self._tk_icon(icon_name, 18)
                if image is not None:
                    notebook.tab(index, image=image, compound="left")

    def _tab_icon_options(self, icon_name):
        image = self._tk_icon(icon_name, 18)
        return {"image": image, "compound": "left"} if image is not None else {}

    def _build(self):
        style=ttk.Style(self)
        style.configure("TLabelframe.Label",font=("Segoe UI",10,"bold"))
        shell=ttk.Frame(self)
        shell.pack(fill="both",expand=True)
        sidebar=ttk.Frame(shell,style="Sidebar.TFrame",padding=(12,16))
        sidebar.pack(side="left",fill="y")
        ttk.Label(sidebar,text="XbotGO",style="Brand.TLabel",font=("Segoe UI",17,"bold")).pack(anchor="w",padx=8)
        ttk.Label(sidebar,text="FOOTBALL MATCH PRODUCTION SUITE",style="SidebarMuted.TLabel",font=("Segoe UI",8,"bold")).pack(anchor="w",padx=9,pady=(0,22))
        ttk.Label(sidebar,text="PRODUCTION",style="SidebarMuted.TLabel",font=("Segoe UI",8,"bold")).pack(anchor="w",padx=9,pady=(0,5))
        # Plain frame host: the sidebar is the sole top-level navigation.
        page_host=ttk.Frame(shell)
        page_host.pack(side="left",fill="both",expand=True,padx=(8,12),pady=10)
        page_host.rowconfigure(0,weight=1)
        page_host.columnconfigure(0,weight=1)
        self.info_page=ttk.Frame(page_host,padding=18)
        self.workflow_page=ttk.Frame(page_host,padding=18)
        self.camera_page=ttk.Frame(page_host,padding=18)
        self.highlights_page=ttk.Frame(page_host,padding=18)
        self.full_match_page=ttk.Frame(page_host,padding=18)
        self.thumbnail_page=ttk.Frame(page_host,padding=18)
        self.settings_page=ttk.Frame(page_host,padding=12)
        self.logs_page=ttk.Frame(page_host,padding=12)
        self.main_pages=(self.info_page,self.workflow_page,self.camera_page,self.highlights_page,
                         self.full_match_page,self.thumbnail_page,self.settings_page,self.logs_page)
        for page in self.main_pages:
            page.grid(row=0,column=0,sticky="nsew")

        # Sidebar navigation replaces the notebook tab strip while retaining
        # the existing page widgets and their production behaviour.
        nav_specs=[
            ("Match Workflow",self.workflow_page),
            ("Camera Download",self.camera_page),
            ("Highlight Generation",self.highlights_page),
            ("Full Match Generation",self.full_match_page),
            ("Thumbnail Frame Picker",self.thumbnail_page),
        ]
        self.nav_buttons={}
        for label,page in nav_specs:
            icon_name = {
                "Match Workflow": "workflow",
                "Camera Download": "download",
                "Highlight Generation": "scissors",
                "Full Match Generation": "file-video",
                "Thumbnail Frame Picker": "scan-search",
                "Info & Help": "info",
                "Settings": "settings",
                "Logs": "scroll-text",
            }.get(label)
            button=self._icon_button(sidebar,text=label,icon=icon_name,style="Nav.TButton",command=lambda p=page:self._select_main_page(p))
            button.pack(fill="x",pady=2)
            self.nav_buttons[str(page)]=button
        ttk.Label(sidebar,text="APPLICATION",style="SidebarMuted.TLabel",font=("Segoe UI",8,"bold")).pack(anchor="w",padx=9,pady=(22,5))
        for label,page in (("Info & Help",self.info_page),("Settings",self.settings_page),("Logs",self.logs_page)):
            icon_name = {
                "Match Workflow": "workflow",
                "Camera Download": "download",
                "Highlight Generation": "scissors",
                "Full Match Generation": "file-video",
                "Thumbnail Frame Picker": "scan-search",
                "Info & Help": "info",
                "Settings": "settings",
                "Logs": "scroll-text",
            }.get(label)
            button=self._icon_button(sidebar,text=label,icon=icon_name,style="Nav.TButton",command=lambda p=page:self._select_main_page(p))
            button.pack(fill="x",pady=2)
            self.nav_buttons[str(page)]=button
        self._build_info_tab(self.info_page)
        self._build_workflow_tab(self.workflow_page)
        self._build_camera_tab(self.camera_page)
        self._build_highlights_tab(self.highlights_page)
        self._build_full_match_tab(self.full_match_page)
        self._build_thumbnail_tab(self.thumbnail_page)
        self._build_settings_tab(self.settings_page)
        self._build_logs_tab(self.logs_page)
        self._apply_theme()
        self._select_main_page(self.workflow_page)

        ttk.Separator(self).pack(fill="x",padx=12,pady=4)
        ttk.Label(self,textvariable=self.status,anchor="w",padding=(14,7)).pack(fill="x")

    def _select_main_page(self,page):
        # Raise one content frame. No top-level tab widget is created.
        page.tkraise()
        self._active_main_page=page
        self._refresh_nav_state()
        if page is self.workflow_page:
            self._workflow_refresh()

    def _refresh_nav_state(self):
        if not hasattr(self,"nav_buttons"):
            return
        selected=str(getattr(self,"_active_main_page",self.workflow_page))
        for page,button in self.nav_buttons.items():
            button.configure(style="NavActive.TButton" if page==selected else "Nav.TButton")

    def _change_ui_theme(self,_event=None):
        theme=self.ui_theme.get().strip().title()
        if theme not in ("Light","Dark"):
            theme="Light"
        self.ui_theme.set(theme)
        cfg=read_config()
        cfg["ui_theme"]=theme
        write_config(cfg)
        self._apply_theme()
        self._refresh_lucide_icons()
        if self.downloader_panel is not None and hasattr(self.downloader_panel, "set_icon_color"):
            self.downloader_panel.set_icon_color("#edf1f7" if theme == "Dark" else "#202938")
        self.logger.info("Appearance theme changed to %s.",theme)

    def _apply_theme(self):
        theme=getattr(self,"ui_theme",tk.StringVar(value="Light")).get()
        dark=theme=="Dark"
        c=({"bg":"#171b24","panel":"#202633","panel2":"#283142","fg":"#edf1f7","muted":"#aab4c3","accent":"#477fce","active":"#304d73","border":"#364153","input":"#111722"} if dark else
           {"bg":"#f3f5f8","panel":"#ffffff","panel2":"#e9eef5","fg":"#202938","muted":"#647184","accent":"#2866b2","active":"#e2edfb","border":"#d6dde7","input":"#ffffff"})
        style=ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame",background=c["bg"])
        style.configure("Sidebar.TFrame",background="#172337" if not dark else "#111722")
        style.configure("TLabel",background=c["bg"],foreground=c["fg"])
        style.configure("Brand.TLabel",background="#172337" if not dark else "#111722",foreground="#ffffff")
        style.configure("SidebarMuted.TLabel",background="#172337" if not dark else "#111722",foreground="#9eabc0")
        style.configure("TLabelframe",background=c["bg"],foreground=c["fg"],bordercolor=c["border"])
        style.configure("TLabelframe.Label",background=c["bg"],foreground=c["fg"],font=("Segoe UI",10,"bold"))
        style.configure("TButton",background=c["panel2"],foreground=c["fg"],bordercolor=c["border"],padding=(10,6))
        style.map("TButton",background=[("active",c["active"]),("disabled",c["panel"])],foreground=[("disabled",c["muted"])])
        style.configure("Nav.TButton",background="#172337" if not dark else "#111722",foreground="#dce5f2",anchor="w",padding=(10,9),borderwidth=0)
        style.map("Nav.TButton",background=[("active","#263b58")],foreground=[("active","#ffffff")])
        style.configure("NavActive.TButton",background="#304d73",foreground="#ffffff",anchor="w",padding=(10,9),borderwidth=0)
        style.configure("TEntry",fieldbackground=c["input"],foreground=c["fg"],insertcolor=c["fg"],bordercolor=c["border"])
        style.configure("TCombobox",fieldbackground=c["input"],background=c["panel2"],foreground=c["fg"],arrowcolor=c["fg"])
        style.map("TCombobox",fieldbackground=[("readonly",c["input"])],foreground=[("readonly",c["fg"])])
        style.configure("TCheckbutton",background=c["bg"],foreground=c["fg"])
        style.map("TCheckbutton",background=[("active",c["bg"])])
        style.configure("TRadiobutton",background=c["bg"],foreground=c["fg"])
        style.configure("TNotebook",background=c["bg"],borderwidth=0)
        style.configure("SideNav.TNotebook",background=c["bg"],borderwidth=0)
        style.layout("SideNav.TNotebook",[("Notebook.client",{"sticky":"nswe"})])
        style.configure("Treeview",background=c["panel"],fieldbackground=c["panel"],foreground=c["fg"],rowheight=25)
        style.configure("Treeview.Heading",background=c["panel2"],foreground=c["fg"])
        style.map("Treeview",background=[("selected",c["active"])],foreground=[("selected",c["fg"])])
        style.configure("TProgressbar",background=c["accent"],troughcolor=c["panel2"])
        self.configure(background=c["bg"])
        def recolour(widget):
            try:
                if isinstance(widget,tk.Text):
                    widget.configure(background=c["input"],foreground=c["fg"],insertbackground=c["fg"],selectbackground=c["active"])
                elif isinstance(widget,tk.Canvas):
                    widget.configure(background=c["bg"])
                elif isinstance(widget,tk.Frame):
                    widget.configure(background=c["bg"])
                elif isinstance(widget,ttk.Label):
                    # Replace legacy fixed grey helper text with the active theme's muted text colour.
                    current=str(widget.cget("foreground")).lower()
                    if current in ("#444","#444444","#555","#555555","gray","grey"):
                        widget.configure(foreground=c["muted"])
            except (tk.TclError,TypeError):
                pass
            for child in widget.winfo_children():
                recolour(child)
        recolour(self)
        self._refresh_lucide_icons()
        if self.downloader_panel is not None and hasattr(self.downloader_panel, "set_icon_color"):
            self.downloader_panel.set_icon_color("#edf1f7" if dark else "#202938")

    def _add_page_heading(self, parent, title, subtitle):
        """Use a shared Lucide icon and consistent title treatment on each page."""
        heading_icons = {
            "Match Workflow": "workflow",
            "Camera Download": "download",
            "Highlight Generation": "scissors",
            "Full Match Generation": "file-video",
            "Thumbnail Frame Picker": "scan-search",
            "Logs": "scroll-text",
        }
        row = ttk.Frame(parent)
        row.pack(anchor="w", fill="x", pady=(0, 5))
        icon_name = heading_icons.get(title)
        if icon_name:
            self._icon_label(row, "", icon_name, size=23).pack(side="left", padx=(0, 8))
        ttk.Label(row, text=title, font=("Segoe UI", 14, "bold")).pack(side="left", anchor="w")
        ttk.Label(parent, text=subtitle, wraplength=1120, foreground="#444").pack(anchor="w", pady=(0, 10))

    def _build_info_tab(self, info):
        self._icon_label(info, "Football Match Production Suite – Quick Guide", "book-open", size=25,
                         font=("Segoe UI",15,"bold")).pack(anchor="w",pady=(0,10))
        sections=[
            ("2. Match Workflow","Use Match Workflow as the main production workspace. It brings the production stages together while the individual tabs remain available so you can redo, adjust or troubleshoot any part independently."),
            ("3. Camera Download","Choose the recording destination and match folder name, then use the downloader embedded on this tab to discover the Falcon, list recordings and download the selected or missing files. The MP4 and Falcon sidecar files are stored in the match folder's Raw Files directory. Camera scan preferences are in Settings → Camera Download."),
            ("4. Highlight Generation","Select the downloaded Falcon MP4 and enter the Match / Video name. Preview the marker-based clip plan, generate individual highlight clips, then export the combined highlights video."),
            ("5. Full Match Generation","Select its own Falcon MP4 and Match / Video name on this tab; these are saved independently and do not depend on Highlight Generation. Intro graphics, squad animation, outro, audio and output quality are configured in Settings → Full Match Generation."),
            ("6. Thumbnail Frame Picker","Choose an MP4, load a preview frame, enter an exact time or move the slider, then generate a JPG beside the selected MP4. This is a separate manual operation."),
            ("7. Settings","Camera Download, Highlight Generation, Combined Highlights and Full Match Generation each have their own settings section. Save changes in the relevant sub-tab."),
            ("8. Logs","The Logs tab displays application diagnostics. Select all to copy log text, clear the on-screen display, or open the persistent log file in Suite Files\\logs."),
            ("Output folders","When the source recording is in Raw Files, the final Highlights and Full Match exports are saved in the parent match folder. Individual clips are stored in Highlights Clips."),
            ("Full Match quality modes","Original Quality preserves the Falcon video stream where compatible. YouTube Optimised uses NVDEC/NVENC where available and prepares a 4K, 30 fps, Rec.709 SDR H.264 MP4 with Fast Start. The export is re-encoded and is lossy."),
        ]
        for heading,body in sections:
            icon_name = ("download" if "Camera" in heading else
                         "scissors" if "Highlight" in heading else
                         "file-video" if "Full Match" in heading else
                         "scan-search" if "Thumbnail" in heading else
                         "settings" if "Settings" in heading else
                         "scroll-text" if "Logs" in heading else "info")
            self._icon_label(info, heading, icon_name, size=18,
                             font=("Segoe UI",11,"bold")).pack(anchor="w",pady=(7,2))
            ttk.Label(info,text=body,wraplength=1120,justify="left").pack(anchor="w",pady=(0,4))

    def _build_workflow_tab(self, page):
        """Build the main Match Workflow workspace (settings live under main Tab 7)."""
        page.rowconfigure(0,weight=1)
        page.columnconfigure(0,weight=1)
        canvas_parent=page
        canvas_parent.rowconfigure(0,weight=1)
        canvas_parent.columnconfigure(0,weight=1)

        canvas=tk.Canvas(canvas_parent,highlightthickness=0)
        scrollbar=ttk.Scrollbar(canvas_parent,orient="vertical",command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.grid(row=0,column=0,sticky="nsew")
        scrollbar.grid(row=0,column=1,sticky="ns")
        scrollbar.grid_remove()

        content=ttk.Frame(canvas,padding=(0,0,8,8))
        window_id=canvas.create_window((0,0),window=content,anchor="nw")
        self.workflow_canvas=canvas
        self.workflow_content=content
        self.workflow_scrollbar=scrollbar

        scroll_update_pending=False

        def update_scrollbar():
            nonlocal scroll_update_pending
            scroll_update_pending=False
            # Do not force idle layout from inside an idle callback. The canvas
            # Configure event will schedule another check after a real resize.
            if not canvas.winfo_ismapped():
                return
            bounds=canvas.bbox("all")
            content_height=(bounds[3]-bounds[1]) if bounds else 0
            required=workflow_scrollbar_needed(content_height,canvas.winfo_height())
            visible=scrollbar.winfo_ismapped()
            if required and not visible:
                scrollbar.grid()
            elif not required and visible:
                scrollbar.grid_remove()
                canvas.yview_moveto(0)

        def schedule_scrollbar_update():
            nonlocal scroll_update_pending
            if scroll_update_pending:
                return
            scroll_update_pending=True
            canvas.after_idle(update_scrollbar)

        def refresh_scroll_region(_event=None):
            bounds=canvas.bbox("all")
            if bounds:
                canvas.configure(scrollregion=bounds)
            schedule_scrollbar_update()

        def resize_content(event):
            canvas.itemconfigure(window_id,width=event.width)
            refresh_scroll_region()

        def pointer_is_in_workflow(event):
            try:
                if event.widget.winfo_toplevel() is not self:
                    return False
            except (AttributeError,tk.TclError):
                return False
            if not canvas.winfo_ismapped():
                return False
            if getattr(self,"_active_main_page",None) is not self.workflow_page:
                return False
            if not scrollbar.winfo_ismapped():
                return False
            px=self.winfo_pointerx()
            py=self.winfo_pointery()
            left=canvas.winfo_rootx()
            top=canvas.winfo_rooty()
            return left <= px < left+canvas.winfo_width() and top <= py < top+canvas.winfo_height()

        def on_mousewheel(event):
            # Only wheel events inside this app's Match Workflow window count.
            # Events from the marker editor's separate Toplevel are ignored.
            if not pointer_is_in_workflow(event):
                return None
            units=workflow_mousewheel_units(getattr(event,"delta",0))
            if units:
                canvas.yview_scroll(units,"units")
                return "break"
            return None

        def on_linux_mousewheel(event):
            if not pointer_is_in_workflow(event):
                return None
            number=getattr(event,"num",None)
            if number==4:
                canvas.yview_scroll(-1,"units")
            elif number==5:
                canvas.yview_scroll(1,"units")
            return "break"

        content.bind("<Configure>",refresh_scroll_region)
        canvas.bind("<Configure>",resize_content)
        canvas.bind_all("<MouseWheel>",on_mousewheel)
        canvas.bind_all("<Button-4>",on_linux_mousewheel)
        canvas.bind_all("<Button-5>",on_linux_mousewheel)

        self._add_page_heading(
            content,
            "Match Workflow",
            "Review the match, create Combined Highlights and optionally export the Full Match. "
            "The individual production tabs remain available for manual control."
        )

        match_box=ttk.LabelFrame(content,text="Active match",padding=(8,6))
        match_box.pack(fill="x",pady=(0,7))
        match_box.columnconfigure(1,weight=4)
        match_box.columnconfigure(3,weight=2)
        ttk.Label(match_box,text="Recording (.mp4)",font=("Segoe UI",9,"bold")).grid(
            row=0,column=0,sticky="w",padx=(2,6),pady=3
        )
        ttk.Entry(match_box,textvariable=self.video).grid(row=0,column=1,sticky="ew",pady=3)
        ttk.Label(match_box,text="Match name",font=("Segoe UI",9,"bold")).grid(
            row=0,column=2,sticky="w",padx=(12,6),pady=3
        )
        ttk.Entry(match_box,textvariable=self.video_base_name).grid(row=0,column=3,sticky="ew",pady=3)
        self._icon_button(match_box,text="Browse…",command=self._browse_workflow_video).grid(
            row=0,column=4,sticky="e",padx=(8,2),pady=3
        )
        self.workflow_filename_preview=tk.StringVar(
            value="Highlights - [video name].mp4  |  Full Match - [video name].mp4"
        )
        ttk.Label(match_box,textvariable=self.workflow_filename_preview,foreground="#555").grid(
            row=1,column=0,columnspan=5,sticky="w",padx=2,pady=(3,0)
        )

        section=ttk.Frame(content)
        section.pack(fill="x",pady=(0,4))
        self._icon_label(section,"Production workspace","workflow",size=18,
                         font=("Segoe UI",11,"bold")).pack(side="left")
        self._icon_button(section,text="Refresh status",command=self._workflow_refresh).pack(side="right")

        self.workflow_stage_status={}
        self.workflow_stage_detail={}
        self.workflow_stage_buttons={}

        columns=ttk.Frame(content)
        columns.pack(fill="both",expand=True)
        columns.columnconfigure(0,weight=1,uniform="workflow-columns")
        columns.columnconfigure(1,weight=1,uniform="workflow-columns")

        left=ttk.Frame(columns)
        left.grid(row=0,column=0,sticky="nsew",padx=(0,5))
        right=ttk.Frame(columns)
        right.grid(row=0,column=1,sticky="nsew",padx=(5,0))

        recording=ttk.LabelFrame(left,text="1. Recording & marker review",padding=(9,7))
        recording.pack(fill="x",pady=(0,6))
        row=ttk.Frame(recording)
        row.pack(fill="x")
        self._icon_label(row,"Recording","video",size=16,font=("Segoe UI",9,"bold")).pack(side="left")
        self.workflow_stage_status["download"]=tk.StringVar(value="Not checked")
        ttk.Label(row,textvariable=self.workflow_stage_status["download"],font=("Segoe UI",9,"bold")).pack(side="right")
        self.workflow_stage_detail["download"]=tk.StringVar(value="")
        ttk.Label(recording,textvariable=self.workflow_stage_detail["download"],wraplength=700,foreground="#555").pack(anchor="w",pady=(1,4))
        row=ttk.Frame(recording)
        row.pack(fill="x")
        self._icon_label(row,"Markers","scan-search",size=16,font=("Segoe UI",9,"bold")).pack(side="left")
        self.workflow_stage_status["markers"]=tk.StringVar(value="Not checked")
        ttk.Label(row,textvariable=self.workflow_stage_status["markers"],font=("Segoe UI",9,"bold")).pack(side="right")
        self.workflow_stage_detail["markers"]=tk.StringVar(value="")
        ttk.Label(recording,textvariable=self.workflow_stage_detail["markers"],wraplength=700,foreground="#555").pack(anchor="w",pady=(1,4))
        actions=ttk.Frame(recording)
        actions.pack(fill="x",pady=(2,0))
        self.workflow_stage_buttons["download"]=self._icon_button(actions,text="Open Camera Download",command=self._workflow_open_camera)
        self.workflow_stage_buttons["download"].pack(side="left")
        self.workflow_stage_buttons["markers"]=self._icon_button(actions,text="Review markers",command=self._workflow_review_markers)
        self.workflow_stage_buttons["markers"].pack(side="left",padx=(7,0))

        combined=ttk.LabelFrame(left,text="2. Combined Highlights",padding=(9,7))
        combined.pack(fill="both",expand=True,pady=(6,0))
        row=ttk.Frame(combined)
        row.pack(fill="x")
        self._icon_label(row,"Individual clips","scissors",size=16,font=("Segoe UI",9,"bold")).pack(side="left")
        self.workflow_stage_status["clips"]=tk.StringVar(value="Not checked")
        ttk.Label(row,textvariable=self.workflow_stage_status["clips"],font=("Segoe UI",9,"bold")).pack(side="right")
        self.workflow_stage_detail["clips"]=tk.StringVar(value="")
        ttk.Label(combined,textvariable=self.workflow_stage_detail["clips"],wraplength=700,foreground="#555").pack(anchor="w",pady=(1,3))
        row=ttk.Frame(combined)
        row.pack(fill="x")
        self._icon_label(row,"Combined video","film",size=16,font=("Segoe UI",9,"bold")).pack(side="left")
        self.workflow_stage_status["combined"]=tk.StringVar(value="Not checked")
        ttk.Label(row,textvariable=self.workflow_stage_status["combined"],font=("Segoe UI",9,"bold")).pack(side="right")
        self.workflow_stage_detail["combined"]=tk.StringVar(value="")
        ttk.Label(combined,textvariable=self.workflow_stage_detail["combined"],wraplength=700,foreground="#555").pack(anchor="w",pady=(1,4))
        self.workflow_create_combined_btn=self._icon_button(combined,text="Create Combined Highlights",command=self._workflow_export_combined)
        self.workflow_create_combined_btn.pack(anchor="w",pady=(0,4))

        ttk.Label(combined,text="Individual clip generation").pack(anchor="w")
        ttk.Progressbar(combined,maximum=100,variable=self.overall_progress,length=430).pack(anchor="w",pady=(2,1))
        timing=ttk.Frame(combined)
        timing.pack(fill="x")
        ttk.Label(timing,textvariable=self.clip_elapsed).pack(side="left")
        ttk.Label(timing,textvariable=self.clip_eta).pack(side="right")
        ttk.Label(combined,textvariable=self.clip_status,wraplength=700).pack(anchor="w",pady=(1,2))
        self.workflow_stop_clips_btn=self._icon_button(combined,text="Stop clip generation",command=self._stop_clip_generation,state="disabled")
        self.workflow_stop_clips_btn.pack(anchor="w",pady=(0,4))

        ttk.Label(combined,text="Combined export").pack(anchor="w")
        ttk.Progressbar(combined,maximum=100,variable=self.export_progress,length=430).pack(anchor="w",pady=(2,1))
        timing=ttk.Frame(combined)
        timing.pack(fill="x")
        ttk.Label(timing,textvariable=self.export_elapsed).pack(side="left")
        ttk.Label(timing,textvariable=self.export_eta).pack(side="right")
        ttk.Label(combined,textvariable=self.export_status,wraplength=700).pack(anchor="w",pady=(1,2))
        self.workflow_stop_export_btn=self._icon_button(combined,text="Stop combined export",command=self._stop_combined_export,state="disabled")
        self.workflow_stop_export_btn.pack(anchor="w")

        full=ttk.LabelFrame(right,text="3. Full Match",padding=(9,7))
        full.pack(fill="x",pady=(0,6))
        row=ttk.Frame(full)
        row.pack(fill="x")
        self._icon_label(row,"Full Match export","file-video",size=16,font=("Segoe UI",9,"bold")).pack(side="left")
        self.workflow_stage_status["full"]=tk.StringVar(value="Not checked")
        ttk.Label(row,textvariable=self.workflow_stage_status["full"],font=("Segoe UI",9,"bold")).pack(side="right")
        self.workflow_stage_detail["full"]=tk.StringVar(value="")
        ttk.Label(full,textvariable=self.workflow_stage_detail["full"],wraplength=700,foreground="#555").pack(anchor="w",pady=(1,4))
        self.workflow_full_export_btn=self._icon_button(full,text="Export Full Match",command=self._workflow_export_full)
        self.workflow_full_export_btn.pack(anchor="w",pady=(0,4))
        ttk.Progressbar(full,maximum=100,variable=self.full_progress,length=430).pack(anchor="w",pady=(2,1))
        full_timing=ttk.Frame(full)
        full_timing.pack(fill="x")
        ttk.Label(full_timing,textvariable=self.full_elapsed).pack(side="left")
        ttk.Label(full_timing,textvariable=self.full_eta).pack(side="right")
        self.workflow_full_percent=tk.StringVar(value="0%")
        ttk.Label(full,textvariable=self.workflow_full_percent,font=("Segoe UI",9,"bold")).pack(anchor="e")
        ttk.Label(full,textvariable=self.full_status,wraplength=700).pack(anchor="w",pady=(1,2))
        ttk.Label(full,textvariable=self.full_detail,wraplength=700,foreground="#555").pack(anchor="w",pady=(0,3))
        self.workflow_stop_full_btn=self._icon_button(full,text="Stop Full Match",command=self._stop_full_match,state="disabled")
        self.workflow_stop_full_btn.pack(anchor="w")

        review=ttk.LabelFrame(right,text="4. Review outputs",padding=(9,7))
        review.pack(fill="both",expand=True,pady=(6,0))
        row=ttk.Frame(review)
        row.pack(fill="x")
        self._icon_label(row,"Match folder","folder-open",size=16,font=("Segoe UI",9,"bold")).pack(side="left")
        self.workflow_stage_status["review"]=tk.StringVar(value="Not checked")
        ttk.Label(row,textvariable=self.workflow_stage_status["review"],font=("Segoe UI",9,"bold")).pack(side="right")
        self.workflow_stage_detail["review"]=tk.StringVar(value="")
        ttk.Label(review,textvariable=self.workflow_stage_detail["review"],wraplength=700,foreground="#555").pack(anchor="w",pady=(2,5))
        ttk.Label(review,text="Open the match folder to inspect the generated clips, Combined Highlights, Full Match and thumbnail files.",wraplength=700).pack(anchor="w",pady=(0,6))
        self.workflow_stage_buttons["review"]=self._icon_button(review,text="Open match folder",command=self._workflow_open_match_folder)
        self.workflow_stage_buttons["review"].pack(anchor="w")

    def _build_workflow_settings_tab(self,parent):
        self._add_page_heading(
            parent,
            "Workflow Settings",
            "Choose what happens automatically after you start Combined Highlights from Match Workflow."
        )
        follow_on=ttk.LabelFrame(parent,text="After Combined Highlights",padding=12)
        follow_on.pack(fill="x",anchor="n",pady=(4,10))
        ttk.Radiobutton(
            follow_on,
            text="Combined Highlights only",
            value="combined_only",
            variable=self.workflow_after_combined
        ).pack(anchor="w",pady=(2,5))
        ttk.Label(
            follow_on,
            text="Generate the individual clips, export the Combined Highlights video, then stop. "
                 "Full Match remains available as a separate manual action.",
            wraplength=1050,foreground="#555"
        ).pack(anchor="w",padx=(24,0),pady=(0,9))
        ttk.Radiobutton(
            follow_on,
            text="Combined Highlights, then automatically export Full Match",
            value="combined_then_full",
            variable=self.workflow_after_combined
        ).pack(anchor="w",pady=(2,5))
        ttk.Label(
            follow_on,
            text="After the Combined Highlights export completes successfully, start the Full Match "
                 "export using the active recording, match name and saved Full Match settings. "
                 "If either earlier stage is stopped or fails, Full Match will not start.",
            wraplength=1050,foreground="#555"
        ).pack(anchor="w",padx=(24,0),pady=(0,5))
        ttk.Label(
            parent,
            text="Camera downloads and marker/clip review remain manual. This setting only controls "
                 "the automatic follow-on after you press Create Combined Highlights.",
            wraplength=1100,foreground="#555"
        ).pack(anchor="w",pady=(5,8))
        self._icon_button(
            parent,text="Save Workflow settings",command=self._save_workflow_settings
        ).pack(anchor="w",pady=(0,4))
    def _save_workflow_settings(self):
        try:
            cfg=workflow_config_with_selection(
                read_config(),
                self.workflow_after_combined.get()
            )
            write_config(cfg)
            self._log_event(
                "INFO",
                f"Workflow setting saved: after Combined Highlights = {cfg['workflow']['after_combined']}."
            )
            self.status.set("Workflow settings saved.")
        except OSError as exc:
            self._log_event("ERROR",f"Could not save Workflow Settings: {exc}")
            messagebox.showerror("Could not save Workflow Settings",str(exc),parent=self)
    def _workflow_start_full_match_after_combined(self):
        if not self._workflow_set_active_recording():
            self._workflow_auto_full_match_pending=False
            return
        self.status.set("Combined Highlights complete. Starting Full Match export…")
        self.full_status.set("Starting automatically after Combined Highlights…")
        self._log_event("INFO","Workflow setting requests automatic Full Match after successful Combined Highlights; starting Full Match export.")
        self._export_full_match()

    def _workflow_selection_changed(self,*_):
        """Refresh the workflow for the current session without persisting match selections."""
        if hasattr(self,"workflow_stage_status"):
            self._workflow_refresh()
    def _workflow_context(self):
        value=self.video.get().strip()
        if not value:
            return None
        cfg=read_config()
        hi_cfg=cfg.get("highlights",{}) if isinstance(cfg.get("highlights",{}),dict) else {}
        paths=workflow_output_paths(value,self.video_base_name.get(),hi_cfg)
        paths["clips"]=sorted(paths["clips_dir"].glob("*.mp4")) if paths["clips_dir"].is_dir() else []
        return paths

    def _workflow_refresh(self):
        """Derive stage status from the active recording and output files."""
        if not hasattr(self,"workflow_stage_status"):
            return
        context=self._workflow_context()
        has_video=bool(context and context["video"].is_file())
        markers_ready=False
        track_ready=False
        marker_note="Select a downloaded Falcon MP4 to inspect its sidecars."
        if has_video:
            try:
                mod=load_highlights()
                cfg,events,side,edits_path=mod.load_marker_events(context["video"],CONFIG_PATH)
                markers_ready=side.get("mark") is not None and Path(side["mark"]).is_file()
                track_ready=side.get("track") is not None and Path(side["track"]).is_file()
                marker_note=f"{len(events)} marker point(s) found; "+("tracking sidecar found." if track_ready else "tracking sidecar missing.")
            except Exception as exc:
                marker_note=f"Could not inspect marker sidecars: {exc}"
        cfg=read_config()
        highlights_cfg=cfg.get("highlights",{}) if isinstance(cfg.get("highlights",{}),dict) else {}
        track_required=bool(highlights_cfg.get("require_track_file",True))
        can_make_clips=has_video and markers_ready and (track_ready or not track_required)

        self.workflow_stage_status["download"].set("Recording found" if has_video else "Not ready")
        self.workflow_stage_detail["download"].set(
            f"Selected recording: {context['video'].name}" if has_video else
            "Choose an existing downloaded MP4 or use Camera Download to fetch one."
        )
        self.workflow_stage_status["markers"].set("Ready" if can_make_clips else ("Needs attention" if has_video else "Waiting"))
        self.workflow_stage_detail["markers"].set(marker_note)
        self.workflow_stage_status["clips"].set(
            f"{len(context['clips'])} found" if context and context["clips"] else
            ("Ready to generate" if can_make_clips else "Waiting")
        )
        self.workflow_stage_detail["clips"].set(
            f"{len(context['clips'])} MP4 clip(s) currently in {context['clips_dir']}." if context and context["clips"] else
            (f"Ready to generate clips in {context['clips_dir']}." if context else "Clips are generated from the reviewed marker points.")
        )
        self.workflow_stage_status["combined"].set(
            "Output found" if context and context["combined"].is_file() else
            ("Ready to create" if can_make_clips else "Waiting")
        )
        self.workflow_stage_detail["combined"].set(
            f"Existing output: {context['combined']}" if context and context["combined"].is_file() else
            (f"Creates fresh clips from reviewed markers, then exports: {context['combined']}" if context else "The workflow creates individual clips and then exports the combined video.")
        )
        self.workflow_stage_status["full"].set(
            "Output found" if context and context["full"].is_file() else ("Ready" if has_video else "Waiting")
        )
        self.workflow_stage_detail["full"].set(
            f"Expected output: {context['full']}" if context and not context["full"].is_file() else
            (f"Existing output: {context['full']}" if context else "A Full Match export uses its own saved settings.")
        )
        outputs=[]
        if context:
            if context["combined"].is_file():
                outputs.append(context["combined"].name)
            if context["full"].is_file():
                outputs.append(context["full"].name)
        self.workflow_stage_status["review"].set("Ready" if outputs else "Waiting")
        self.workflow_stage_detail["review"].set(
            "Finished output(s): "+", ".join(outputs) if outputs else
            "Finished exports and thumbnails will appear in the match folder."
        )
        self.workflow_filename_preview.set(
            f"Highlights - {context['name']}.mp4  |  Full Match - {context['name']}.mp4" if context else
            "Highlights - [video name].mp4  |  Full Match - [video name].mp4"
        )

        clip_busy=self.make_btn is not None and str(self.make_btn.cget("state"))=="disabled"
        combined_busy=self.export_btn is not None and str(self.export_btn.cget("state"))=="disabled"
        full_busy=self.full_export_btn is not None and str(self.full_export_btn.cget("state"))=="disabled"
        self.workflow_stage_buttons["download"].configure(state="normal")
        self.workflow_stage_buttons["markers"].configure(state="normal" if has_video and markers_ready else "disabled")
        self.workflow_stage_buttons["review"].configure(state="normal" if context and context["match_root"].is_dir() else "disabled")
        self.workflow_create_combined_btn.configure(
            state="normal" if can_make_clips and not (self._workflow_pipeline_active or clip_busy or combined_busy) else "disabled"
        )
        self.workflow_full_export_btn.configure(state="normal" if has_video and not full_busy else "disabled")
    def _workflow_set_active_recording(self):
        context=self._workflow_context()
        if not context or not context["video"].is_file():
            messagebox.showinfo("Select a recording","Choose a Falcon MP4 first.",parent=self)
            return False
        self.full_video.set(str(context["video"]))
        name=self.video_base_name.get().strip() or context["video"].stem
        if not self.video_base_name.get().strip():
            self.video_base_name.set(name)
        return True
    def _browse_workflow_video(self):
        current=Path(self.video.get()).expanduser() if self.video.get().strip() else Path.home()
        initialdir=str(current.parent if current.is_file() else current)
        path=filedialog.askopenfilename(initialdir=initialdir,title="Choose match Falcon recording",
                                        filetypes=[("MP4 video","*.mp4"),("All files","*.*")])
        if path:
            self.video.set(path)
            self.full_video.set(path)
            if not self.video_base_name.get().strip():
                name=Path(path).stem
                self.video_base_name.set(name)
            self._workflow_refresh()

    def _workflow_open_camera(self):
        if self.video.get().strip():
            p=Path(self.video.get()).expanduser()
            if p.is_file() and p.parent.name.casefold()=="raw files":
                self.match_name.set(p.parent.parent.name)
                self.match_folder=p.parent.parent
                self.dest.set(str(p.parent.parent.parent))
        self._select_main_page(self.camera_page)

    def _workflow_review_markers(self):
        if not self._workflow_set_active_recording():
            return
        self._edit_marker_points()
    def _workflow_generate_clips(self):
        """Generate clips without leaving Match Workflow; manual tab remains available."""
        if not self._workflow_set_active_recording():
            return
        self._make_highlights()
    def _reset_workflow_progress(self):
        """Clear progress from the previous match before starting a new workflow run."""
        if getattr(self,"_full_progress_indeterminate",False):
            self.full_progressbar.stop()
            self.full_progressbar.configure(mode="determinate")
            self._full_progress_indeterminate=False
        self.clip_progress.set(0)
        self.overall_progress.set(0)
        self.export_progress.set(0)
        self.full_progress.set(0)
        self.clip_elapsed.set("Elapsed: 00:00")
        self.clip_eta.set("Remaining: estimating…")
        self.export_elapsed.set("Elapsed: 00:00")
        self.export_eta.set("Remaining: estimating…")
        self.full_elapsed.set("Elapsed: 00:00")
        self.full_eta.set("Remaining: estimating…")
        self.clip_status.set("Ready to preview and generate highlight clips.")
        self.export_status.set("Ready to export combined highlights.")
        self.full_status.set("Ready to export the full match.")
        self.full_detail.set("")
        self._full_timer_running=False
        self._last_combined_logged_pct=-1
        if hasattr(self,"clip_percent_label"):
            self.clip_percent_label.configure(text="0%")
        if hasattr(self,"full_percent_label"):
            self.full_percent_label.configure(text="0%")
        if hasattr(self,"workflow_full_percent"):
            self.workflow_full_percent.set("0%")

    def _workflow_export_combined(self):
        """Build individual clips from reviewed markers, then export Combined Highlights."""
        if not self._workflow_set_active_recording() or self._workflow_pipeline_active:
            return
        self._reset_workflow_progress()
        context=self._workflow_context()
        saved_overwrite=bool(read_config().get("highlights",{}).get("overwrite",False))
        if context and context["clips"] and not saved_overwrite:
            regenerate=messagebox.askyesno(
                "Regenerate highlight clips",
                f"{len(context['clips'])} existing clip(s) were found.\n\n"
                "Create the clips again using the current marker edits and saved pre/post settings? "
                "Existing clips with matching names will be replaced for this run. "
                "Your saved overwrite preference will not be changed.",
                parent=self
            )
            if not regenerate:
                return
            self._workflow_force_clip_overwrite=True
        else:
            self._workflow_force_clip_overwrite=False
        self._workflow_pipeline_active=True
        self._workflow_auto_full_match_pending=workflow_auto_full_match_enabled(self.workflow_after_combined.get())
        self._log_event(
            "INFO",
            "Match Workflow: starting clip generation followed by Combined Highlights export; "
            f"auto Full Match={self._workflow_auto_full_match_pending}."
        )
        self._make_highlights()

    def _workflow_export_full(self):
        if not self._workflow_set_active_recording():
            return
        self._export_full_match()
    def _workflow_open_match_folder(self):
        context=self._workflow_context()
        if not context or not context["match_root"].is_dir():
            messagebox.showinfo("Match folder","Select a recording from an existing match folder first.",parent=self)
            return
        self._open_path(context["match_root"])

    def _build_camera_tab(self, cam):
        """Build the downloader tab with a compact destination row and bottom return button."""
        footer=ttk.Frame(cam)
        footer.pack(side="bottom",fill="x",pady=(6,0))
        ttk.Separator(footer).pack(fill="x",pady=(0,5))
        self._icon_button(
            footer,text="← Back to Match Workflow",
            command=lambda:self._select_main_page(self.workflow_page)
        ).pack(side="right")

        heading=ttk.Frame(cam)
        heading.pack(fill="x")
        self._icon_label(heading,"Camera Download","download",size=23,font=("Segoe UI",14,"bold")).pack(side="left",anchor="w")
        ttk.Label(
            cam,
            text="Connect to your XbotGo Falcon, find recordings and download them to your match folder.",
            wraplength=1120,foreground="#444"
        ).pack(anchor="w",pady=(4,6))

        controls=ttk.LabelFrame(cam,text="Recording destination",padding=(8,5))
        controls.pack(fill="x")
        controls.columnconfigure(1,weight=3)
        controls.columnconfigure(4,weight=2)
        ttk.Label(controls,text="Save under").grid(row=0,column=0,sticky="w",padx=(2,5),pady=3)
        ttk.Entry(controls,textvariable=self.dest).grid(row=0,column=1,sticky="ew",pady=3)
        self._icon_button(controls,text="Browse…",command=self._browse_dest).grid(row=0,column=2,padx=(5,12),pady=3)
        ttk.Label(controls,text="Match folder").grid(row=0,column=3,sticky="w",padx=(2,5),pady=3)
        ttk.Entry(controls,textvariable=self.match_name).grid(row=0,column=4,sticky="ew",pady=3)
        self.folder_label=ttk.Label(
            controls,
            text="Recordings are saved in the match folder's Raw Files subfolder.",
            foreground="#666"
        )
        self.folder_label.grid(row=1,column=0,columnspan=5,sticky="w",padx=2,pady=(1,2))

        import falcon_gui
        self.downloader_panel=falcon_gui.App(
            master=cam,
            suite_config_path=CONFIG_PATH,
            destination_provider=self._prepare_match,
            on_download_complete=self._on_download_complete,
            on_log=self._log_event,
        )
        self.downloader_panel.pack(fill="both",expand=True,pady=(5,0))
        self.dest.trace_add("write",self._update_download_destination_display)
        self.match_name.trace_add("write",self._update_download_destination_display)
        self._update_download_destination_display()
    def _update_download_destination_display(self,*_):
        if self.downloader_panel is None:
            return
        name=self.match_name.get().strip()
        destination=self.dest.get().strip()
        if name and destination:
            match_folder=Path(destination).expanduser()/name
            raw_folder=match_folder/"Raw Files"
            self.folder_label.configure(
                text=f"Match folder: {match_folder}\nDownload location: {raw_folder}"
            )
            self.downloader_panel.dest_var.set(str(raw_folder))
        else:
            self.folder_label.configure(
                text="Enter a destination and match folder name to preview the recording paths."
            )
            self.downloader_panel.dest_var.set("Select a match folder name above, then search the camera")

    def _build_highlights_tab(self, hi):
        self._add_page_heading(hi, "Highlight Generation", "Select a Falcon recording, preview marker-based clips and create your combined highlights video.")
        ttk.Label(hi,text="Select a downloaded Falcon recording (.mp4)",font=("Segoe UI",10,"bold")).pack(anchor="w")
        row=ttk.Frame(hi); row.pack(fill="x",pady=(5,6))
        ttk.Entry(row,textvariable=self.video).pack(side="left",fill="x",expand=True)
        self._icon_button(row,text="Browse…",command=self._browse_video).pack(side="left",padx=8)

        name_row=ttk.Frame(hi); name_row.pack(fill="x",pady=(0,6))
        ttk.Label(name_row,text="Match / Video name").pack(side="left")
        ttk.Entry(name_row,textvariable=self.video_base_name).pack(side="left",padx=8,fill="x",expand=True)
        self.highlight_filename_preview=tk.StringVar()
        ttk.Label(hi,textvariable=self.highlight_filename_preview,foreground="#555").pack(anchor="w",pady=(0,4))

        ttk.Separator(hi).pack(fill="x",pady=6)
        self._icon_label(hi,"Create marker-based highlight clips","scissors",size=18,font=("Segoe UI",10,"bold")).pack(anchor="w")
        ttk.Label(hi,text="Clips are written to the configured Highlights Clips folder.").pack(anchor="w")
        action_row=ttk.Frame(hi); action_row.pack(fill="x",pady=7)
        self._icon_button(action_row,text="Preview planned highlights",command=self._preview_highlights).pack(side="left")
        self._icon_button(action_row,text="Play selected preview",command=self._play_highlight_preview).pack(side="left",padx=8)
        self._icon_button(action_row,text="Edit marker points…",command=self._edit_marker_points).pack(side="left",padx=8)
        self.make_btn=self._icon_button(action_row,text="Create highlight clips",command=self._make_highlights)
        self.make_btn.pack(side="left")
        self.stop_clip_btn=self._icon_button(action_row,text="Stop clips",command=self._stop_clip_generation,state="disabled")
        self.stop_clip_btn.pack(side="left",padx=(8,0))
        ttk.Label(hi,text="Planned clips (preview before generating)").pack(anchor="w",pady=(3,2))
        self.preview_tree=ttk.Treeview(hi,columns=("number","start","end","markers"),show="headings",height=6)
        for col,label,width in (("number","Clip #",65),("start","Start",110),("end","End",110),("markers","Markers merged",130)):
            self.preview_tree.heading(col,text=label); self.preview_tree.column(col,width=width,anchor="center")
        self.preview_tree.pack(fill="x",pady=(0,5))
        ttk.Separator(hi).pack(fill="x",pady=5)
        ttk.Label(hi,text="Current clip progress").pack(anchor="w")
        ttk.Progressbar(hi,maximum=100,variable=self.clip_progress).pack(fill="x",pady=(2,5))
        progress_heading=ttk.Frame(hi); progress_heading.pack(fill="x")
        ttk.Label(progress_heading,text="Overall highlight progress").pack(side="left")
        self.clip_percent_label=ttk.Label(progress_heading,text="0%",font=("Segoe UI",10,"bold"))
        self.clip_percent_label.pack(side="right")
        ttk.Progressbar(hi,maximum=100,variable=self.overall_progress).pack(fill="x",pady=(2,4))
        clip_timing=ttk.Frame(hi); clip_timing.pack(fill="x")
        ttk.Label(clip_timing,textvariable=self.clip_elapsed).pack(side="left")
        ttk.Label(clip_timing,textvariable=self.clip_eta).pack(side="right")
        ttk.Label(hi,textvariable=self.clip_status,wraplength=1100).pack(anchor="w",pady=(4,2))
        ttk.Separator(hi).pack(fill="x",pady=7)
        self._icon_label(hi,"Combined Highlights","film",size=18,font=("Segoe UI",10,"bold")).pack(anchor="w")
        ttk.Label(hi,text="Exports the generated individual clips using the shared Match / Video name above.").pack(anchor="w",pady=2)
        export_row=ttk.Frame(hi); export_row.pack(fill="x",pady=3)
        self.export_btn=self._icon_button(export_row,text="Export combined highlights",command=self._export_combined)
        self.export_btn.pack(side="left")
        self.stop_export_btn=self._icon_button(export_row,text="Stop highlights",command=self._stop_combined_export,state="disabled")
        self.stop_export_btn.pack(side="left",padx=8)
        ttk.Progressbar(hi,maximum=100,variable=self.export_progress).pack(fill="x",pady=4)
        export_timing=ttk.Frame(hi); export_timing.pack(fill="x")
        ttk.Label(export_timing,textvariable=self.export_elapsed).pack(side="left")
        ttk.Label(export_timing,textvariable=self.export_eta).pack(side="right")
        ttk.Label(hi,textvariable=self.export_status,wraplength=1100).pack(anchor="w",pady=(5,2))
        self.video_base_name.trace_add("write",lambda *_:self._update_filename_preview())
        self._update_filename_preview()

    def _build_full_match_tab(self, prod):
        self._icon_label(prod,"Full Match Generation","file-video",size=23,font=("Segoe UI",14,"bold")).pack(anchor="w",pady=(0,6))
        ttk.Label(prod,text="Choose a Falcon recording and Match / Video name specifically for this Full Match export.",wraplength=1100).pack(anchor="w",pady=(0,10))

        ttk.Label(prod,text="Select a downloaded Falcon recording (.mp4)",font=("Segoe UI",10,"bold")).pack(anchor="w")
        source_row=ttk.Frame(prod); source_row.pack(fill="x",pady=(5,8))
        ttk.Entry(source_row,textvariable=self.full_video).pack(side="left",fill="x",expand=True)
        self._icon_button(source_row,text="Browse…",command=self._browse_full_video).pack(side="left",padx=8)

        ttk.Label(prod,text="Match / Video name",font=("Segoe UI",10,"bold")).pack(anchor="w")
        ttk.Entry(prod,textvariable=self.full_video_base_name).pack(fill="x",pady=(5,3))
        self.full_match_filename_preview=tk.StringVar()
        ttk.Label(prod,textvariable=self.full_match_filename_preview,foreground="#555").pack(anchor="w",pady=(0,10))
        self.full_video.trace_add("write",self._save_full_match_selection)
        self.full_video_base_name.trace_add("write",self._update_full_match_filename_preview)
        self._update_full_match_filename_preview()

        ttk.Separator(prod).pack(fill="x",pady=8)
        ttk.Label(prod,text="Full Match export",font=("Segoe UI",12,"bold")).pack(anchor="w")
        ttk.Label(prod,text="Configure intros, outro, audio and output quality in Settings → Full Match Generation.",wraplength=1100).pack(anchor="w",pady=(4,8))
        full_action_row=ttk.Frame(prod); full_action_row.pack(anchor="w",fill="x",pady=5)
        self.full_export_btn=self._icon_button(full_action_row,text="Export Full Match",command=self._export_full_match)
        self.full_export_btn.pack(side="left")
        self.full_stop_btn=self._icon_button(full_action_row,text="Stop Full Match",command=self._stop_full_match,state="disabled")
        self.full_stop_btn.pack(side="left",padx=8)
        self.full_percent_label=ttk.Label(prod,text="0%",font=("Segoe UI",11,"bold")); self.full_percent_label.pack(anchor="e")
        self.full_progressbar=ttk.Progressbar(prod,maximum=100,variable=self.full_progress,mode="determinate")
        self.full_progressbar.pack(fill="x",pady=4)
        self._full_progress_indeterminate=False
        timing=ttk.Frame(prod); timing.pack(fill="x")
        ttk.Label(timing,textvariable=self.full_elapsed).pack(side="left")
        ttk.Label(timing,textvariable=self.full_eta).pack(side="right")
        ttk.Label(prod,textvariable=self.full_status,wraplength=1100).pack(anchor="w",pady=(5,2))
        ttk.Label(prod,textvariable=self.full_detail,wraplength=1100,foreground="#555").pack(anchor="w",pady=(0,8))

    def _browse_full_video(self):
        current=Path(self.full_video.get()).expanduser() if self.full_video.get().strip() else Path.home()
        initialdir=str(current.parent if current.is_file() else current)
        path=filedialog.askopenfilename(initialdir=initialdir,title="Choose Full Match Falcon recording",
                                        filetypes=[("MP4 video","*.mp4"),("All files","*.*")])
        if path:
            self.full_video.set(path)

    def _save_full_match_selection(self,*_):
        """Persist the Full Match source recording separately from output-name fields."""
        if not hasattr(self,"full_video"):
            return
        try:
            cfg=read_config()
            full_cfg=dict(cfg.get("full_match",{}))
            full_cfg["source_video"]=self.full_video.get().strip()
            full_cfg.pop("video_base_name",None)
            cfg["full_match"]=full_cfg
            write_config(cfg)
        except OSError as exc:
            self._log_event("ERROR",f"Could not save Full Match selection: {exc}")

    def _update_full_match_filename_preview(self,*_):
        if not hasattr(self,"full_match_filename_preview"):
            return
        name=self.full_video_base_name.get().strip()
        safe=Path(name).stem if name else "[video name]"
        self.full_match_filename_preview.set(f"Full Match - {safe}.mp4")

    def _build_thumbnail_tab(self, page):
        self._add_page_heading(page, "Thumbnail Frame Picker", "Choose an MP4, preview an exact frame and save a high-quality JPG thumbnail.")
        self.thumbnail_source=tk.StringVar(value="")
        self.thumbnail_time=tk.DoubleVar(value=1.1)
        self.thumbnail_time_text=tk.StringVar(value="1.100")
        self.thumbnail_duration=tk.DoubleVar(value=0.0)
        source_row=ttk.Frame(page); source_row.pack(fill="x",pady=(0,8))
        ttk.Entry(source_row,textvariable=self.thumbnail_source).pack(side="left",fill="x",expand=True)
        self._icon_button(source_row,text="Browse…",command=self._browse_thumbnail_video).pack(side="left",padx=8)
        self.thumbnail_preview_label=ttk.Label(page,text="Choose a video, then select Preview selected frame.",anchor="center")
        self.thumbnail_preview_label.pack(fill="both",expand=True,padx=4,pady=8)
        time_row=ttk.Frame(page); time_row.pack(fill="x",pady=(4,2))
        ttk.Label(time_row,text="Frame time (seconds):").pack(side="left")
        time_entry=ttk.Entry(time_row,textvariable=self.thumbnail_time_text,width=12)
        time_entry.pack(side="left",padx=(6,12))
        ttk.Label(time_row,text="Enter a precise time or use the slider below.",foreground="#666").pack(side="left")
        self.thumbnail_scale=ttk.Scale(page,from_=0,to=10,variable=self.thumbnail_time,orient="horizontal")
        self.thumbnail_scale.pack(fill="x",pady=(2,6))
        self.thumbnail_time.trace_add("write",self._sync_thumbnail_time_text)
        time_entry.bind("<Return>",self._apply_thumbnail_time)
        time_entry.bind("<FocusOut>",self._apply_thumbnail_time)
        action_row=ttk.Frame(page); action_row.pack(fill="x",pady=8)
        self._icon_button(action_row,text="Preview selected frame",command=self._preview_thumbnail_frame).pack(side="left")
        self._icon_button(action_row,text="Generate JPG",command=self._save_thumbnail_frame).pack(side="left",padx=8)
        ttk.Label(page,text="The JPG is saved beside the selected video. This is a separate manual operation.",foreground="#666").pack(anchor="w")
        self._thumb_photo=None

    def _build_logs_tab(self, logs):
        self._add_page_heading(logs, "Logs", "Application and camera-download diagnostics. Use Select all to copy details when troubleshooting.")
        self._icon_label(logs,f"Detailed diagnostics are also saved to: {self.log_path}","file-text",size=18,wraplength=1100).pack(anchor="w",pady=(2,8))
        log_actions=ttk.Frame(logs); log_actions.pack(fill="x",pady=(0,6))
        self._icon_button(log_actions,text="Select all",command=self._select_all_log_display).pack(side="left")
        self._icon_button(log_actions,text="Clear display",command=self._clear_log_display).pack(side="left",padx=8)
        self._icon_button(log_actions,text="Open log file",command=lambda:self._open_path(self.log_path)).pack(side="left")
        log_frame=ttk.Frame(logs); log_frame.pack(fill="both",expand=True)
        self.log_text=tk.Text(log_frame,height=24,wrap="word",state="disabled")
        log_scroll=ttk.Scrollbar(log_frame,orient="vertical",command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scroll.set)
        log_scroll.pack(side="right",fill="y"); self.log_text.pack(side="left",fill="both",expand=True)

    def _build_settings_tab(self, settings):
        settings_nb=ttk.Notebook(settings); settings_nb.pack(fill="both",expand=True)
        self.settings_notebook = settings_nb
        self.settings_tab_icons = ["sun-moon", "workflow", "download", "scissors", "film", "file-video"]
        appearance_settings=ttk.Frame(settings_nb,padding=16)
        settings_nb.add(appearance_settings,text="Appearance",**self._tab_icon_options("sun-moon"))
        ttk.Label(appearance_settings,text="Application appearance",font=("Segoe UI",12,"bold")).grid(row=0,column=0,columnspan=2,sticky="w",pady=(0,10))
        ttk.Label(appearance_settings,text="Choose the colour theme used throughout the application.").grid(row=1,column=0,sticky="w",pady=6)
        theme_box=ttk.Combobox(appearance_settings,textvariable=self.ui_theme,state="readonly",values=["Light","Dark"],width=18)
        theme_box.grid(row=1,column=1,sticky="w",padx=10,pady=6)
        theme_box.bind("<<ComboboxSelected>>",self._change_ui_theme)
        ttk.Label(appearance_settings,text="Your choice is saved automatically and will be restored the next time you launch the suite.",wraplength=760).grid(row=2,column=0,columnspan=2,sticky="w",pady=(8,0))
        camera_settings=ttk.Frame(settings_nb,padding=16)
        hi_settings=ttk.Frame(settings_nb,padding=16); export_settings=ttk.Frame(settings_nb,padding=16); full_settings=ttk.Frame(settings_nb,padding=16)
        workflow_settings=ttk.Frame(settings_nb,padding=16)
        # Put Match Workflow first so the follow-on behaviour is easy to find.
        settings_nb.add(workflow_settings,text="Match Workflow",**self._tab_icon_options("workflow"))
        settings_nb.add(camera_settings,text="Camera Download",**self._tab_icon_options("download"))
        settings_nb.add(hi_settings,text="Highlight Generation",**self._tab_icon_options("scissors"))
        settings_nb.add(export_settings,text="Combined Highlights",**self._tab_icon_options("film"))
        settings_nb.add(full_settings,text="Full Match Generation",**self._tab_icon_options("file-video"))
        ttk.Label(camera_settings,text="Camera Download preferences",font=("Segoe UI",12,"bold")).grid(row=0,column=0,columnspan=3,sticky="w",pady=(0,10))
        downloader=self.downloader_panel
        ttk.Label(camera_settings,text="Days back to search").grid(row=1,column=0,sticky="w",pady=6)
        ttk.Spinbox(camera_settings,from_=1,to=730,width=10,textvariable=downloader.days_var).grid(row=1,column=1,sticky="w",padx=8)
        ttk.Label(camera_settings,text="Preferred Falcon IP (optional)").grid(row=2,column=0,sticky="w",pady=6)
        ttk.Entry(camera_settings,textvariable=downloader.ip_var,width=24).grid(row=2,column=1,sticky="w",padx=8)
        ttk.Label(
            camera_settings,
            text="Tried first. If it is not a verified Falcon, the suite automatically checks its last known address and scans the local network.",
            wraplength=780
        ).grid(row=2,column=2,sticky="w",padx=8,pady=6)
        ttk.Checkbutton(camera_settings,text="Rescan all recording days instead of using the local scan cache",variable=downloader.rescan_var).grid(row=3,column=1,sticky="w",pady=6)
        ttk.Label(camera_settings,text="Downloader language").grid(row=4,column=0,sticky="w",pady=6)
        lang_box=ttk.Combobox(camera_settings,textvariable=downloader.lang_var,state="readonly",values=["Italiano","English"],width=18)
        lang_box.grid(row=4,column=1,sticky="w",padx=8)
        lang_box.bind("<<ComboboxSelected>>",downloader._change_lang)
        self._icon_button(camera_settings,text="Save Camera Download settings",command=downloader.save_settings).grid(row=5,column=1,sticky="w",pady=10)
        camera_settings.columnconfigure(1,weight=1)

        ttk.Label(hi_settings,text="Highlight generation settings",font=("Segoe UI",12,"bold")).grid(row=0,column=0,columnspan=3,sticky="w",pady=(0,10))
        setting_rows=[
            ("Seconds before each marker",self.highlight_before),
            ("Seconds after each marker",self.highlight_after),
            ("Merge gap (seconds)",self.highlight_merge_gap),
            ("Track matching tolerance (seconds)",self.highlight_track_delta),
            ("Highlight output folder",self.highlight_output_folder),
        ]
        for row,(label,var) in enumerate(setting_rows,start=1):
            ttk.Label(hi_settings,text=label).grid(row=row,column=0,sticky="w",pady=5)
            ttk.Entry(hi_settings,textvariable=var,width=42).grid(row=row,column=1,sticky="ew",padx=8,pady=5)
        ttk.Checkbutton(hi_settings,text="Include start markers",variable=self.highlight_include_start).grid(row=6,column=1,sticky="w",pady=4)
        ttk.Checkbutton(hi_settings,text="Require Falcon track file",variable=self.highlight_require_track).grid(row=7,column=1,sticky="w",pady=4)
        ttk.Checkbutton(hi_settings,text="Overwrite existing highlight clips",variable=self.highlight_overwrite).grid(row=8,column=1,sticky="w",pady=4)
        ttk.Label(hi_settings,text="Falcon click markers are used to plan clips. A start marker can optionally be included.",wraplength=750).grid(row=9,column=0,columnspan=3,sticky="w",pady=(8,12))
        self._icon_button(hi_settings,text="Save highlight settings",command=self._save_highlight_settings).grid(row=10,column=1,sticky="w",pady=6)
        hi_settings.columnconfigure(1,weight=1)

        ttk.Label(export_settings,text="Combined highlights export settings",font=("Segoe UI",12,"bold")).grid(row=0,column=0,columnspan=3,sticky="w",pady=(0,10))
        export_fields=[
            ("Canva intro 1",self.combined_intro1,"video"),
            ("Canva intro 2",self.combined_intro2,"video"),
            ("Canva outro",self.combined_outro,"video"),
            ("Background music MP3",self.combined_music_file,"audio"),
        ]
        for row,(label,var,kind) in enumerate(export_fields,start=1):
            ttk.Label(export_settings,text=label).grid(row=row,column=0,sticky="w",pady=5)
            ttk.Entry(export_settings,textvariable=var).grid(row=row,column=1,sticky="ew",padx=8)
            self._icon_button(export_settings,text="Browse…",command=lambda v=var,k=kind:self._browse_setting_file(v,k)).grid(row=row,column=2,padx=4)
        ttk.Checkbutton(export_settings,text="Enable background music",variable=self.combined_music_enabled).grid(row=5,column=1,sticky="w",pady=4)
        ttk.Checkbutton(export_settings,text="Include original match audio",variable=self.combined_original_audio).grid(row=6,column=1,sticky="w",pady=4)
        ttk.Checkbutton(export_settings,text="Delete individual clips after successful export",variable=self.combined_cleanup).grid(row=7,column=1,sticky="w",pady=4)
        ttk.Checkbutton(export_settings,text="Try NVIDIA GPU (NVENC) for final video encoding (optional)",variable=self.combined_gpu_encoding).grid(row=8,column=1,sticky="w",pady=4)
        export_numeric=[
            ("Transition type",self.combined_transition,["Cross dissolve","Fade through black","Slide left","Slide right","Zoom in","Wipe","None"]),
            ("Transition duration (seconds)",self.combined_transition_seconds,None),
            ("Music volume (0–1)",self.combined_music_volume,None),
            ("Music fade-out before restart (seconds)",self.combined_music_fade,None),
            ("JPG thumbnail capture time (seconds)",self.combined_thumbnail_time,None),
            ("Target H.264 video bitrate (kbps)",self.combined_video_bitrate,None),
        ]
        for row,(label,var,choices) in enumerate(export_numeric,start=9):
            ttk.Label(export_settings,text=label).grid(row=row,column=0,sticky="w",pady=5)
            if choices:
                ttk.Combobox(export_settings,textvariable=var,state="readonly",values=choices).grid(row=row,column=1,sticky="w",padx=8)
            else:
                ttk.Entry(export_settings,textvariable=var,width=14).grid(row=row,column=1,sticky="w",padx=8)
        ttk.Label(export_settings,text="Default video bitrate is 27,500 kbps (27.5 Mbps), with a 30 Mbps peak limit. Audio is AAC 192 kbps at 44.1 kHz. GPU encoding is off by default to preserve the existing libx264 output. Enable it to test NVENC: only final H.264 encoding moves to the GPU; transitions, scaling and audio mixing stay on the CPU. Encoder quality can differ, so compare the result before adopting it.",wraplength=850).grid(row=15,column=0,columnspan=3,sticky="w",pady=(8,10))
        self._icon_button(export_settings,text="Save combined export settings",command=self._save_combined_settings).grid(row=16,column=1,sticky="w",pady=6)
        export_settings.columnconfigure(1,weight=1)

        ttk.Label(full_settings,text="Full Match export settings",font=("Segoe UI",12,"bold")).grid(row=0,column=0,columnspan=3,sticky="w",pady=(0,10))
        full_fields=[("Canva intro 1",self.full_intro1,"video"),("Canva intro 2",self.full_intro2,"video"),("Canva outro",self.full_outro,"video"),("Background music",self.full_music_file,"audio")]
        for row,(label,var,kind) in enumerate(full_fields,start=1):
            ttk.Label(full_settings,text=label).grid(row=row,column=0,sticky="w",pady=5)
            ttk.Entry(full_settings,textvariable=var).grid(row=row,column=1,sticky="ew",padx=8)
            self._icon_button(full_settings,text="Browse…",command=lambda v=var,k=kind:self._browse_setting_file(v,k)).grid(row=row,column=2,padx=4)
        ttk.Label(full_settings,text="Audio mode").grid(row=5,column=0,sticky="w",pady=5)
        ttk.Combobox(full_settings,textvariable=self.full_audio_mode,state="readonly",values=["none","original","background"],width=18).grid(row=5,column=1,sticky="w",padx=8)
        ttk.Label(full_settings,text="Video output mode").grid(row=6,column=0,sticky="w",pady=5)
        ttk.Combobox(full_settings,textvariable=self.full_export_mode,state="readonly",values=["Original Quality","YouTube Optimised"],width=22).grid(row=6,column=1,sticky="w",padx=8)
        for row,(label,var) in enumerate([("YouTube target video bitrate (kbps)",self.full_youtube_bitrate),("Background music volume (0–1)",self.full_music_volume),("JPG thumbnail capture time (seconds)",self.full_thumbnail_time),("FFmpeg preset (graphics)",self.full_preset),("CRF for graphic preparation",self.full_crf)],start=7):
            ttk.Label(full_settings,text=label).grid(row=row,column=0,sticky="w",pady=5)
            ttk.Entry(full_settings,textvariable=var,width=22).grid(row=row,column=1,sticky="w",padx=8)
        ttk.Label(full_settings,text="Original Quality preserves the Falcon video stream where compatible. YouTube Optimised uses the tested NVDEC/NVENC workflow where available, with a YouTube-compatible 4K/30fps, yuv420p and Rec.709 SDR MP4. The target bitrate defaults to 27,700 kbps.",wraplength=850).grid(row=12,column=0,columnspan=3,sticky="w",pady=(8,10))
        self._icon_button(full_settings,text="Save Full Match settings",command=self._save_full_settings).grid(row=13,column=1,sticky="w",pady=6)
        full_settings.columnconfigure(1,weight=1)

        self._build_workflow_settings_tab(workflow_settings)

    def _browse_thumbnail_video(self):
        path=filedialog.askopenfilename(title="Choose video for thumbnail",filetypes=[("MP4 video","*.mp4"),("All files","*.*")])
        if path:
            self.thumbnail_source.set(path)

    def _sync_thumbnail_time_text(self,*_):
        if hasattr(self,"thumbnail_time_text"):
            value=f"{self.thumbnail_time.get():.3f}"
            if self.thumbnail_time_text.get()!=value:
                self.thumbnail_time_text.set(value)

    def _apply_thumbnail_time(self,_event=None):
        try:
            value=float(self.thumbnail_time_text.get().strip())
            if value < 0:
                raise ValueError
            if self.thumbnail_duration.get()>0:
                value=min(value,max(0,self.thumbnail_duration.get()-0.001))
            self.thumbnail_time.set(value)
            self.thumbnail_time_text.set(f"{value:.3f}")
        except ValueError:
            messagebox.showerror("Invalid time","Enter a time in seconds, for example 12.350.")
            self.thumbnail_time_text.set(f"{self.thumbnail_time.get():.3f}")
        return "break"

    def _preview_thumbnail_frame(self):
        path=Path(self.thumbnail_source.get()).expanduser()
        if not path.is_file():
            messagebox.showerror("Choose a video","Select an existing MP4."); return
        ffmpeg=shutil.which("ffmpeg"); ffprobe=shutil.which("ffprobe")
        if not ffmpeg or not ffprobe:
            messagebox.showerror("FFmpeg not found","Install the bundled FFmpeg runtime using Install-FFmpeg.ps1."); return
        try:
            probe=subprocess.run([ffprobe,"-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(path)],capture_output=True,text=True,check=True)
            duration=float(probe.stdout.strip())
            self.thumbnail_duration.set(duration)
            self.thumbnail_scale.configure(to=max(0.1,duration))
            self._apply_thumbnail_time()
            t=min(max(0,self.thumbnail_time.get()),max(0,duration-0.05))
            self.thumbnail_time.set(t)
            tmp=Path(tempfile.gettempdir())/"football_suite_thumbnail_preview.png"
            subprocess.run([ffmpeg,"-y","-loglevel","error","-ss",f"{t:.3f}","-i",str(path),"-frames:v","1","-vf","scale=900:506:force_original_aspect_ratio=decrease","-f","image2",str(tmp)],capture_output=True,check=True)
            self._thumb_photo=tk.PhotoImage(file=str(tmp))
            self.thumbnail_preview_label.configure(image=self._thumb_photo,text="")
        except Exception as exc:
            messagebox.showerror("Preview failed",str(exc))

    def _save_thumbnail_frame(self):
        path=Path(self.thumbnail_source.get()).expanduser()
        if not path.is_file():
            messagebox.showerror("Choose a video","Select an existing MP4."); return
        ffmpeg=shutil.which("ffmpeg")
        if not ffmpeg:
            messagebox.showerror("FFmpeg not found","Install the bundled FFmpeg runtime using Install-FFmpeg.ps1."); return
        self._apply_thumbnail_time()
        t=max(0,self.thumbnail_time.get()); output=path.with_suffix(".jpg")
        if output.exists() and not messagebox.askyesno("Replace JPG",f"{output.name} already exists. Replace it?"):
            return
        try:
            subprocess.run([ffmpeg,"-y","-loglevel","error","-ss",f"{t:.3f}","-i",str(path),"-frames:v","1","-q:v","2",str(output)],capture_output=True,check=True)
            if not output.is_file() or output.stat().st_size==0:
                raise RuntimeError("FFmpeg did not create a JPG.")
            messagebox.showinfo("Thumbnail created",f"JPG saved at {t:.3f} seconds:\n{output}")
        except Exception as exc:
            messagebox.showerror("Thumbnail failed",str(exc))

    def _update_filename_preview(self):
        name=self.video_base_name.get().strip()
        safe=Path(name).stem if name else "[video name]"
        self.highlight_filename_preview.set(f"Highlights - {safe}.mp4")

    def _browse_setting_file(self,var,kind):
        if kind=="audio":
            p=filedialog.askopenfilename(filetypes=[("MP3 audio","*.mp3"),("All files","*.*")])
        else:
            p=filedialog.askopenfilename(filetypes=[("MP4 video","*.mp4"),("All files","*.*")])
        if p: var.set(p)

    def _save_combined_settings(self):
        try:
            transition_seconds=float(self.combined_transition_seconds.get())
            volume=float(self.combined_music_volume.get())
            fade=float(self.combined_music_fade.get())
            thumb=float(self.combined_thumbnail_time.get())
            bitrate=int(self.combined_video_bitrate.get())
            if not 0 <= transition_seconds <= 3: raise ValueError("Transition duration must be between 0 and 3 seconds.")
            if not 0 <= volume <= 1: raise ValueError("Music volume must be between 0 and 1.")
            if fade < 0 or thumb < 0: raise ValueError("Fade-out and thumbnail times cannot be negative.")
            if not 5000 <= bitrate <= 100000: raise ValueError("Target video bitrate must be between 5,000 and 100,000 kbps.")
            cfg=read_config()
            cfg["combined_highlights"]={
                **self._combined_config(),
                "intro_1":self.combined_intro1.get().strip(),
                "intro_2":self.combined_intro2.get().strip(),
                "outro":self.combined_outro.get().strip(),
                "music_file":self.combined_music_file.get().strip(),
                "music_enabled":self.combined_music_enabled.get(),
                "original_audio_enabled":self.combined_original_audio.get(),
                "delete_clips_after_export":self.combined_cleanup.get(),
                "transition":self.combined_transition.get(),
                "transition_seconds":transition_seconds,
                "music_volume":volume,
                "music_fade_out":fade,
                "thumbnail_time_seconds":thumb,
                "video_bitrate_kbps":bitrate,
                "use_gpu_encoding":self.combined_gpu_encoding.get(),
            }
            cfg.pop("video_base_name",None)
            write_config(cfg)
            self.status.set("Combined highlights settings saved.")
            messagebox.showinfo("Settings saved","Combined highlights settings have been saved.")
        except (ValueError, OSError) as exc:
            messagebox.showerror("Could not save combined highlights settings",str(exc))

    def _save_highlight_settings(self):
        try:
            before=float(self.highlight_before.get())
            after=float(self.highlight_after.get())
            merge_gap=float(self.highlight_merge_gap.get())
            track_delta=float(self.highlight_track_delta.get())
            if before < 0 or after < 0: raise ValueError("Before/after times cannot be negative.")
            if merge_gap < 0: raise ValueError("Merge gap cannot be negative.")
            if track_delta < 0: raise ValueError("Track matching tolerance cannot be negative.")
            cfg=read_config()
            hi=dict(cfg.get("highlights",{}))
            hi.update({
                "before_seconds":before,"after_seconds":after,
                "highlight_merge_gap_seconds":merge_gap,
                "track_max_match_delta_seconds":track_delta,
                "output_folder":self.highlight_output_folder.get().strip() or "Highlights Clips",
                "marker_types":["click"],
                "include_start_marker":self.highlight_include_start.get(),
                "require_track_file":self.highlight_require_track.get(),
                "overwrite":self.highlight_overwrite.get(),
            })
            cfg["highlights"]=hi
            cfg.pop("video_base_name",None)
            write_config(cfg)
            self.status.set("Highlight settings saved to football_suite_config.json.")
            messagebox.showinfo("Settings saved","Highlight settings have been saved.")
        except ValueError as e:
            messagebox.showerror("Invalid setting",str(e))

    def _browse_dest(self):
        p=filedialog.askdirectory(initialdir=self.dest.get() or str(Path.home()),title="Choose recording destination")
        if p:
            self.dest.set(p); self._save_dest()

    def _save_dest(self):
        cfg=read_config(); cfg["recording_destination"]=self.dest.get().strip(); write_config(cfg)

    def _prepare_match(self):
        name=self.match_name.get().strip()
        if not name:
            messagebox.showerror("Match folder name","Enter a match folder name first."); return None
        destination=self.dest.get().strip()
        if not destination:
            messagebox.showerror("Destination","Choose a recording destination."); return None
        base=Path(destination).expanduser()
        # Prevent accidental path traversal while allowing normal match names.
        if name in (".","..") or Path(name).name != name or any(c in name for c in '<>:"/\\|?*'):
            messagebox.showerror("Invalid folder name","Use a folder name, not a path. Avoid: < > : \" / \\ | ? *"); return None
        folder=base/name
        raw=folder/"Raw Files"
        try:
            raw.mkdir(parents=True,exist_ok=True)
        except OSError as e:
            messagebox.showerror("Could not create folder",str(e)); return None
        self.match_folder=folder
        self.folder_label.configure(text=f"Match folder: {folder}\nDownload location: {raw}")
        cfg=read_config()
        cfg["recording_destination"]=self.dest.get().strip()
        cfg.pop("camera_match_name",None)
        write_config(cfg)
        return raw

    def _on_download_complete(self,destination,downloaded_files,errors=0):
        """Select the latest successfully downloaded MP4 and notify the user."""
        candidates=[]
        for value in downloaded_files or []:
            path=Path(value)
            try:
                if path.is_file() and path.stat().st_size>0:
                    candidates.append((path.stat().st_mtime_ns,path))
            except OSError:
                pass
        if candidates:
            latest=max(candidates,key=lambda item:item[0])[1]
            self.video.set(str(latest))
            self.full_video.set(str(latest))
            self.status.set(f"Download complete — recording selected for Highlight Generation and Full Match: {latest.name}")
            self.clip_status.set(f"Ready to preview and create highlights from {latest.name}")
            self._log_event("INFO",f"Downloaded recording selected for both Highlight Generation and Full Match: {latest}")
            names="\n".join(path.name for _,path in sorted(candidates,key=lambda item:item[0],reverse=True)[:5])
            more=f"\n…and {len(candidates)-5} more" if len(candidates)>5 else ""
            message=(f"Successfully downloaded {len(candidates)} recording(s).\n\n{names}{more}\n\nDestination:\n{destination}\n\nThe latest recording has been selected in Highlight Generation and Full Match.")
        else:
            self.status.set(f"Download operation finished. Files are in: {destination}")
            message=(f"No recording files were completed.\n\nDestination:\n{destination}\n\nCheck the Camera Download tab and Logs for details.")
        if errors:
            message += f"\n\n{errors} recording(s) reported errors. Check the Camera Download status and Logs."
        self._show_download_completion(message, bool(candidates) and not errors, bool(errors or not candidates))
        self._workflow_refresh()

    def _show_download_completion(self,message,success=True,warning=False):
        """Show completion details with an explicit choice of where to go next."""
        dialog=tk.Toplevel(self)
        dialog.title("Download complete" if success else "Download finished")
        dialog.transient(self)
        dialog.resizable(False,False)
        dialog.grab_set()
        body=ttk.Frame(dialog,padding=18)
        body.pack(fill="both",expand=True)
        heading="Download complete" if success else ("Download finished with issues" if warning else "Download finished")
        ttk.Label(body,text=heading,font=("Segoe UI",13,"bold")).pack(anchor="w",pady=(0,8))
        ttk.Label(body,text=message,justify="left",wraplength=560).pack(anchor="w")
        actions=ttk.Frame(body)
        actions.pack(fill="x",pady=(18,0))
        def close_to(page=None):
            try:
                dialog.grab_release()
            except tk.TclError:
                pass
            dialog.destroy()
            if page is not None:
                self._select_main_page(page)
                self._workflow_refresh()
        self._icon_button(actions,text="Stay on Camera Download",command=lambda:close_to()).pack(side="right")
        self._icon_button(actions,text="Return to Match Workflow",command=lambda:close_to(self.workflow_page)).pack(side="right",padx=(0,8))
        dialog.protocol("WM_DELETE_WINDOW",lambda:close_to())
        dialog.update_idletasks()
        x=self.winfo_rootx()+(self.winfo_width()-dialog.winfo_width())//2
        y=self.winfo_rooty()+(self.winfo_height()-dialog.winfo_height())//2
        dialog.geometry(f"+{max(0,x)}+{max(0,y)}")
        dialog.wait_window()

    def _on_app_close(self):
        panel=self.downloader_panel
        active_camera=bool(panel is not None and panel.worker and panel.worker.is_alive())
        active_clips=hasattr(self,"clip_cancel") and self.make_btn is not None and str(self.make_btn.cget("state"))=="disabled"
        active_combined=hasattr(self,"combined_cancel") and self.export_btn is not None and str(self.export_btn.cget("state"))=="disabled"
        active_full=hasattr(self,"full_cancel") and self.full_export_btn is not None and str(self.full_export_btn.cget("state"))=="disabled"
        if active_camera or active_clips or active_combined or active_full:
            if not messagebox.askyesno("Exit", "An operation is still running. Stop active work and close the suite?"):
                return
            if active_camera: panel.cancel.set()
            if active_clips: self.clip_cancel.set()
            if active_combined: self.combined_cancel.set()
            if active_full: self.full_cancel.set()
        self.destroy()

    def _browse_video(self):
        start=str(self.match_folder/"Raw Files") if self.match_folder else self.dest.get()
        p=filedialog.askopenfilename(initialdir=start,filetypes=[("MP4 video","*.mp4"),("All files","*.*")])
        if p: self.video.set(p)

    def _make_highlights(self):
        p=Path(self.video.get()).expanduser()
        if not p.is_file():
            messagebox.showerror("Select a recording","Choose an existing MP4 recording first.")
            self._workflow_pipeline_active=False
            self._workflow_force_clip_overwrite=False
            return
        self.clip_cancel.clear()
        self.make_btn.configure(state="disabled")
        self.stop_clip_btn.configure(state="normal")
        if hasattr(self,"workflow_stop_clips_btn"):
            self.workflow_stop_clips_btn.configure(state="normal")
        if hasattr(self,"workflow_create_combined_btn"):
            self.workflow_create_combined_btn.configure(state="disabled")
        self.clip_progress.set(0)
        self.overall_progress.set(0)
        self._highlight_started_at=time.monotonic()
        self.clip_status.set("Validating Falcon sidecars…")
        self.status.set("Creating highlight clips…")
        self.clip_elapsed.set("Elapsed: 00:00")
        self.clip_eta.set("Remaining: estimating…")
        self._log_event("INFO",f"Starting highlight generation: source={p}")

        def progress(index,count,fraction,completed):
            self.after(0,lambda i=index,n=count,f=fraction,c=completed:self._progress(i,n,f,c))

        def worker():
            temporary_config=None
            try:
                run_config=CONFIG_PATH
                if getattr(self,"_workflow_force_clip_overwrite",False):
                    run_data=read_config()
                    hi=dict(run_data.get("highlights",{}))
                    hi["overwrite"]=True
                    run_data["highlights"]=hi
                    with tempfile.NamedTemporaryFile(
                        mode="w",encoding="utf-8",suffix=".json",
                        prefix="football-workflow-",delete=False
                    ) as handle:
                        json.dump(run_data,handle,indent=2)
                        temporary_config=Path(handle.name)
                    run_config=temporary_config
                mod=load_highlights()
                code=mod.run(p.resolve(),run_config,None,False,progress_callback=progress,
                             log_callback=lambda message:self._log_event("INFO",f"Highlight Generation: {message}"),
                             cancel_event=self.clip_cancel)
                self._log_event("INFO",f"Highlight generation worker returned code {code}.")
                self.after(0,lambda:self._finished(code,None))
            except Exception as e:
                if e.__class__.__name__ == "HighlightsCancelled":
                    self._log_event("INFO","Individual highlight clip generation cancelled by user.")
                    self.after(0,lambda:self._finished(-2,None,cancelled=True))
                else:
                    self._log_event("ERROR",f"Highlight generation failed: {e}")
                    self.after(0,lambda err=str(e):self._finished(1,err))
            finally:
                if temporary_config is not None:
                    try:
                        temporary_config.unlink(missing_ok=True)
                    except OSError as exc:
                        self._log_event("WARNING",f"Could not remove temporary workflow config {temporary_config}: {exc}")

        threading.Thread(target=worker,daemon=True).start()
    def _stop_clip_generation(self):
        if not self.clip_cancel.is_set():
            self.clip_cancel.set()
            self.clip_status.set("Stopping clip generation…")
            self.status.set("Stopping individual highlight clips…")
            self.stop_clip_btn.configure(state="disabled")
            if hasattr(self,"workflow_stop_clips_btn"):
                self.workflow_stop_clips_btn.configure(state="disabled")
            self._log_event("INFO", "Stop requested for individual highlight clip generation.")

    def _save_full_settings(self, show_confirmation=True):
        try:
            mode=self.full_audio_mode.get().strip().lower()
            if mode not in ("none","original","background"):
                raise ValueError("Choose None, Original or Background music.")
            volume=float(self.full_music_volume.get())
            thumb=float(self.full_thumbnail_time.get())
            crf=int(self.full_crf.get())
            export_mode=("youtube_optimised" if self.full_export_mode.get().strip().lower().startswith("youtube") else "original")
            youtube_bitrate=int(self.full_youtube_bitrate.get())
            if export_mode not in ("original","youtube_optimised"): raise ValueError("Choose Original or YouTube Optimised.")
            if not 8000 <= youtube_bitrate <= 50000: raise ValueError("YouTube bitrate must be between 8,000 and 50,000 kbps.")
            if not 0 <= volume <= 1: raise ValueError("Music volume must be between 0 and 1.")
            if thumb < 0: raise ValueError("Thumbnail time cannot be negative.")
            if not 0 <= crf <= 51: raise ValueError("CRF must be between 0 and 51.")
            if mode=="background" and not Path(self.full_music_file.get()).expanduser().is_file():
                raise ValueError("Select an existing background music file.")
            cfg=read_config()
            full_cfg=dict(cfg.get("full_match",{}))
            full_cfg.update({
                "intro_1":self.full_intro1.get().strip(),
                "intro_2":self.full_intro2.get().strip(),
                "outro":self.full_outro.get().strip(),
                "audio_mode":mode,
                "music_file":self.full_music_file.get().strip(),
                "music_volume":volume,
                "thumbnail_time_seconds":thumb,
                "export_mode":export_mode,
                "youtube_bitrate_kbps":youtube_bitrate,
                "preset":self.full_preset.get().strip() or "veryfast",
                "crf":crf,
            })
            cfg["full_match"]=full_cfg
            full_cfg["source_video"]=self.full_video.get().strip()
            full_cfg.pop("video_base_name",None)
            cfg["full_match"]=full_cfg
            write_config(cfg)
            self.status.set("Full Match settings saved.")
            if show_confirmation:
                messagebox.showinfo("Settings saved","Full Match settings have been saved.")
            return True
        except ValueError as exc:
            messagebox.showerror("Invalid Full Match setting",str(exc))
            return False

    def _export_full_match(self):
        source=Path(self.full_video.get()).expanduser()
        if not source.is_file():
            messagebox.showerror("Select a recording","Choose the Falcon MP4 on the Full Match Generation tab first."); return
        name=self.full_video_base_name.get().strip()
        if not name:
            messagebox.showerror("Video name","Enter the Match / Video name on the Full Match Generation tab first."); return
        if name in (".","..") or any(c in name for c in '<>:/\\|?*'):
            messagebox.showerror("Invalid video name","Enter a filename only, without folder paths or invalid characters."); return
        match_root=source.parent.parent if source.parent.name.lower()=="raw files" else source.parent
        output=match_root/(f"Full Match - {Path(name).stem}.mp4")
        if output.exists() and not messagebox.askyesno("Overwrite Full Match",f"{output.name} already exists. Replace it?"): return
        # Export the settings currently visible in the UI, not stale values from the config file.
        if not self._save_full_settings(show_confirmation=False):
            return
        cfg=read_config(); settings=dict(cfg.get("full_match",{}))
        settings.setdefault("audio_mode","none"); settings.setdefault("thumbnail_time_seconds",1.1)
        settings.setdefault("preset","veryfast"); settings.setdefault("crf",18)
        if settings["audio_mode"]=="background" and not Path(settings.get("music_file","")).expanduser().is_file():
            messagebox.showerror("Background music","Select a valid background music file in Settings → Full Match Generation."); return
        import time
        self._full_started_at=time.monotonic()
        self._full_timer_running=True
        self.after(1000,self._tick_full_elapsed)
        self._log_event("INFO", f"Starting Full Match export: source={source}; output={output}; audio_mode={settings.get('audio_mode')}")
        if self._full_progress_indeterminate:
            self.full_progressbar.stop()
            self.full_progressbar.configure(mode="determinate")
            self._full_progress_indeterminate=False
        self.full_cancel.clear()
        self.full_export_btn.configure(state="disabled"); self.full_stop_btn.configure(state="normal")
        if hasattr(self,"workflow_full_export_btn"):
            self.workflow_full_export_btn.configure(state="disabled")
        if hasattr(self,"workflow_stop_full_btn"):
            self.workflow_stop_full_btn.configure(state="normal")
        self.full_progress.set(0)
        if hasattr(self,"workflow_full_percent"):
            self.workflow_full_percent.set("0%")
        self.full_percent_label.configure(text="0%"); self.full_status.set("Starting Full Match export…")
        self.full_detail.set("The exporter reports progress for each preparation, joining and audio stage."); self.full_elapsed.set("Elapsed: 00:00"); self.full_eta.set("Remaining: estimating…")
        def progress(value,message=None,elapsed=None,remaining=None,detail=None):
            def apply():
                pct=max(0,min(100,value*100))
                is_faststart=bool(detail and str(detail).startswith("FASTSTART:"))
                if is_faststart:
                    if not self._full_progress_indeterminate:
                        self.full_progressbar.configure(mode="indeterminate")
                        self.full_progressbar.start(12)
                        self._full_progress_indeterminate=True
                else:
                    if self._full_progress_indeterminate:
                        self.full_progressbar.stop()
                        self.full_progressbar.configure(mode="determinate")
                        self._full_progress_indeterminate=False
                    self.full_progress.set(pct)
                self.full_percent_label.configure(text=f"{pct:.0f}%")
                if hasattr(self,"workflow_full_percent"):
                    self.workflow_full_percent.set(f"{pct:.0f}%")
                if message:
                    self.full_status.set(message)
                    if "nvdec + nvenc" in message.lower():
                        self._full_stage_help=("Falcon HEVC is being decoded by NVIDIA NVDEC; "
                                               "NV12 frames are transferred to system memory and "
                                               "encoded as H.264 by NVIDIA NVENC.")
                    elif "compatibility re-encode" in message.lower():
                        self._full_stage_help=("Falcon video is being re-encoded for compatibility. "
                                               "This is the large recording and may take some time.")
                    elif "stream copy" in message.lower() or "joining" in message.lower():
                        self._full_stage_help=("Joining prepared MP4 segments using stream copy; "
                                               "the video is not being re-encoded.")
                    elif "graphic" in message.lower() or "intro" in message.lower() or "outro" in message.lower():
                        self._full_stage_help=("Encoding a short intro/outro graphic. The main Falcon "
                                               "recording is not being processed in this step.")
                    elif "youtube optimised" in message.lower():
                        self._full_stage_help=("Rendering the complete timeline as H.264 at the "
                                               "configured YouTube bitrate.")
                    elif "finalising mp4" in message.lower():
                        self._full_stage_help=("Writing the final MP4. The final fast-start index "
                                               "operation can be disk-intensive.")
                    elif "thumbnail" in message.lower():
                        self._full_stage_help="Extracting the selected thumbnail frame."
                    if getattr(self,"_last_full_stage",None)!=message:
                        self._log_event("INFO", f"Full Match stage: {message}")
                        self._last_full_stage=message
                if detail:
                    if is_faststart:
                        self.full_detail.set(str(detail).replace("FASTSTART: ",""))
                    else:
                        base=getattr(self,"_full_stage_help","")
                        self.full_detail.set((base+"  "+str(detail)).strip())
                import time
                total_elapsed=max(0,time.monotonic()-getattr(self,"_full_started_at",time.monotonic()))
                self.full_elapsed.set("Elapsed: "+self._format_clock(total_elapsed))
                if remaining is not None and value < 0.985:
                    self.full_eta.set("Current stage remaining: "+self._format_clock(max(0,remaining)))
                elif is_faststart:
                    self.full_eta.set("Finalising MP4 index — disk activity in progress…")
                elif value>=0.985:
                    self.full_eta.set("Remaining: finishing…")
                else:
                    self.full_eta.set("Current stage remaining: estimating…")
            self.after(0,apply)

        def worker():
            try:
                spec=importlib.util.spec_from_file_location("falcon_full_match_export",ROOT/"falcon_full_match_export.py")
                mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
                def full_match_log(message):
                    level = "WARNING" if (str(message).startswith("WARNING:") or
                                           "nvenc compatibility diagnosis" in str(message).lower()) else "DEBUG"
                    self._log_event(level, message)
                result=mod.export(source,output,settings,progress=progress,status=lambda m:self.after(0,lambda:self.full_status.set(m)),log=full_match_log,cancel_event=self.full_cancel)
                self.after(0,lambda:self._full_match_finished(result,None))
            except Exception as exc:
                if exc.__class__.__name__ == "FullMatchExportCancelled":
                    self._log_event("INFO", "Full Match generation cancelled by user.")
                    self.after(0,lambda:self._full_match_finished(None,None,cancelled=True))
                else:
                    self._log_event("ERROR", f"Full Match export failed: {exc}")
                    self.after(0,lambda err=str(exc):self._full_match_finished(None,err))
        threading.Thread(target=worker,daemon=True).start()

    def _stop_full_match(self):
        if not self.full_cancel.is_set():
            self.full_cancel.set()
            self.full_status.set("Stopping Full Match generation…")
            self.full_stop_btn.configure(state="disabled")
            if hasattr(self,"workflow_stop_full_btn"):
                self.workflow_stop_full_btn.configure(state="disabled")
            self._log_event("INFO", "Stop requested for Full Match generation.")

    def _tick_full_elapsed(self):
        if not getattr(self,"_full_timer_running",False):
            return
        elapsed=max(0,time.monotonic()-getattr(self,"_full_started_at",time.monotonic()))
        self.full_elapsed.set("Elapsed: "+self._format_clock(elapsed))
        self.after(1000,self._tick_full_elapsed)

    @staticmethod
    def _format_clock(seconds):
        seconds=max(0,int(seconds)); h,rem=divmod(seconds,3600); m,s=divmod(rem,60)
        return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

    def _full_match_finished(self,result,error,cancelled=False):
        self._full_timer_running=False
        if self._full_progress_indeterminate:
            self.full_progressbar.stop()
            self.full_progressbar.configure(mode="determinate")
            self._full_progress_indeterminate=False
        self.full_export_btn.configure(state="normal")
        self.full_stop_btn.configure(state="disabled")
        if hasattr(self,"workflow_stop_full_btn"):
            self.workflow_stop_full_btn.configure(state="disabled")
        if hasattr(self,"workflow_full_export_btn"):
            self.workflow_full_export_btn.configure(state="normal")
        if cancelled:
            self.full_status.set("Full Match generation stopped.")
            self.full_eta.set("Stopped")
            self.full_progress.set(0)
            self.full_percent_label.configure(text="Stopped")
            if hasattr(self,"workflow_full_percent"):
                self.workflow_full_percent.set("Stopped")
            self.status.set("Full Match generation stopped by user.")
            self._workflow_refresh()
            return
        if error:
            self.full_status.set("Full Match export failed.")
            self.full_eta.set("Remaining: —")
            self._log_event("ERROR",f"Full Match failed: {error}")
            messagebox.showerror("Full Match export failed",error)
            self._workflow_refresh()
            return
        self.full_progress.set(100)
        self.full_percent_label.configure(text="100%")
        if hasattr(self,"workflow_full_percent"):
            self.workflow_full_percent.set("100%")
        self.full_status.set("Full Match MP4 and intro thumbnail created successfully.")
        self._log_event("INFO",f"Full Match completed successfully: {result}")
        self.full_eta.set("Completed")
        self._show_export_complete("Full Match export completed",Path(result),Path(result).with_suffix(".jpg"))
        self._workflow_refresh()
    def _show_export_complete(self,title,video_path,thumb_path=None):
        win=tk.Toplevel(self); win.title(title); win.transient(self); win.grab_set(); win.resizable(False,False)
        body=ttk.Frame(win,padding=18); body.pack(fill="both",expand=True)
        self._icon_label(body,"Export completed successfully","circle-check",size=22,font=("Segoe UI",13,"bold"),foreground="#16803c").pack(anchor="w",pady=(0,12))
        ttk.Label(body,text="Video saved",font=("Segoe UI",10,"bold")).pack(anchor="w")
        ttk.Label(body,text=str(video_path),wraplength=620).pack(anchor="w",pady=(2,10))
        if thumb_path:
            ttk.Label(body,text="Thumbnail saved",font=("Segoe UI",10,"bold")).pack(anchor="w")
            ttk.Label(body,text=str(thumb_path),wraplength=620).pack(anchor="w",pady=(2,12))
        actions=ttk.Frame(body); actions.pack(fill="x",pady=(6,0))
        self._icon_button(actions,text="Open video",command=lambda:self._open_path(video_path)).pack(side="left")
        self._icon_button(actions,text="Open output folder",command=lambda:self._open_path(video_path.parent)).pack(side="left",padx=8)
        self._icon_button(actions,text="Close",command=win.destroy).pack(side="right")
        win.update_idletasks(); x=self.winfo_rootx()+(self.winfo_width()-win.winfo_width())//2; y=self.winfo_rooty()+(self.winfo_height()-win.winfo_height())//2
        win.geometry(f"+{x}+{y}")

    def _log_event(self, level, message):
        """Write diagnostics to disk and, when available, the Logs tab."""
        numeric=getattr(logging, str(level).upper(), logging.INFO)
        self.logger.log(numeric, str(message))
        def append():
            widget=getattr(self,"log_text",None)
            if widget is None: return
            widget.configure(state="normal")
            widget.insert("end", f"{time.strftime('%Y-%m-%d %H:%M:%S')} [{str(level).upper()}] {message}\n")
            widget.see("end")
            widget.configure(state="disabled")
        try:
            if threading.current_thread() is threading.main_thread(): append()
            else: self.after(0,append)
        except tk.TclError:
            pass

    def _select_all_log_display(self):
        self.log_text.focus_set()
        self.log_text.tag_remove(tk.SEL, "1.0", "end")
        self.log_text.tag_add(tk.SEL, "1.0", "end-1c")
        self.log_text.mark_set(tk.INSERT, "end-1c")
        self.log_text.see(tk.INSERT)

    def _clear_log_display(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0","end")
        self.log_text.configure(state="disabled")
        self._log_event("INFO","Log display cleared; log file retained.")

    @staticmethod
    def _open_path(path):
        import os
        try:
            if sys.platform.startswith("win"): os.startfile(str(path))
            elif sys.platform=="darwin": subprocess.Popen(["open",str(path)])
            else: subprocess.Popen(["xdg-open",str(path)])
        except Exception as exc: messagebox.showerror("Could not open",str(exc))

    @staticmethod
    def _parse_marker_time(text):
        value=str(text).strip()
        if not value:
            raise ValueError("Enter a marker time.")
        if ":" not in value:
            seconds=float(value)
        else:
            parts=value.split(":")
            if len(parts) != 3:
                raise ValueError("Use seconds or HH:MM:SS.mmm.")
            hours=int(parts[0]); minutes=int(parts[1]); seconds=float(parts[2])
            if hours < 0 or not 0 <= minutes < 60 or not 0 <= seconds < 60:
                raise ValueError("Marker time must be a valid HH:MM:SS.mmm value.")
            seconds=hours*3600+minutes*60+seconds
        if seconds < 0:
            raise ValueError("Marker time cannot be negative.")
        return round(seconds,3)

    def _edit_marker_points(self):
        video=Path(self.video.get()).expanduser()
        if not video.is_file():
            messagebox.showerror("Select a recording","Choose the Falcon MP4 first.")
            return
        try:
            mod=load_highlights()
            cfg,events,side,edits_path=mod.load_marker_events(video,CONFIG_PATH)
            cfg["marker_types"]=["click"]
        except Exception as exc:
            self._log_event("ERROR",f"Could not load marker points for editing: {exc}")
            messagebox.showerror("Could not load marker points",str(exc))
            return

        win=tk.Toplevel(self)
        win.title("Edit marker points")
        win.transient(self)
        win.geometry("980x680")
        win.minsize(820,560)
        body=ttk.Frame(win,padding=12)
        body.pack(fill="both",expand=True)
        ttk.Label(body,text=video.name,font=("Segoe UI",10,"bold")).pack(anchor="w",pady=(0,8))
        ttk.Label(body,text="Changes are saved to a separate marker-edit file. The original Falcon .mark file is not changed.",wraplength=920).pack(anchor="w",pady=(0,5))
        tree_frame=ttk.Frame(body)
        tree_frame.pack(fill="both",expand=True)
        tree=ttk.Treeview(tree_frame,columns=("index","time"),show="headings",selectmode="browse")
        for col,label,width in (("index","Marker",110),("time","Time",220)):
            tree.heading(col,text=label)
            tree.column(col,width=width,anchor="center")
        tree_scroll=ttk.Scrollbar(tree_frame,orient="vertical",command=tree.yview)
        tree.configure(yscrollcommand=tree_scroll.set)
        tree.pack(side="left",fill="both",expand=True)
        tree_scroll.pack(side="right",fill="y")
        state={"events":[dict(x) for x in events]}

        def fmt(seconds):
            return mod.format_time(float(seconds))

        def refresh(select_id=None):
            for item in tree.get_children():
                tree.delete(item)
            for item in sorted(state["events"],key=lambda x:(x["time_seconds"],x["marker_index"])):
                tree.insert("","end",iid=str(item["marker_index"]),values=(item["marker_index"],fmt(item["time_seconds"])))
            if select_id is not None and tree.exists(str(select_id)):
                tree.selection_set(str(select_id))
                tree.see(str(select_id))

        def selected_event():
            selected=tree.selection()
            if not selected:
                return None
            try:
                marker_id=int(selected[0])
            except ValueError:
                return None
            return next((x for x in state["events"] if int(x["marker_index"])==marker_id),None)

        def edit_selected():
            event=selected_event()
            if event is None:
                messagebox.showinfo("Select a marker","Select a marker point to edit.",parent=win)
                return
            marker_time=simpledialog.askstring("Edit marker time","Enter seconds or HH:MM:SS.mmm:",initialvalue=fmt(event["time_seconds"]),parent=win)
            if marker_time is None:
                return
            try:
                seconds=self._parse_marker_time(marker_time)
            except ValueError as exc:
                messagebox.showerror("Invalid marker time",str(exc),parent=win)
                return
            event["time_seconds"]=seconds
            refresh(event["marker_index"])

        def play_selected_clip():
            event=selected_event()
            if event is None:
                messagebox.showinfo("Select a marker","Select a marker point to preview its clip.",parent=win)
                return
            try:
                settings=read_config().get("highlights",{})
                before=float(settings.get("before_seconds",10))
                after=float(settings.get("after_seconds",3))
                duration=mod.probe_video_duration(video)
                start,length=workflow_marker_clip_window(event["time_seconds"],before,after,duration)
                ffplay=shutil.which("ffplay")
                if not ffplay:
                    raise FileNotFoundError("FFplay was not found. Reinstall the bundled FFmpeg tools.")
                subprocess.Popen([ffplay,"-fs","-autoexit","-ss",f"{start:.3f}","-t",f"{length:.3f}",str(video)])
                self._log_event("INFO",f"Playing marker {event['marker_index']} preview: start={start:.3f}s, duration={length:.3f}s (pre={before:g}s, post={after:g}s).")
            except Exception as exc:
                self._log_event("ERROR",f"Could not play marker clip preview: {exc}")
                messagebox.showerror("Could not play marker clip",str(exc),parent=win)

        def add_marker():
            marker_time=simpledialog.askstring("Add click marker","Enter seconds or HH:MM:SS.mmm:",parent=win)
            if marker_time is None:
                return
            try:
                seconds=self._parse_marker_time(marker_time)
            except ValueError as exc:
                messagebox.showerror("Invalid marker time",str(exc),parent=win)
                return
            marker_id=max([int(x["marker_index"]) for x in state["events"]] or [0])+1
            state["events"].append({"marker_index":marker_id,"type":"click","time_seconds":seconds})
            refresh(marker_id)

        def remove_marker():
            event=selected_event()
            if event is None:
                return
            state["events"]=[x for x in state["events"] if x is not event]
            refresh()

        def save_markers(close_after=False):
            if not state["events"]:
                messagebox.showerror("No marker points","At least one marker point is required. Add a marker or restore the original points before saving.",parent=win)
                return
            try:
                mod.save_marker_events(edits_path,state["events"])
                self._log_event("INFO",f"Saved {len(state['events'])} edited marker point(s): {edits_path}")
                preview_ok=self._preview_highlights()
                self._workflow_refresh()
                if preview_ok:
                    messagebox.showinfo(
                        "Marker points saved",
                        f"Saved {len(state['events'])} edited marker points and refreshed the planned clips ({len(self.preview_jobs)} planned).\n\nThe original Falcon .mark file is unchanged.",
                        parent=win
                    )
                    if close_after:
                        win.destroy()
                else:
                    self.clip_status.set("Marker edits saved, but the planned-clips preview could not be refreshed. Check the error and try Preview planned highlights.")
            except Exception as exc:
                messagebox.showerror("Could not save markers",str(exc),parent=win)

        def restore_original():
            if not edits_path.exists():
                messagebox.showinfo("Original markers","No marker override exists; the original Falcon markers are already active.",parent=win)
                return
            if not messagebox.askyesno("Restore original markers","Delete the edited marker overlay and use the original Falcon .mark file again?",parent=win):
                return
            try:
                edits_path.unlink()
                self._log_event("INFO",f"Removed edited marker overlay: {edits_path}")
                state["events"]=[dict(x) for x in mod.parse_mark_file(side["mark"],cfg)]
                refresh()
                preview_ok=self._preview_highlights()
                self._workflow_refresh()
                if preview_ok:
                    messagebox.showinfo("Original markers restored",f"Original Falcon markers restored and the planned clips have been refreshed ({len(self.preview_jobs)} planned).",parent=win)
                else:
                    self.clip_status.set("Original Falcon markers restored, but the preview could not be refreshed. Check the error and try Preview planned highlights.")
            except Exception as exc:
                messagebox.showerror("Could not restore markers",str(exc),parent=win)

        ttk.Label(body,text="Play clip uses the saved pre/post clip lengths from Settings → Highlight Generation.",foreground="#555").pack(anchor="w",pady=(6,0))
        actions=ttk.Frame(body)
        actions.pack(fill="x",pady=(9,0))
        for column in range(4):
            actions.columnconfigure(column,weight=1,uniform="marker-actions")
        action_specs=[
            ("Play clip",play_selected_clip,0,0),
            ("Edit time",edit_selected,0,1),
            ("Add click marker",add_marker,0,2),
            ("Remove",remove_marker,0,3),
            ("Restore original",restore_original,1,0),
            ("Save marker edits",lambda:save_markers(False),1,1),
            ("Save and close",lambda:save_markers(True),1,2),
        ]
        for label,command,row_index,column in action_specs:
            self._icon_button(actions,text=label,command=command,width=18).grid(
                row=row_index,column=column,sticky="ew",padx=3,pady=3
            )
        refresh()
    def _preview_highlights(self):
        video=Path(self.video.get()).expanduser()
        if not video.is_file(): messagebox.showerror("Select a recording","Choose the Falcon MP4 first."); return False
        try:
            mod=load_highlights(); cfg,events,side,edits_path=mod.load_marker_events(video,CONFIG_PATH)
            cfg["marker_types"]=["click"]
            events=[event for event in events if event.get("type")=="click" or (event.get("type")=="start" and cfg.get("include_start_marker",False))]
            if side["track"].is_file():
                points,_,_=mod.read_track_file(side["track"],cfg); events=mod.match_markers_to_track(events,points,cfg["track_max_match_delta_seconds"])
            elif cfg.get("require_track_file",True): raise mod.FalconHighlightsError(f"Track file not found: {side['track']}")
            duration=mod.probe_video_duration(video); self.preview_jobs=mod.build_clip_jobs(video,events,duration,cfg,log=lambda m:self._log_event("WARNING",m))
            for item in self.preview_tree.get_children(): self.preview_tree.delete(item)
            for job in self.preview_jobs:
                self.preview_tree.insert("","end",iid=str(job["clip_number"]),values=(job["clip_number"],mod.format_time(job["clip_start_seconds"]),mod.format_time(job["clip_end_seconds"]),job.get("merged_marker_count",1)))
            self.clip_status.set(f"Preview ready: {len(self.preview_jobs)} planned clips after merging markers.")
            self.status.set(f"Loaded {len(self.preview_jobs)} planned highlight previews.")
            self._log_event("INFO",f"Highlight preview created for {video}: {len(self.preview_jobs)} planned clips.")
            return True
        except Exception as exc:
            self._log_event("ERROR",f"Could not preview highlights for {video}: {exc}")
            messagebox.showerror("Could not preview highlights",str(exc))
            return False

    def _play_highlight_preview(self):
        selected=self.preview_tree.selection()
        if not selected: messagebox.showinfo("Select a preview","Select a planned highlight from the list first."); return
        job=self.preview_jobs[int(selected[0])-1]; video=Path(self.video.get()).expanduser()
        ffplay=shutil.which("ffplay")
        if not ffplay: messagebox.showerror("FFplay not found","Install the full FFmpeg package (including ffplay) and add its bin folder to PATH."); return
        try:
            subprocess.Popen([ffplay,"-fs","-autoexit","-ss",str(job["clip_start_seconds"]),"-t",str(job["clip_duration_seconds"]),str(video)])
            self._log_event("INFO",f"Playing highlight preview clip {job['clip_number']} from {video}.")
        except Exception as exc:
            self._log_event("ERROR",f"Could not start highlight preview: {exc}")
            messagebox.showerror("Could not start preview",str(exc))


    def _combined_config(self):
        cfg=read_config()
        defaults={
            "intro_1":"","intro_2":"","outro":"",
            "music_file":"","music_enabled":False,"music_volume":0.35,
            "music_fade_out":5,"original_audio_enabled":True,
            "transition":"Cross dissolve","transition_seconds":0.5,
            "delete_clips_after_export":False,"preset":"veryfast","crf":18,
            "thumbnail_time_seconds":1.1,"video_bitrate_kbps":27500,
            "use_gpu_encoding":False
        }
        saved=cfg.get("combined_highlights",{})
        return {**defaults,**(saved if isinstance(saved,dict) else {})}

    def _export_combined(self):
        video=Path(self.video.get()).expanduser()
        if not video.is_file():
            self._workflow_auto_full_match_pending=False
            messagebox.showerror("Select a recording","Choose the match MP4 first."); return
        # Use the same configured destination as individual clip generation.
        # This keeps the workflow and Combined Highlights aligned for both
        # match-root folders (e.g. ../Highlights Clips) and custom output paths.
        match_root = video.parent.parent if video.parent.name.lower() == "raw files" else video.parent
        hi_cfg=read_config().get("highlights",{})
        configured=Path(str(hi_cfg.get("output_folder","Highlights Clips"))).expanduser()
        clips_dir=configured if configured.is_absolute() else (video.parent/configured).resolve()
        clips=sorted(clips_dir.glob("*.mp4"))
        if not clips:
            self._workflow_auto_full_match_pending=False
            messagebox.showerror("No highlight clips",f"No individual clips found in:\n{clips_dir}\n\nCreate the highlight clips first."); return
        settings=self._combined_config()
        base_name=self.video_base_name.get().strip()
        if not base_name:
            self._workflow_auto_full_match_pending=False
            messagebox.showerror("Video name","Enter the Match / Video name on the Highlight Generation tab first."); return
        if base_name in (".","..") or any(c in base_name for c in '<>:"/\\|?*'):
            self._workflow_auto_full_match_pending=False
            messagebox.showerror("Invalid video name","Enter a filename only, without folder paths or invalid characters."); return
        cfg=read_config(); cfg.pop("video_base_name",None); write_config(cfg)
        output=match_root/(f"Highlights - {Path(base_name).stem}.mp4")
        if output.exists() and not messagebox.askyesno("Overwrite combined video",f"{output.name} already exists. Replace it?"):
            self._workflow_auto_full_match_pending=False
            return
        self.combined_cancel.clear()
        self._last_combined_logged_pct = -5  # reset progress-log milestones for every export
        self.export_btn.configure(state="disabled")
        self.stop_export_btn.configure(state="normal")
        if hasattr(self,"workflow_stop_export_btn"):
            self.workflow_stop_export_btn.configure(state="normal")
        if hasattr(self,"workflow_create_combined_btn"):
            self.workflow_create_combined_btn.configure(state="disabled")
        self.export_progress.set(0)
        self._combined_started_at=time.monotonic()
        self.export_elapsed.set("Elapsed: 00:00"); self.export_eta.set("Remaining: estimating…")
        self.status.set("Exporting combined highlights…")
        self.export_status.set("Starting export…")
        def progress(value,message=None):
            pct=max(0,min(100,int(value*100)))
            if pct >= self._last_combined_logged_pct + 5 or pct == 100:
                self._last_combined_logged_pct=pct
                self._log_event("INFO",f"Combined Highlights progress: {pct}%" + (f" — {message}" if message else ""))
            def apply():
                self.export_progress.set(value*100)
                elapsed=max(0,time.monotonic()-getattr(self,"_combined_started_at",time.monotonic()))
                self.export_elapsed.set("Elapsed: "+self._format_clock(elapsed))
                if value>=0.985:
                    self.export_eta.set("Remaining: finalising…")
                elif value>=0.02:
                    eta=elapsed*(1-value)/max(value,0.001)
                    self.export_eta.set("Estimated remaining: "+self._format_clock(eta))
                else:
                    self.export_eta.set("Remaining: estimating…")
                if message: self.export_status.set(message)
            self.after(0,apply)
        def status(message):
            level="WARNING" if str(message).lstrip().upper().startswith("WARNING:") else "INFO"
            self._log_event(level,f"Combined Highlights: {message}")
            self.after(0,lambda m=message:self.export_status.set(m))
        def worker():
            try:
                spec=importlib.util.spec_from_file_location("falcon_combined_export",ROOT/"falcon_combined_export.py")
                mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
                result=mod.export(clips_dir,output,settings,progress=progress,status=status,cancel_event=self.combined_cancel)
                self.after(0,lambda:self._combined_finished(result,None))
            except Exception as e:
                if e.__class__.__name__ == "ExportCancelled":
                    self._log_event("INFO", "Combined Highlights export cancelled by user.")
                    self.after(0,lambda:self._combined_finished(None,None,cancelled=True))
                else:
                    self._log_event("ERROR",f"Combined Highlights export failed: {e}")
                    self.after(0,lambda err=str(e):self._combined_finished(None,err))
        threading.Thread(target=worker,daemon=True).start()

    def _stop_combined_export(self):
        if not self.combined_cancel.is_set():
            self.combined_cancel.set()
            self.export_status.set("Stopping combined highlights export…")
            self.stop_export_btn.configure(state="disabled")
            if hasattr(self,"workflow_stop_export_btn"):
                self.workflow_stop_export_btn.configure(state="disabled")
            self._log_event("INFO", "Stop requested for combined highlights export.")

    def _combined_finished(self,result,error,cancelled=False):
        self.export_btn.configure(state="normal")
        self.stop_export_btn.configure(state="disabled")
        if hasattr(self,"workflow_stop_export_btn"):
            self.workflow_stop_export_btn.configure(state="disabled")
        if cancelled:
            self._workflow_auto_full_match_pending=False
            self.export_status.set("Export stopped.")
            self.export_eta.set("Stopped")
            self.status.set("Combined highlights export stopped by user.")
            self._log_event("INFO","Combined Highlights export stopped; incomplete output removed.")
            self._workflow_refresh()
            return
        if error:
            self._workflow_auto_full_match_pending=False
            self.export_status.set("Export failed — see error message.")
            self.status.set("Combined highlights export failed.")
            messagebox.showerror("Combined export failed",error)
            self._workflow_refresh()
        else:
            auto_full_match=bool(self._workflow_auto_full_match_pending)
            self._workflow_auto_full_match_pending=False
            self.export_progress.set(100)
            self.export_status.set("Finished successfully.")
            self.export_eta.set("Completed")
            self.status.set(f"Combined highlights created: {result}")
            self._workflow_refresh()
            if auto_full_match:
                self.export_status.set("Combined Highlights complete. Starting Full Match export…")
                self._log_event("INFO","Combined Highlights succeeded; automatically continuing to Full Match as configured.")
                self.after(250,self._workflow_start_full_match_after_combined)
            else:
                self._show_export_complete("Combined highlights completed",Path(result),Path(result).with_suffix(".jpg"))
    def _progress(self,index,count,fraction,completed):
        elapsed=max(0,time.monotonic()-(self._highlight_started_at or time.monotonic()))
        done=max(0,min(count,completed+fraction))
        remaining=(elapsed*(count-done)/done) if done>0 else None
        overall=min(100,((completed+fraction)/count)*100) if count else 0
        self.clip_status.set(f"Creating clip {index} of {count} — {fraction*100:.0f}%")
        self.clip_progress.set(fraction*100)
        self.overall_progress.set(overall)
        if hasattr(self,"clip_percent_label"):
            self.clip_percent_label.configure(text=f"{overall:.0f}%")
        self.clip_elapsed.set("Elapsed: "+self._format_clock(elapsed))
        self.clip_eta.set("Estimated remaining: "+self._format_clock(remaining) if remaining is not None else "Remaining: estimating…")

    def _finished(self,code,error,cancelled=False):
        self.make_btn.configure(state="normal")
        self.stop_clip_btn.configure(state="disabled")
        if hasattr(self,"workflow_stop_clips_btn"):
            self.workflow_stop_clips_btn.configure(state="disabled")
        pipeline_active=bool(getattr(self,"_workflow_pipeline_active",False))
        if cancelled:
            self._workflow_pipeline_active=False
            self._workflow_auto_full_match_pending=False
            self._workflow_force_clip_overwrite=False
            self.clip_status.set("Clip generation stopped. Completed clips were retained; the partial clip was removed.")
            self.clip_eta.set("Stopped")
            self.status.set("Individual highlight clip generation stopped by user.")
            self._log_event("INFO","Individual clip generation stopped; completed clips retained and partial clip removed.")
            self._workflow_refresh()
            return
        if error:
            self._workflow_pipeline_active=False
            self._workflow_auto_full_match_pending=False
            self._workflow_force_clip_overwrite=False
            self.status.set("Highlight generation failed.")
            self.clip_status.set("Highlight generation failed.")
            self.clip_eta.set("Remaining: —")
            self._log_event("ERROR",f"Highlight generation failed: {error}")
            messagebox.showerror("Highlight generation failed",error)
            self._workflow_refresh()
        elif code==0:
            self.clip_progress.set(100)
            self.overall_progress.set(100)
            if hasattr(self,"clip_percent_label"):
                self.clip_percent_label.configure(text="100%")
            self.clip_status.set("All individual highlight clips completed.")
            self.clip_eta.set("Completed")
            video=Path(self.video.get()).expanduser()
            hi_cfg=read_config().get("highlights",{})
            configured=Path(str(hi_cfg.get("output_folder","Highlights Clips")))
            out=configured if configured.is_absolute() else (video.parent/configured).resolve()
            manifest=out/f"{video.stem}_highlights_manifest.json"
            summary=""
            if manifest.is_file():
                try:
                    data=json.loads(manifest.read_text(encoding="utf-8"))
                    summary=(
                        f"\nSource markers selected: {data.get('source_marker_count','?')}"
                        f"\nHighlight clips after merging: {data.get('output_clip_count',len(data.get('clips',[])))}"
                        f"\nMarkers merged: {data.get('merged_marker_count','?')}"
                    )
                except (OSError,ValueError):
                    pass
            self.status.set(f"Highlight clips processed. Output: {out}")
            self._log_event("INFO",f"Highlight generation completed: {len(self.preview_jobs) if self.preview_jobs else 'planned'} clips; output={out}{summary}")
            self._workflow_refresh()
            if pipeline_active:
                self._workflow_pipeline_active=False
                self._workflow_force_clip_overwrite=False
                self.clip_status.set("Individual clips complete. Starting Combined Highlights export…")
                self.after(150,self._export_combined)
            else:
                self._workflow_pipeline_active=False
                self._workflow_force_clip_overwrite=False
                messagebox.showinfo("Highlights complete",f"Highlight clips processed.{summary}\n\nOutput folder:\n{out}")
        else:
            self._workflow_pipeline_active=False
            self._workflow_auto_full_match_pending=False
            self._workflow_force_clip_overwrite=False
            self.status.set("Highlight generation reported an error. See the Logs tab.")
            self._workflow_refresh()
if __name__=="__main__":
    Suite().mainloop()
