"""Testi del programma in italiano e inglese.

La lingua segue quella del computer: italiano se il sistema è in italiano,
inglese in tutti gli altri casi. Si può forzare con la variabile d'ambiente
FALCON_LANG=it oppure FALCON_LANG=en.
"""
import locale
import os

LANGS = ("it", "en")


def detect():
    forced = os.environ.get("FALCON_LANG", "").strip().lower()[:2]
    if forced in LANGS:
        return forced
    code = ""
    if os.name == "nt":
        try:
            import ctypes
            # i 10 bit bassi sono la lingua principale: 0x10 = italiano
            if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x10:
                return "it"
            return "en"
        except (AttributeError, OSError):
            pass
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        code = os.environ.get(var, "")
        if code:
            break
    if not code:
        try:
            code = locale.getlocale()[0] or ""
        except (ValueError, TypeError):
            code = ""
    return "it" if code.lower().startswith("it") else "en"


LANG = detect()


def set_lang(lang):
    global LANG
    if lang in LANGS:
        LANG = lang


def T(key, **fmt):
    text = STRINGS[key][LANGS.index(LANG)]
    return text.format(**fmt) if fmt else text


STRINGS = {
    # --- comuni
    "searching_lan": ("Cerco la Falcon sulla rete locale...", "Looking for the Falcon on the local network..."),
    "not_found": ("Falcon non trovata. Deve essere accesa, alimentata e collegata al Wi-Fi di casa.",
                  "Falcon not found. It must be on, powered and connected to your home Wi-Fi."),
    "retrying": ("interruzione ({err}), riprovo tra 5 s...", "connection dropped ({err}), retrying in 5 s..."),
    "not_a_falcon": ("Il dispositivo trovato non si comporta come una Falcon: operazione annullata.",
                     "The device found does not behave like a Falcon: operation cancelled."),
    "bad_date": ("La data deve avere il formato AAAAMMGG.", "The date must be in YYYYMMDD format."),
    "incomplete": ("download incompleto dopo vari tentativi", "download incomplete after several attempts"),
    "http_error": ("HTTP {status} per {path}", "HTTP {status} for {path}"),
    "summary": ("{n} video sulla camera, {size} in tutto", "{n} videos on the camera, {size} in total"),
    "minutes": ("{n} min", "{n} min"),
    "remaining": ("restano {m}m{s:02d}s", "{m}m{s:02d}s left"),

    # --- riga di comando
    "cli_desc": ("Scarica i video dalla XbotGo Falcon via Wi-Fi.", "Download videos from the XbotGo Falcon over Wi-Fi."),
    "cli_dest": ("cartella di destinazione (default: {d})", "destination folder (default: {d})"),
    "cli_days": ("quanti giorni indietro cercare (default: 45)", "how many days back to look (default: 45)"),
    "cli_date": ("solo questo giorno, formato AAAAMMGG", "only this day, format YYYYMMDD"),
    "cli_ip": ("indirizzo IP della Falcon (altrimenti la cerca da solo)", "Falcon IP address (otherwise found automatically)"),
    "cli_list": ("mostra i video senza scaricare", "list the videos without downloading"),
    "cli_rescan": ("ignora l'elenco memorizzato dei giorni già scansionati", "ignore the stored list of already scanned days"),
    "cli_lang": ("lingua dei messaggi: it oppure en", "message language: it or en"),
    "cli_found": ("Falcon trovata: {ip}", "Falcon found: {ip}"),
    "cli_no_days": ("Nessuna cartella di registrazioni trovata nel periodo cercato (prova --days più alto).",
                    "No recording folders found in the period searched (try a higher --days)."),
    "cli_days_found": ("Giorni con registrazioni: {days}", "Days with recordings: {days}"),
    "cli_scanning": ("scansione {day}: {pct}%", "scanning {day}: {pct}%"),
    "cli_already": ("[già scaricato]", "[already downloaded]"),
    "cli_present": ("già presente", "already there"),
    "cli_error": ("ERRORE: {err}", "ERROR: {err}"),
    "cli_done": ("Finito: {ok} scaricati, {skip} già presenti, {err} errori. Destinazione: {dest}",
                 "Done: {ok} downloaded, {skip} already there, {err} errors. Destination: {dest}"),
    "cli_interrupted": ("Interrotto. Rilanciando il programma i download riprendono da dove erano arrivati.",
                        "Stopped. Run the program again and downloads resume from where they left off."),

    # --- finestra
    "title": ("XbotGo Falcon - Scarica video", "XbotGo Falcon - Download videos"),
    "hint": ("Premi «Cerca video» con la Falcon accesa e collegata al Wi-Fi.",
             "Click “Search videos” with the Falcon on and connected to Wi-Fi."),
    "dest": ("Destinazione:", "Destination:"),
    "browse": ("Sfoglia...", "Browse..."),
    "days_back": ("Giorni indietro:", "Days back:"),
    "camera_ip": ("IP camera (vuoto = automatico):", "Camera IP (empty = automatic):"),
    "rescan": ("Riscansiona tutto", "Rescan everything"),
    "language": ("Lingua:", "Language:"),
    "btn_search": ("Cerca video", "Search videos"),
    "btn_missing": ("Scarica i mancanti", "Download missing"),
    "btn_selected": ("Scarica i selezionati", "Download selected"),
    "btn_stop": ("Interrompi", "Stop"),
    "btn_open": ("Apri cartella", "Open folder"),
    "col_day": ("Data", "Date"),
    "col_time": ("Ora", "Time"),
    "col_file": ("File", "File"),
    "col_size": ("Dimensione", "Size"),
    "col_duration": ("Durata", "Length"),
    "col_match": ("Partita", "Match"),
    "col_status": ("Stato", "Status"),
    "st_todo": ("da scaricare", "to download"),
    "st_have": ("già scaricato", "already downloaded"),
    "st_running": ("in corso...", "in progress..."),
    "st_done": ("scaricato", "downloaded"),
    "st_stopped": ("interrotto", "stopped"),
    "st_error": ("errore: {err}", "error: {err}"),
    "choose_dest": ("Cartella di destinazione", "Destination folder"),
    "dlg_folder": ("Cartella", "Folder"),
    "no_folder_yet": ("La cartella di destinazione non esiste ancora.", "The destination folder does not exist yet."),
    "dlg_dest": ("Destinazione", "Destination"),
    "need_dest": ("Indica una cartella di destinazione.", "Please choose a destination folder."),
    "dlg_days": ("Giorni", "Days"),
    "bad_days": ("Il numero di giorni non è valido.", "The number of days is not valid."),
    "cant_create": ("Non posso creare la cartella:\n{err}", "Cannot create the folder:\n{err}"),
    "stopped_msg": ("Interrotto. I download parziali riprenderanno da dove erano arrivati.",
                    "Stopped. Partial downloads will resume from where they left off."),
    "error_msg": ("Errore: {err}", "Error: {err}"),
    "stopping": ("Interruzione in corso...", "Stopping..."),
    "select_one": ("Seleziona almeno un video.", "Select at least one video."),
    "nothing_to_do": ("Non c'è nulla da scaricare: hai già tutto.", "Nothing to download: you already have everything."),
    "dlg_space": ("Spazio insufficiente", "Not enough space"),
    "no_space": ("Servono {need} ma sul disco di destinazione ce ne sono {free}.",
                 "{need} needed, but the destination disk only has {free} free."),
    "searching": ("Cerco la Falcon sulla rete...", "Looking for the Falcon on the network..."),
    "found_looking_days": ("Falcon trovata ({ip}). Cerco i giorni con registrazioni...",
                           "Falcon found ({ip}). Looking for days with recordings..."),
    "no_recordings": ("Nessuna registrazione negli ultimi {days} giorni.", "No recordings in the last {days} days."),
    "scanning_day": ("Scansione del giorno {day}...", "Scanning day {day}..."),
    "finished": ("Finito: {ok} video pronti in {dest}.", "Done: {ok} videos ready in {dest}."),
    "finished_err": ("Finito: {ok} video pronti in {dest}, {err} con errori.",
                     "Done: {ok} videos ready in {dest}, {err} with errors."),
    "dlg_quit": ("Uscire?", "Quit?"),
    "ask_quit": ("C'è un'operazione in corso. Interrompere e uscire?\nI download parziali riprenderanno la prossima volta.",
                 "An operation is in progress. Stop and quit?\nPartial downloads will resume next time."),
}
