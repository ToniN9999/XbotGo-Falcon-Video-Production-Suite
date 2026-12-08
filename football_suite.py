#!/usr/bin/env python3
"""Football Match Production Suite v2.3.13."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, threading, shutil, time, tempfile, logging
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "football_suite_config.json"
DEFAULT_CONFIG = {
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

class Suite(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Football Match Production Suite v2.3.13")
        self.log_path = ROOT / "logs" / "football_suite.log"
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger("football_suite")
        self.logger.setLevel(logging.INFO)
        self.logger.handlers.clear()
        handler = logging.FileHandler(self.log_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        self.logger.addHandler(handler)
        self.logger.info("Application started; version 2.3.13")
        self.geometry("1200x850"); self.minsize(850,600)
        # Start maximised on Windows; retain a sensible resizable fallback elsewhere.
        try:
            self.state("zoomed")
        except tk.TclError:
            self.update_idletasks()
            self.geometry(f"{min(1400, self.winfo_screenwidth())}x{min(900, self.winfo_screenheight())}")
        cfg=read_config()
        hi_cfg=cfg.get("highlights",{})
        self.highlight_before=tk.StringVar(value=str(hi_cfg.get("before_seconds",10)))
        self.highlight_after=tk.StringVar(value=str(hi_cfg.get("after_seconds",3)))
        self.highlight_merge_gap=tk.StringVar(value=str(hi_cfg.get("highlight_merge_gap_seconds",8)))
        self.highlight_output_folder=tk.StringVar(value=str(hi_cfg.get("output_folder","Highlights Clips")))
        self.highlight_marker_types=tk.StringVar(value=", ".join(hi_cfg.get("marker_types",["click"])))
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
        self.dest=tk.StringVar(value=cfg["recording_destination"])
        self.match_name=tk.StringVar()
        self.video_base_name=tk.StringVar(value=str(cfg.get("video_base_name","")))
        self.match_folder=None
        self.video=tk.StringVar()
        self.status=tk.StringVar(value="Ready")
        self.clip_status=tk.StringVar(value="Waiting for highlight generation")
        self.clip_progress=tk.DoubleVar(value=0); self.overall_progress=tk.DoubleVar(value=0)
        self.make_btn=None
        self.export_btn=None
        self.downloader_process=None
        self.export_progress=tk.DoubleVar(value=0)
        self.export_status=tk.StringVar(value="Ready to export combined highlights.")
        self.full_progress=tk.DoubleVar(value=0)
        self.full_status=tk.StringVar(value="Ready to export the full match.")
        self.full_detail=tk.StringVar(value="")
        self.full_elapsed=tk.StringVar(value="Elapsed: 00:00")
        self.full_eta=tk.StringVar(value="Remaining: estimating…")
        self.preview_jobs=[]
        self._highlight_started_at=None
        self._full_timer_running=False
        self.export_elapsed=tk.StringVar(value="Elapsed: 00:00")
        self.export_eta=tk.StringVar(value="Remaining: estimating…")
        self._download_baseline={}
        self._build()

    def _make_scrollable_tab(self, notebook, padding=18):
        """Create a notebook page whose content remains reachable on small displays."""
        page=ttk.Frame(notebook)
        canvas=tk.Canvas(page,highlightthickness=0,borderwidth=0)
        scrollbar=ttk.Scrollbar(page,orient="vertical",command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right",fill="y")
        canvas.pack(side="left",fill="both",expand=True)
        content=ttk.Frame(canvas,padding=padding)
        window_id=canvas.create_window((0,0),window=content,anchor="nw")
        def update_scrollregion(_event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))
        def fit_content_width(event):
            canvas.itemconfigure(window_id,width=event.width)
        content.bind("<Configure>",update_scrollregion)
        canvas.bind("<Configure>",fit_content_width)
        def wheel(event):
            if getattr(event,"delta",0):
                canvas.yview_scroll(int(-event.delta/120),"units")
            elif getattr(event,"num",None)==4:
                canvas.yview_scroll(-3,"units")
            elif getattr(event,"num",None)==5:
                canvas.yview_scroll(3,"units")
        def bind_wheel(_event=None):
            canvas.bind_all("<MouseWheel>",wheel)
            canvas.bind_all("<Button-4>",wheel)
            canvas.bind_all("<Button-5>",wheel)
        def unbind_wheel(_event=None):
            canvas.unbind_all("<MouseWheel>")
            canvas.unbind_all("<Button-4>")
            canvas.unbind_all("<Button-5>")
        canvas.bind("<Enter>",bind_wheel)
        canvas.bind("<Leave>",unbind_wheel)
        return page,content

    def _build(self):
        head=ttk.Frame(self,padding=14); head.pack(fill="x")
        ttk.Label(head,text="Football Match Production Suite",font=("Segoe UI",18,"bold")).pack(anchor="w")
        ttk.Label(head,text="XbotGo Falcon • Download, prepare and produce match videos").pack(anchor="w",pady=(3,0))
        nb=ttk.Notebook(self); nb.pack(fill="both",expand=True,padx=12,pady=8)
        cam_page,cam=self._make_scrollable_tab(nb,18)
        hi_page,hi=self._make_scrollable_tab(nb,18)
        prod_page,prod=self._make_scrollable_tab(nb,18)
        settings_page,settings=self._make_scrollable_tab(nb,12)
        log_page,logs=self._make_scrollable_tab(nb,12)
        info_page,info=self._make_scrollable_tab(nb,18)
        nb.add(cam_page,text="1  Camera & Downloads"); nb.add(hi_page,text="2  Highlights"); nb.add(prod_page,text="3  Match Production"); nb.add(settings_page,text="4  Settings"); nb.add(log_page,text="5  Logs"); nb.add(info_page,text="6  Info & Help")
        ttk.Label(cam,text="Recording destination (top-level folder)",font=("Segoe UI",10,"bold")).grid(row=0,column=0,sticky="w")
        ttk.Entry(cam,textvariable=self.dest).grid(row=1,column=0,sticky="ew",pady=6)
        ttk.Button(cam,text="Browse…",command=self._browse_dest).grid(row=1,column=1,padx=8)
        ttk.Label(cam,text="New match folder name",font=("Segoe UI",10,"bold")).grid(row=2,column=0,sticky="w",pady=(14,0))
        ttk.Entry(cam,textvariable=self.match_name).grid(row=3,column=0,sticky="ew",pady=6)
        ttk.Label(cam,text="A match folder and its Raw Files folder are created automatically when you open the downloader.").grid(row=4,column=0,columnspan=2,sticky="w",pady=5)
        ttk.Button(cam,text="Open Falcon downloader",command=self._open_downloader).grid(row=5,column=0,sticky="w",pady=(14,5))
        self.folder_label=ttk.Label(cam,text="No match folder selected",foreground="#666"); self.folder_label.grid(row=6,column=0,columnspan=2,sticky="w",pady=5)
        cam.columnconfigure(0,weight=1)

        ttk.Label(hi,text="Select a downloaded Falcon recording (.mp4)",font=("Segoe UI",10,"bold")).pack(anchor="w")
        row=ttk.Frame(hi); row.pack(fill="x",pady=8)
        ttk.Entry(row,textvariable=self.video).pack(side="left",fill="x",expand=True)
        ttk.Button(row,text="Browse…",command=self._browse_video).pack(side="left",padx=8)
        ttk.Label(hi,text="Create marker-based highlight clips",font=("Segoe UI",10,"bold")).pack(anchor="w",pady=(16,4))
        ttk.Label(hi,text="Clips are written to the configured Highlights Clips folder.").pack(anchor="w")
        self.make_btn=ttk.Button(hi,text="Create / complete highlight clips",command=self._make_highlights)
        self.make_btn.pack(anchor="w",pady=14)
        preview_row=ttk.Frame(hi); preview_row.pack(fill="x",pady=(0,8))
        ttk.Button(preview_row,text="Preview planned highlights",command=self._preview_highlights).pack(side="left")
        ttk.Button(preview_row,text="Play selected preview",command=self._play_highlight_preview).pack(side="left",padx=8)
        ttk.Label(hi,text="Planned clips (preview before generating)").pack(anchor="w",pady=(4,2))
        self.preview_tree=ttk.Treeview(hi,columns=("number","start","end","markers"),show="headings",height=6)
        for col,label,width in (("number","Clip #",65),("start","Start",110),("end","End",110),("markers","Markers merged",130)):
            self.preview_tree.heading(col,text=label); self.preview_tree.column(col,width=width,anchor="center")
        self.preview_tree.pack(fill="x",pady=(0,8))
        ttk.Separator(hi).pack(fill="x",pady=8)
        ttk.Label(hi,textvariable=self.clip_status).pack(anchor="w",pady=(4,3))
        ttk.Label(hi,text="Current clip progress").pack(anchor="w")
        ttk.Progressbar(hi,maximum=100,variable=self.clip_progress).pack(fill="x",pady=(3,10))
        ttk.Label(hi,text="Overall progress").pack(anchor="w")
        ttk.Progressbar(hi,maximum=100,variable=self.overall_progress).pack(fill="x",pady=3)
        ttk.Separator(hi).pack(fill="x",pady=12)
        ttk.Label(hi,text="Combined YouTube highlights",font=("Segoe UI",10,"bold")).pack(anchor="w")
        ttk.Label(hi,text="The shared video name below is used for both Highlights and Full Match exports.").pack(anchor="w",pady=3)
        name_row=ttk.Frame(hi); name_row.pack(fill="x",pady=5)
        ttk.Label(name_row,text="Video name").pack(side="left")
        ttk.Entry(name_row,textvariable=self.video_base_name,width=42).pack(side="left",padx=8,fill="x",expand=True)
        self.highlight_filename_preview=tk.StringVar()
        ttk.Label(hi,textvariable=self.highlight_filename_preview,foreground="#555").pack(anchor="w",pady=(0,3))
        self.export_btn=ttk.Button(hi,text="Export combined highlights",command=self._export_combined)
        self.export_btn.pack(anchor="w",pady=8)
        ttk.Progressbar(hi,maximum=100,variable=self.export_progress).pack(fill="x",pady=4)
        export_timing=ttk.Frame(hi); export_timing.pack(fill="x")
        ttk.Label(export_timing,textvariable=self.export_elapsed).pack(side="left")
        ttk.Label(export_timing,textvariable=self.export_eta).pack(side="right")
        ttk.Label(hi,textvariable=self.export_status,wraplength=900).pack(anchor="w",pady=(2,4))
        self.video_base_name.trace_add("write",lambda *_:self._update_filename_preview())
        self._update_filename_preview()

        ttk.Label(prod,text="Production workspace",font=("Segoe UI",14,"bold")).pack(anchor="w",pady=(0,8))
        ttk.Label(prod,text="Choose the recording and name here. The same selections are shared with the Highlights tab.").pack(anchor="w")
        ttk.Label(prod,text="Falcon recording").pack(anchor="w",pady=(8,2))
        main_video_row=ttk.Frame(prod); main_video_row.pack(fill="x")
        ttk.Entry(main_video_row,textvariable=self.video).pack(side="left",fill="x",expand=True)
        ttk.Button(main_video_row,text="Browse…",command=self._browse_video).pack(side="left",padx=6)
        ttk.Label(prod,text="Match / video name").pack(anchor="w",pady=(8,2))
        ttk.Entry(prod,textvariable=self.video_base_name).pack(fill="x")
        ttk.Label(prod,text="Both export names update automatically from this field.",foreground="#666").pack(anchor="w",pady=(2,8))
        # The shared match/video name remains editable above and is used by both exports.
        self.full_match_filename_preview=tk.StringVar()
        ttk.Separator(prod).pack(fill="x",pady=10)
        ttk.Label(prod,text="Production actions",font=("Segoe UI",12,"bold")).pack(anchor="w",pady=(0,6))
        action_row=ttk.Frame(prod); action_row.pack(fill="x",pady=(0,10))
        self.make_btn_prod=ttk.Button(action_row,text="Create individual highlights",command=self._make_highlights)
        self.make_btn_prod.pack(side="left")
        self.export_btn_prod=ttk.Button(action_row,text="Export combined highlights",command=self._export_combined)
        self.export_btn_prod.pack(side="left",padx=8)
        ttk.Separator(prod).pack(fill="x",pady=14)
        ttk.Label(prod,text="Full Match YouTube export",font=("Segoe UI",12,"bold")).pack(anchor="w")
        ttk.Label(prod,text="Uses the original Falcon recording selected on the Highlights tab. Configure intros, outro and audio in Settings → Full Match.",wraplength=900).pack(anchor="w",pady=(4,8))
        self.full_export_btn=ttk.Button(prod,text="Export Full Match",command=self._export_full_match)
        self.full_export_btn.pack(anchor="w",pady=5)
        self.full_percent_label=ttk.Label(prod,text="0%",font=("Segoe UI",11,"bold")); self.full_percent_label.pack(anchor="e")
        self.full_progressbar=ttk.Progressbar(prod,maximum=100,variable=self.full_progress,mode="determinate")
        self.full_progressbar.pack(fill="x",pady=4)
        self._full_progress_indeterminate=False
        timing=ttk.Frame(prod); timing.pack(fill="x")
        ttk.Label(timing,textvariable=self.full_elapsed).pack(side="left")
        ttk.Label(timing,textvariable=self.full_eta).pack(side="right")
        ttk.Label(prod,textvariable=self.full_status,wraplength=900).pack(anchor="w",pady=(5,2))
        ttk.Label(prod,textvariable=self.full_detail,wraplength=900,foreground="#555").pack(anchor="w",pady=(0,8))
        ttk.Separator(prod).pack(fill="x",pady=8)
        ttk.Label(prod,text="Thumbnail frame picker",font=("Segoe UI",11,"bold")).pack(anchor="w")
        ttk.Label(prod,text="Choose any MP4 (for example, your intro) and select the exact frame for a JPG.",wraplength=900).pack(anchor="w",pady=(2,5))
        ttk.Button(prod,text="Open thumbnail frame picker…",command=self._open_thumbnail_picker).pack(anchor="w",pady=4)

        ttk.Label(logs,text="Application log",font=("Segoe UI",12,"bold")).pack(anchor="w")
        ttk.Label(logs,text=f"Detailed diagnostics are also saved to: {self.log_path}",wraplength=1000).pack(anchor="w",pady=(2,8))
        log_actions=ttk.Frame(logs); log_actions.pack(fill="x",pady=(0,6))
        ttk.Button(log_actions,text="Clear display",command=self._clear_log_display).pack(side="left")
        ttk.Button(log_actions,text="Open log file",command=lambda:self._open_path(self.log_path)).pack(side="left",padx=8)
        log_frame=ttk.Frame(logs); log_frame.pack(fill="both",expand=True)
        self.log_text=tk.Text(log_frame,height=24,wrap="word",state="disabled")
        log_scroll=ttk.Scrollbar(log_frame,orient="vertical",command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scroll.set)
        log_scroll.pack(side="right",fill="y"); self.log_text.pack(side="left",fill="both",expand=True)

        ttk.Label(info,text="Football Match Production Suite – Quick Guide",font=("Segoe UI",15,"bold")).pack(anchor="w",pady=(0,12))
        help_sections=[
            ("1. Camera & Downloads","Set the recording destination and match folder, then open the Falcon downloader. Recordings and Falcon sidecar files are stored under Raw Files."),
            ("2. Highlights","Select the original Falcon MP4, preview marker-based clips, generate individual clips, then export the combined highlights video."),
            ("3. Match Production","Choose the source recording and shared match name. Create individual highlights, export combined highlights, or export a Full Match."),
            ("4. Settings","Configure highlight windows, combined highlights transitions/audio, and Full Match intros, outro, audio and output quality."),
            ("5. Logs","Use the Logs tab to inspect FFmpeg commands, export stages, media properties and errors. The persistent log is stored in the application's logs folder."),
            ("Output folders","When the source is inside a Raw Files folder, final exports are saved in the parent match folder. Individual clips are stored in Highlights Clips."),
            ("Full Match quality modes","Original Quality preserves the Falcon video stream where compatible. YouTube Optimised uses one timestamp-normalising concat filter graph and H.264 encoding at a configurable bitrate, targeting your CapCut reference: 4K, 30fps, Rec.709 SDR and approximately 27.7 Mbps. This re-encodes the video and is lossy."),
        ]
        for heading,body in help_sections:
            ttk.Label(info,text=heading,font=("Segoe UI",11,"bold")).pack(anchor="w",pady=(8,2))
            ttk.Label(info,text=body,wraplength=1000,justify="left").pack(anchor="w",pady=(0,5))

        settings_nb=ttk.Notebook(settings); settings_nb.pack(fill="both",expand=True)
        hi_settings=ttk.Frame(settings_nb,padding=16); export_settings=ttk.Frame(settings_nb,padding=16); full_settings=ttk.Frame(settings_nb,padding=16)
        settings_nb.add(hi_settings,text="Highlight generation")
        settings_nb.add(export_settings,text="Combined export")
        settings_nb.add(full_settings,text="Full Match")
        ttk.Label(hi_settings,text="Highlight generation settings",font=("Segoe UI",12,"bold")).grid(row=0,column=0,columnspan=3,sticky="w",pady=(0,10))
        setting_rows=[
            ("Seconds before each marker",self.highlight_before),
            ("Seconds after each marker",self.highlight_after),
            ("Merge gap (seconds)",self.highlight_merge_gap),
            ("Track matching tolerance (seconds)",self.highlight_track_delta),
            ("Highlight output folder",self.highlight_output_folder),
            ("Marker types (comma-separated)",self.highlight_marker_types),
        ]
        for row,(label,var) in enumerate(setting_rows,start=1):
            ttk.Label(hi_settings,text=label).grid(row=row,column=0,sticky="w",pady=5)
            ttk.Entry(hi_settings,textvariable=var,width=42).grid(row=row,column=1,sticky="ew",padx=8,pady=5)
        ttk.Checkbutton(hi_settings,text="Include start markers",variable=self.highlight_include_start).grid(row=7,column=1,sticky="w",pady=4)
        ttk.Checkbutton(hi_settings,text="Require Falcon track file",variable=self.highlight_require_track).grid(row=8,column=1,sticky="w",pady=4)
        ttk.Checkbutton(hi_settings,text="Overwrite existing highlight clips",variable=self.highlight_overwrite).grid(row=9,column=1,sticky="w",pady=4)
        ttk.Label(hi_settings,text="Merge gap 8 means a following marker within 8 seconds after the current clip end is merged into the same clip.",wraplength=750).grid(row=10,column=0,columnspan=3,sticky="w",pady=(8,12))
        ttk.Button(hi_settings,text="Save highlight settings",command=self._save_highlight_settings).grid(row=11,column=1,sticky="w",pady=6)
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
            ttk.Button(export_settings,text="Browse…",command=lambda v=var,k=kind:self._browse_setting_file(v,k)).grid(row=row,column=2,padx=4)
        ttk.Checkbutton(export_settings,text="Enable background music",variable=self.combined_music_enabled).grid(row=5,column=1,sticky="w",pady=4)
        ttk.Checkbutton(export_settings,text="Include original match audio",variable=self.combined_original_audio).grid(row=6,column=1,sticky="w",pady=4)
        ttk.Checkbutton(export_settings,text="Delete individual clips after successful export",variable=self.combined_cleanup).grid(row=7,column=1,sticky="w",pady=4)
        export_numeric=[
            ("Transition type",self.combined_transition,["Cross dissolve","Fade through black","Slide left","Slide right","Zoom in","Wipe","None"]),
            ("Transition duration (seconds)",self.combined_transition_seconds,None),
            ("Music volume (0–1)",self.combined_music_volume,None),
            ("Music fade-out before restart (seconds)",self.combined_music_fade,None),
            ("JPG thumbnail capture time (seconds)",self.combined_thumbnail_time,None),
            ("Target H.264 video bitrate (kbps)",self.combined_video_bitrate,None),
        ]
        for row,(label,var,choices) in enumerate(export_numeric,start=8):
            ttk.Label(export_settings,text=label).grid(row=row,column=0,sticky="w",pady=5)
            if choices:
                ttk.Combobox(export_settings,textvariable=var,state="readonly",values=choices).grid(row=row,column=1,sticky="w",padx=8)
            else:
                ttk.Entry(export_settings,textvariable=var,width=14).grid(row=row,column=1,sticky="w",padx=8)
        ttk.Label(export_settings,text="Default video bitrate is 27,500 kbps (27.5 Mbps), with a 30 Mbps peak limit. Audio is AAC 192 kbps at 44.1 kHz. This is designed to keep 4K output near your previous CapCut file sizes.",wraplength=850).grid(row=14,column=0,columnspan=3,sticky="w",pady=(8,10))
        ttk.Button(export_settings,text="Save combined export settings",command=self._save_combined_settings).grid(row=15,column=1,sticky="w",pady=6)
        export_settings.columnconfigure(1,weight=1)

        ttk.Label(full_settings,text="Full Match export settings",font=("Segoe UI",12,"bold")).grid(row=0,column=0,columnspan=3,sticky="w",pady=(0,10))
        full_fields=[("Canva intro 1",self.full_intro1,"video"),("Canva intro 2",self.full_intro2,"video"),("Canva outro",self.full_outro,"video"),("Background music",self.full_music_file,"audio")]
        for row,(label,var,kind) in enumerate(full_fields,start=1):
            ttk.Label(full_settings,text=label).grid(row=row,column=0,sticky="w",pady=5)
            ttk.Entry(full_settings,textvariable=var).grid(row=row,column=1,sticky="ew",padx=8)
            ttk.Button(full_settings,text="Browse…",command=lambda v=var,k=kind:self._browse_setting_file(v,k)).grid(row=row,column=2,padx=4)
        ttk.Label(full_settings,text="Audio mode").grid(row=5,column=0,sticky="w",pady=5)
        ttk.Combobox(full_settings,textvariable=self.full_audio_mode,state="readonly",values=["none","original","background"],width=18).grid(row=5,column=1,sticky="w",padx=8)
        ttk.Label(full_settings,text="Video output mode").grid(row=6,column=0,sticky="w",pady=5)
        ttk.Combobox(full_settings,textvariable=self.full_export_mode,state="readonly",values=["Original Quality","YouTube Optimised"],width=22).grid(row=6,column=1,sticky="w",padx=8)
        for row,(label,var) in enumerate([("YouTube target video bitrate (kbps)",self.full_youtube_bitrate),("Background music volume (0–1)",self.full_music_volume),("JPG thumbnail capture time (seconds)",self.full_thumbnail_time),("FFmpeg preset (graphics)",self.full_preset),("CRF for graphic preparation",self.full_crf)],start=7):
            ttk.Label(full_settings,text=label).grid(row=row,column=0,sticky="w",pady=5)
            ttk.Entry(full_settings,textvariable=var,width=22).grid(row=row,column=1,sticky="w",padx=8)
        ttk.Label(full_settings,text="Original Quality preserves the Falcon video stream where compatible. YouTube Optimised decodes and joins all segments in one filter graph, then encodes H.264 at the selected target bitrate (default 27,700 kbps), 4K/30fps, yuv420p and Rec.709 SDR. This is benchmarked against your CapCut export (13.90 GB, 66:50, 27,718 kbps). Actual size varies with duration and audio.",wraplength=850).grid(row=12,column=0,columnspan=3,sticky="w",pady=(8,10))
        ttk.Button(full_settings,text="Save Full Match settings",command=self._save_full_settings).grid(row=13,column=1,sticky="w",pady=6)
        full_settings.columnconfigure(1,weight=1)
        ttk.Separator(self).pack(fill="x",padx=12,pady=4)
        ttk.Label(self,textvariable=self.status,anchor="w",padding=(14,7)).pack(fill="x")

    def _update_filename_preview(self):
        name=self.video_base_name.get().strip()
        safe=Path(name).stem if name else "[video name]"
        self.highlight_filename_preview.set(f"Highlights - {safe}.mp4")
        if hasattr(self,"full_match_filename_preview"):
            self.full_match_filename_preview.set(f"Full Match - {safe}.mp4")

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
                "export_mode":export_mode,
                "youtube_bitrate_kbps":youtube_bitrate,
                "video_bitrate_kbps":bitrate,
            }
            cfg["video_base_name"]=self.video_base_name.get().strip()
            write_config(cfg)
            self.status.set("Combined export settings saved.")
            messagebox.showinfo("Settings saved","Combined export settings have been saved.")
        except ValueError as exc:
            messagebox.showerror("Invalid setting",str(exc))

    def _save_highlight_settings(self):
        try:
            before=float(self.highlight_before.get())
            after=float(self.highlight_after.get())
            merge_gap=float(self.highlight_merge_gap.get())
            track_delta=float(self.highlight_track_delta.get())
            marker_types=[x.strip() for x in self.highlight_marker_types.get().split(",") if x.strip()]
            if before < 0 or after < 0: raise ValueError("Before/after times cannot be negative.")
            if merge_gap < 0: raise ValueError("Merge gap cannot be negative.")
            if track_delta < 0: raise ValueError("Track matching tolerance cannot be negative.")
            if not marker_types: raise ValueError("Enter at least one marker type.")
            cfg=read_config()
            hi=dict(cfg.get("highlights",{}))
            hi.update({
                "before_seconds":before,"after_seconds":after,
                "highlight_merge_gap_seconds":merge_gap,
                "track_max_match_delta_seconds":track_delta,
                "output_folder":self.highlight_output_folder.get().strip() or "Highlights Clips",
                "marker_types":marker_types,
                "include_start_marker":self.highlight_include_start.get(),
                "require_track_file":self.highlight_require_track.get(),
                "overwrite":self.highlight_overwrite.get(),
            })
            cfg["highlights"]=hi
            cfg["video_base_name"]=self.video_base_name.get().strip()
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
        base=Path(self.dest.get()).expanduser()
        if not str(base).strip():
            messagebox.showerror("Destination","Choose a recording destination."); return None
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
        self.folder_label.configure(text=f"Match folder: {folder}")
        self._save_dest()
        return raw

    def _open_downloader(self):
        raw=self._prepare_match()
        if raw is None: return
        if self.downloader_process is not None and self.downloader_process.poll() is None:
            self.status.set("Falcon downloader is already open.")
            return
        try:
            # Snapshot existing MP4s so we can identify the file downloaded in this session.
            self._download_baseline = {}
            for f in raw.glob("*.mp4"):
                try:
                    self._download_baseline[f.name] = (f.stat().st_size, f.stat().st_mtime_ns)
                except OSError:
                    pass
            self.downloader_process = subprocess.Popen(
                [sys.executable,str(ROOT/"falcon_gui.py"),"--dest",str(raw),
                 "--suite-config",str(CONFIG_PATH)], cwd=str(ROOT))
            self.status.set(f"Downloader opened — direct destination: {raw}")
            self.after(1000, self._check_downloader_closed)
        except Exception as e:
            messagebox.showerror("Could not open downloader",str(e))

    def _check_downloader_closed(self):
        proc=self.downloader_process
        if proc is None:
            return
        if proc.poll() is None:
            self.after(1000, self._check_downloader_closed)
            return
        self.downloader_process=None
        if self.match_folder is None:
            return
        raw=self.match_folder/"Raw Files"
        changed=[]
        for f in raw.glob("*.mp4"):
            try:
                st=f.stat()
                previous=self._download_baseline.get(f.name)
                current=(st.st_size,st.st_mtime_ns)
                if previous != current and st.st_size > 0:
                    changed.append((st.st_mtime_ns,f))
            except OSError:
                pass
        if changed:
            latest=max(changed,key=lambda item:item[0])[1]
            self.video.set(str(latest))
            self.status.set(f"Downloader closed — selected latest downloaded recording: {latest.name}")
            self.clip_status.set(f"Ready to create highlights from {latest.name}")
        else:
            self.status.set("Downloader closed — no newly downloaded MP4 was detected.")

    def _browse_video(self):
        start=str(self.match_folder/"Raw Files") if self.match_folder else self.dest.get()
        p=filedialog.askopenfilename(initialdir=start,filetypes=[("MP4 video","*.mp4"),("All files","*.*")])
        if p: self.video.set(p)

    def _make_highlights(self):
        p=Path(self.video.get()).expanduser()
        if not p.is_file():
            messagebox.showerror("Select a recording","Choose an existing MP4 recording first."); return
        self.make_btn.configure(state="disabled")
        if hasattr(self,"make_btn_prod"): self.make_btn_prod.configure(state="disabled")
        self.clip_progress.set(0); self.overall_progress.set(0)
        self._highlight_started_at=time.monotonic()
        self.clip_status.set("Validating Falcon sidecars…"); self.status.set("Creating highlight clips…")
        def progress(index,count,fraction,completed):
            self.after(0,lambda i=index,n=count,f=fraction,c=completed:self._progress(i,n,f,c))
        def worker():
            try:
                mod=load_highlights()
                code=mod.run(p.resolve(),CONFIG_PATH,None,False,progress_callback=progress)
                self.after(0,lambda:self._finished(code,None))
            except Exception as e:
                self.after(0,lambda err=str(e):self._finished(1,err))
        threading.Thread(target=worker,daemon=True).start()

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
            bitrate=int(self.full_match_bitrate.get()) if hasattr(self,"full_match_bitrate") else int(read_config().get("full_match",{}).get("video_bitrate_kbps",27500))
            if not 0 <= volume <= 1: raise ValueError("Music volume must be between 0 and 1.")
            if thumb < 0: raise ValueError("Thumbnail time cannot be negative.")
            if not 0 <= crf <= 51: raise ValueError("CRF must be between 0 and 51.")
            if mode=="background" and not Path(self.full_music_file.get()).expanduser().is_file():
                raise ValueError("Select an existing background music file.")
            cfg=read_config()
            cfg["full_match"]={
                "intro_1":self.full_intro1.get().strip(),
                "intro_2":self.full_intro2.get().strip(),
                "outro":self.full_outro.get().strip(),
                "audio_mode":mode,
                "music_file":self.full_music_file.get().strip(),
                "music_volume":volume,
                "thumbnail_time_seconds":thumb,
                "export_mode":export_mode,
                "youtube_bitrate_kbps":youtube_bitrate,
                "video_bitrate_kbps":bitrate,
                "preset":self.full_preset.get().strip() or "veryfast",
                "crf":crf,
            }
            write_config(cfg)
            self.status.set("Full Match settings saved.")
            if show_confirmation:
                messagebox.showinfo("Settings saved","Full Match settings have been saved.")
            return True
        except ValueError as exc:
            messagebox.showerror("Invalid Full Match setting",str(exc))
            return False

    def _export_full_match(self):
        source=Path(self.video.get()).expanduser()
        if not source.is_file():
            messagebox.showerror("Select a recording","Choose the original Falcon MP4 first."); return
        name=self.video_base_name.get().strip()
        if not name:
            messagebox.showerror("Video name","Enter the shared video name in the Production workspace first."); return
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
            messagebox.showerror("Background music","Select a valid background music file in Settings → Full Match."); return
        import time
        self._full_started_at=time.monotonic()
        self._full_timer_running=True
        self.after(1000,self._tick_full_elapsed)
        self._log_event("INFO", f"Starting Full Match export: source={source}; output={output}; audio_mode={settings.get('audio_mode')}")
        if self._full_progress_indeterminate:
            self.full_progressbar.stop()
            self.full_progressbar.configure(mode="determinate")
            self._full_progress_indeterminate=False
        self.full_export_btn.configure(state="disabled"); self.full_progress.set(0)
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
                result=mod.export(source,output,settings,progress=progress,status=lambda m:self.after(0,lambda:self.full_status.set(m)),log=lambda m:self._log_event("DEBUG",m))
                self.after(0,lambda:self._full_match_finished(result,None))
            except Exception as exc:
                self._log_event("ERROR", f"Full Match export failed: {exc}")
                self.after(0,lambda err=str(exc):self._full_match_finished(None,err))
        threading.Thread(target=worker,daemon=True).start()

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

    def _full_match_finished(self,result,error):
        self._full_timer_running=False
        if self._full_progress_indeterminate:
            self.full_progressbar.stop()
            self.full_progressbar.configure(mode="determinate")
            self._full_progress_indeterminate=False
        self.full_export_btn.configure(state="normal")
        if error:
            self.full_status.set("Full Match export failed."); self.full_eta.set("Remaining: —"); self._log_event("ERROR", f"Full Match failed: {error}")
            messagebox.showerror("Full Match export failed",error)
            return
        self.full_progress.set(100); self.full_percent_label.configure(text="100%")
        self.full_status.set("Full Match MP4 and intro thumbnail created successfully."); self._log_event("INFO", f"Full Match completed successfully: {result}")
        self.full_eta.set("Completed")
        self._show_export_complete("Full Match export completed",Path(result),Path(result).with_suffix(".jpg"))

    def _show_export_complete(self,title,video_path,thumb_path=None):
        win=tk.Toplevel(self); win.title(title); win.transient(self); win.grab_set(); win.resizable(False,False)
        body=ttk.Frame(win,padding=18); body.pack(fill="both",expand=True)
        ttk.Label(body,text="✓  Export completed successfully",font=("Segoe UI",13,"bold"),foreground="#16803c").pack(anchor="w",pady=(0,12))
        ttk.Label(body,text="Video saved",font=("Segoe UI",10,"bold")).pack(anchor="w")
        ttk.Label(body,text=str(video_path),wraplength=620).pack(anchor="w",pady=(2,10))
        if thumb_path:
            ttk.Label(body,text="Thumbnail saved",font=("Segoe UI",10,"bold")).pack(anchor="w")
            ttk.Label(body,text=str(thumb_path),wraplength=620).pack(anchor="w",pady=(2,12))
        actions=ttk.Frame(body); actions.pack(fill="x",pady=(6,0))
        ttk.Button(actions,text="Open video",command=lambda:self._open_path(video_path)).pack(side="left")
        ttk.Button(actions,text="Open output folder",command=lambda:self._open_path(video_path.parent)).pack(side="left",padx=8)
        ttk.Button(actions,text="Close",command=win.destroy).pack(side="right")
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

    def _preview_highlights(self):
        video=Path(self.video.get()).expanduser()
        if not video.is_file(): messagebox.showerror("Select a recording","Choose the Falcon MP4 first."); return
        try:
            mod=load_highlights(); cfg=mod.load_config(CONFIG_PATH)
            side=mod.sidecar_paths(video)
            if not side["mark"].is_file(): raise mod.FalconHighlightsError(f"Marker file not found: {side['mark']}")
            events=mod.parse_mark_file(side["mark"],cfg)
            if side["track"].is_file():
                points,_,_=mod.read_track_file(side["track"],cfg); events=mod.match_markers_to_track(events,points,cfg["track_max_match_delta_seconds"])
            elif cfg.get("require_track_file",True): raise mod.FalconHighlightsError(f"Track file not found: {side['track']}")
            duration=mod.probe_video_duration(video); self.preview_jobs=mod.build_clip_jobs(video,events,duration,cfg)
            for item in self.preview_tree.get_children(): self.preview_tree.delete(item)
            for job in self.preview_jobs:
                self.preview_tree.insert("","end",iid=str(job["clip_number"]),values=(job["clip_number"],mod.format_time(job["clip_start_seconds"]),mod.format_time(job["clip_end_seconds"]),job.get("merged_marker_count",1)))
            self.clip_status.set(f"Preview ready: {len(self.preview_jobs)} planned clips after merging markers.")
            self.status.set(f"Loaded {len(self.preview_jobs)} planned highlight previews.")
        except Exception as exc: messagebox.showerror("Could not preview highlights",str(exc))

    def _play_highlight_preview(self):
        selected=self.preview_tree.selection()
        if not selected: messagebox.showinfo("Select a preview","Select a planned highlight from the list first."); return
        job=self.preview_jobs[int(selected[0])-1]; video=Path(self.video.get()).expanduser()
        ffplay=shutil.which("ffplay")
        if not ffplay: messagebox.showerror("FFplay not found","Install the full FFmpeg package (including ffplay) and add its bin folder to PATH."); return
        try: subprocess.Popen([ffplay,"-fs","-autoexit","-ss",str(job["clip_start_seconds"]),"-t",str(job["clip_duration_seconds"]),str(video)])
        except Exception as exc: messagebox.showerror("Could not start preview",str(exc))


    def _open_thumbnail_picker(self):
        """Open a separate frame picker; it never runs automatically during video export."""
        win=tk.Toplevel(self); win.title("Choose JPG thumbnail frame"); win.geometry("760x600")
        win.transient(self)
        source_var=tk.StringVar(value=self.video.get().strip())
        time_var=tk.DoubleVar(value=1.1)
        duration_var=tk.DoubleVar(value=0.0)
        preview_label=ttk.Label(win,text="Choose a video, then load it to select a frame.")
        preview_label.pack(fill="both",expand=True,padx=12,pady=10)
        preview_label.configure(anchor="center")
        self._thumb_photo=None
        controls=ttk.Frame(win,padding=10); controls.pack(fill="x")
        pathrow=ttk.Frame(controls); pathrow.pack(fill="x")
        ttk.Entry(pathrow,textvariable=source_var).pack(side="left",fill="x",expand=True)
        def browse():
            path=filedialog.askopenfilename(title="Choose video for thumbnail",filetypes=[("MP4 video","*.mp4"),("All files","*.*")])
            if path: source_var.set(path)
        ttk.Button(pathrow,text="Browse…",command=browse).pack(side="left",padx=6)
        time_row=ttk.Frame(controls); time_row.pack(fill="x",pady=(8,2))
        ttk.Label(time_row,text="Frame time (seconds):").pack(side="left")
        time_text=tk.StringVar(value="1.100")
        time_entry=ttk.Entry(time_row,textvariable=time_text,width=12)
        time_entry.pack(side="left",padx=(6,12))
        ttk.Label(time_row,text="Enter a precise time or use the slider below.",foreground="#666").pack(side="left")
        scale=ttk.Scale(controls,from_=0,to=10,variable=time_var,orient="horizontal")
        scale.pack(fill="x")
        def update_time(*_):
            value=f"{time_var.get():.3f}"
            if time_text.get()!=value: time_text.set(value)
        def apply_typed_time(_event=None):
            try:
                value=float(time_text.get().strip())
                if value < 0: raise ValueError
                if duration_var.get()>0: value=min(value,max(0,duration_var.get()-0.001))
                time_var.set(value)
                time_text.set(f"{value:.3f}")
            except ValueError:
                messagebox.showerror("Invalid time","Enter a time in seconds, for example 12.350.",parent=win)
                time_text.set(f"{time_var.get():.3f}")
        time_var.trace_add("write",update_time)
        time_entry.bind("<Return>",apply_typed_time)
        time_entry.bind("<FocusOut>",apply_typed_time)
        def extract_preview():
            path=Path(source_var.get()).expanduser()
            if not path.is_file():
                messagebox.showerror("Choose a video","Select an existing MP4.",parent=win); return
            ffmpeg=shutil.which("ffmpeg"); ffprobe=shutil.which("ffprobe")
            if not ffmpeg or not ffprobe:
                messagebox.showerror("FFmpeg not found","Install FFmpeg and ensure ffmpeg and ffprobe are on PATH.",parent=win); return
            try:
                probe=subprocess.run([ffprobe,"-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(path)],capture_output=True,text=True,check=True)
                duration=float(probe.stdout.strip())
                duration_var.set(duration); scale.configure(to=max(0.1,duration))
                t=min(max(0,time_var.get()),max(0,duration-0.05)); time_var.set(t)
                tmp=Path(tempfile.gettempdir())/"football_suite_thumbnail_preview.png"
                subprocess.run([ffmpeg,"-y","-loglevel","error","-ss",f"{t:.3f}","-i",str(path),"-frames:v","1","-vf","scale=700:394:force_original_aspect_ratio=decrease","-f","image2",str(tmp)],capture_output=True,check=True)
                self._thumb_photo=tk.PhotoImage(file=str(tmp))
                preview_label.configure(image=self._thumb_photo,text="")
            except Exception as exc:
                messagebox.showerror("Preview failed",str(exc),parent=win)
        def preview_on_enter(_event=None):
            apply_typed_time()
            extract_preview()
            return "break"
        time_entry.bind("<Return>",preview_on_enter)
        def save_jpg():
            path=Path(source_var.get()).expanduser()
            if not path.is_file():
                messagebox.showerror("Choose a video","Select an existing MP4.",parent=win); return
            ffmpeg=shutil.which("ffmpeg")
            if not ffmpeg:
                messagebox.showerror("FFmpeg not found","Install FFmpeg and ensure ffmpeg is on PATH.",parent=win); return
            t=max(0,time_var.get()); output=path.with_suffix(".jpg")
            if output.exists() and not messagebox.askyesno("Replace JPG",f"{output.name} already exists. Replace it?",parent=win): return
            try:
                subprocess.run([ffmpeg,"-y","-loglevel","error","-ss",f"{t:.3f}","-i",str(path),"-frames:v","1","-q:v","2",str(output)],capture_output=True,check=True)
                if not output.is_file() or output.stat().st_size==0: raise RuntimeError("FFmpeg did not create a JPG.")
                messagebox.showinfo("Thumbnail created",f"JPG saved at {t:.3f} seconds:\n{output}",parent=win)
            except Exception as exc:
                messagebox.showerror("Thumbnail failed",str(exc),parent=win)
        actions=ttk.Frame(controls); actions.pack(fill="x",pady=8)
        ttk.Button(actions,text="Preview selected frame",command=extract_preview).pack(side="left")
        ttk.Button(actions,text="Generate JPG",command=save_jpg).pack(side="left",padx=8)
        ttk.Label(controls,text="The JPG is saved beside the selected video. This is a separate manual operation.",foreground="#666").pack(anchor="w")
        win.update_idletasks()

    def _combined_config(self):
        cfg=read_config()
        defaults={
            "intro_1":"","intro_2":"","outro":"",
            "music_file":"","music_enabled":False,"music_volume":0.35,
            "music_fade_out":5,"original_audio_enabled":True,
            "transition":"Cross dissolve","transition_seconds":0.5,
            "delete_clips_after_export":False,"preset":"veryfast","crf":18,
            "thumbnail_time_seconds":1.1,"video_bitrate_kbps":27500
        }
        saved=cfg.get("combined_highlights",{})
        return {**defaults,**(saved if isinstance(saved,dict) else {})}

    def _export_combined(self):
        video=Path(self.video.get()).expanduser()
        if not video.is_file():
            messagebox.showerror("Select a recording","Choose the match MP4 first."); return
        # The match MP4 lives in Raw Files, while Highlights Clips is a sibling
        # folder in the match root. Also support recordings selected from other layouts.
        match_root = video.parent.parent if video.parent.name.lower() == "raw files" else video.parent
        clips_dir=match_root/"Highlights Clips"
        clips=sorted(clips_dir.glob("*.mp4"))
        if not clips:
            messagebox.showerror("No highlight clips",f"No individual clips found in:\\n{clips_dir}\\n\\nCreate the highlight clips first."); return
        settings=self._combined_config()
        base_name=self.video_base_name.get().strip()
        if not base_name:
            messagebox.showerror("Video name","Enter the shared video name in the main GUI first."); return
        if base_name in (".","..") or any(c in base_name for c in '<>:"/\\|?*'):
            messagebox.showerror("Invalid video name","Enter a filename only, without folder paths or invalid characters."); return
        cfg=read_config(); cfg["video_base_name"]=base_name; write_config(cfg)
        output=match_root/(f"Highlights - {Path(base_name).stem}.mp4")
        if output.exists() and not messagebox.askyesno("Overwrite combined video",f"{output.name} already exists. Replace it?"): return
        self.export_btn.configure(state="disabled")
        if hasattr(self,"export_btn_prod"): self.export_btn_prod.configure(state="disabled")
        self.export_progress.set(0)
        self._combined_started_at=time.monotonic()
        self.export_elapsed.set("Elapsed: 00:00"); self.export_eta.set("Remaining: estimating…")
        self.status.set("Exporting combined YouTube highlights…")
        self.export_status.set("Starting export…")
        def progress(value,message=None):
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
            self.after(0,lambda m=message:self.export_status.set(m))
        def worker():
            try:
                spec=importlib.util.spec_from_file_location("falcon_combined_export",ROOT/"falcon_combined_export.py")
                mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
                result=mod.export(clips_dir,output,settings,progress=progress,status=status)
                self.after(0,lambda:self._combined_finished(result,None))
            except Exception as e:
                self.after(0,lambda err=str(e):self._combined_finished(None,err))
        threading.Thread(target=worker,daemon=True).start()

    def _combined_finished(self,result,error):
        self.export_btn.configure(state="normal")
        if hasattr(self,"export_btn_prod"): self.export_btn_prod.configure(state="normal")
        if error:
            self.export_status.set("Export failed — see error message.")
            self.status.set("Combined highlights export failed.")
            messagebox.showerror("Combined export failed",error)
        else:
            self.export_progress.set(100); self.export_status.set("Finished successfully."); self.export_eta.set("Completed")
            self.status.set(f"Combined highlights created: {result}")
            self._show_export_complete("Combined highlights completed",Path(result),Path(result).with_suffix(".jpg"))

    def _progress(self,index,count,fraction,completed):
        elapsed=max(0,time.monotonic()-(self._highlight_started_at or time.monotonic()))
        done=max(0,min(count,completed+fraction))
        remaining=(elapsed*(count-done)/done) if done>0 else 0
        self.clip_status.set(f"Creating clip {index} of {count} — {fraction*100:.0f}% | Elapsed {self._format_clock(elapsed)} | Estimated remaining {self._format_clock(remaining)}")
        self.clip_progress.set(fraction*100)
        self.overall_progress.set(min(100,((completed+fraction)/count)*100))

    def _finished(self,code,error):
        self.make_btn.configure(state="normal")
        if hasattr(self,"make_btn_prod"): self.make_btn_prod.configure(state="normal")
        if error:
            self.status.set("Highlight generation failed."); messagebox.showerror("Highlight generation failed",error)
        elif code==0:
            self.clip_progress.set(100); self.overall_progress.set(100)
            self.clip_status.set("All individual highlight clips completed.")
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
            messagebox.showinfo("Highlights complete",f"Highlight clips processed.{summary}\n\nOutput folder:\n{out}")
        else:
            self.status.set("Highlight generation reported an error. See console output.")

if __name__=="__main__":
    Suite().mainloop()
