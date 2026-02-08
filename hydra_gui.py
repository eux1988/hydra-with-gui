#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Hydra GUI - Interfaccia grafica per THC-Hydra.
Ottimizzata per Kali Linux. Uso esclusivamente legale e autorizzato.
"""

import os
import re
import sys
import json
import queue
import tempfile
import threading
import subprocess
from datetime import datetime

# Compatibilità Python 3.9+
if sys.version_info < (3, 9):
    sys.exit("Richiesto Python 3.9 o superiore.")

# Su macOS il Python dei Command Line Tools usa Tcl/Tk 8.5 che puo' causare
# crash (SIGABRT in TkpInit) su versioni recenti del sistema. Evitiamo di
# avviare la GUI in quel caso e indirizziamo l'utente a Python Homebrew/python.org.
if sys.platform == "darwin":
    exe = os.path.normpath(sys.executable or "")
    if "CommandLineTools" in exe or ("Python.framework" in exe and "Versions" in exe):
        if os.environ.get("HYDRA_GUI_FORCE_RUN") != "1":
            msg = (
                "Hydra GUI su questo Mac usa il Python di Apple (Tcl/Tk 8.5),\n"
                "che puo' causare un crash all'avvio.\n\n"
                "Soluzione: usa un Python con Tk 8.6, ad esempio:\n"
                "  brew install python-tk\n"
                "  # poi: /opt/homebrew/bin/python3 hydra_gui.py\n"
                "oppure installa Python da https://www.python.org\n\n"
                "Per forzare l'avvio (a tuo rischio): HYDRA_GUI_FORCE_RUN=1 python3 hydra_gui.py"
            )
            print(msg, file=sys.stderr)
            sys.exit(1)
        # HYDRA_GUI_FORCE_RUN=1: tenta comunque (potrebbe crashare)
    # else: Python Homebrew/python.org, procedi

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

# ---------------------------------------------------------------------------
# Costanti
# ---------------------------------------------------------------------------
ACCEPTED_FILE = os.path.join(os.path.expanduser("~"), ".hydra_gui_accepted")
DEFAULT_LOGS_DIR = os.path.join(os.path.expanduser("~"), "Documents", "HydraLogs")
WORDLISTS_DIR = "/usr/share/wordlists"
COMMON_WORDLISTS = [
    ("RockYou", "/usr/share/wordlists/rockyou.txt"),
    ("Fasttrack", "/usr/share/wordlists/fasttrack.txt"),
    ("John", "/usr/share/john/password.lst"),
]

PROTOCOLS = [
    "ssh", "ftp", "telnet", "http-get", "http-post", "http-post-form",
    "https-get", "https-post", "https-post-form", "rdp", "smb",
    "mysql", "postgres", "vnc", "pop3", "imap", "smtp", "ldap",
    "mssql",
]

DEFAULT_PORTS = {
    "ssh": 22, "ftp": 21, "telnet": 23, "http-get": 80, "http-post": 80,
    "http-post-form": 80, "https-get": 443, "https-post": 443,
    "https-post-form": 443, "rdp": 3389, "smb": 445, "mysql": 3306,
    "postgres": 5432, "vnc": 5900, "pop3": 110, "imap": 143,
    "smtp": 25, "ldap": 389, "mssql": 1433,
}

HTTP_PROTOCOLS = ("http-get", "http-post", "http-post-form",
                  "https-get", "https-post", "https-post-form")

# Palette tema scuro "hacker" con accenti
BG_DARK = "#0f1419"
BG_FRAME = "#1a1f26"
BG_CARD = "#21262d"
ENTRY_BG = "#30363d"
FG_LIGHT = "#8b949e"
FG_BRIGHT = "#e6edf3"
OUTPUT_BG = "#0d1117"
# Accenti
ACCENT = "#58a6ff"       # Blu
ACCENT_CYAN = "#39c5cf"  # Ciano
GREEN = "#3fb950"
GREEN_START = "#2ea043"  # Pulsante Avvia
RED = "#f85149"
RED_STOP = "#da3633"     # Pulsante Stop
BLUE = "#58a6ff"
GREEN_DARK_BG = "#1a3d1a"
HEADER_BG = "#161b22"
HEADER_ACCENT = "#39c5cf"
FONT_SIZE = 11
FONT_FAMILY = "DejaVu Sans"
FONT_TITLE = ("DejaVu Sans", 16, "bold")

VERSION = "1.0.0"


def _styled_entry(parent, **kwargs):
    """Crea un Entry con colori leggibili (per macOS e Linux)."""
    opts = {"bg": ENTRY_BG, "fg": FG_BRIGHT, "insertbackground": FG_BRIGHT,
            "font": (FONT_FAMILY, FONT_SIZE), "relief": tk.FLAT, "borderwidth": 2}
    opts.update(kwargs)
    return tk.Entry(parent, **opts)


def _wordlist_path_for_hydra(filepath):
    """
    Restituisce il path da passare a Hydra. Se il file contiene CRLF (\\r\\n),
    crea una copia temporanea con solo LF, altrimenti usa il path originale.
    Cosi' non alteriamo file gia' corretti e risolviamo solo il caso CRLF.
    """
    try:
        with open(filepath, "rb") as f:
            raw = f.read()
        if b"\r" not in raw:
            return filepath, None  # nessun temp da cancellare
        # Normalizza: righe senza \\r, solo \\n
        lines = raw.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n").split("\n")
        lines = [L.rstrip() for L in lines]  # solo trailing space, non toccare contenuto
        fd, path = tempfile.mkstemp(suffix=".txt", prefix="hydra_wordlist_")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
            if lines:
                f.write("\n")
        return path, path
    except Exception:
        return filepath, None


def show_disclaimer(root_callback):
    """Mostra il disclaimer legale. Se non accetta, esce. Altrimenti chiama root_callback()."""
    if os.path.exists(ACCEPTED_FILE):
        root_callback()
        return

    dialog = tk.Toplevel()
    dialog.title("Avviso legale")
    dialog.geometry("520x320")
    dialog.resizable(False, False)
    dialog.configure(bg=BG_DARK)
    dialog.transient()
    dialog.grab_set()

    text = (
        "AVVISO LEGALE\n\n"
        "Questo strumento è destinato ESCLUSIVAMENTE a:\n"
        "  • Test di penetration testing AUTORIZZATI\n"
        "  • Ambienti di laboratorio controllati\n"
        "  • Scopi educativi in contesti legali\n\n"
        "L'uso non autorizzato di questo strumento è ILLEGALE.\n"
        "Potrebbero applicarsi sanzioni penali e civili.\n\n"
        "L'utente si assume la piena responsabilità delle proprie azioni."
    )
    tk.Label(dialog, text=text, bg=BG_DARK, fg=FG_LIGHT, justify=tk.LEFT,
             font=("DejaVu Sans", 10), padx=20, pady=20).pack(anchor=tk.W)

    accepted = tk.BooleanVar(value=False)
    ttk.Checkbutton(dialog, text="Ho compreso e accetto", variable=accepted).pack(anchor=tk.W, padx=20, pady=5)

    def on_accept():
        if not accepted.get():
            messagebox.showwarning("Attenzione", "Devi spuntare la casella per continuare.", parent=dialog)
            return
        try:
            with open(ACCEPTED_FILE, "w") as f:
                f.write("accepted\n")
        except OSError:
            messagebox.showerror("Errore", "Impossibile salvare l'accettazione.", parent=dialog)
            return
        dialog.destroy()
        root_callback()

    def on_exit():
        dialog.destroy()
        sys.exit(0)

    btn_frame = ttk.Frame(dialog)
    btn_frame.pack(pady=20, padx=20)
    ttk.Button(btn_frame, text="Accetta", command=on_accept).pack(side=tk.LEFT, padx=5)
    ttk.Button(btn_frame, text="Esci", command=on_exit).pack(side=tk.LEFT, padx=5)

    dialog.protocol("WM_DELETE_WINDOW", on_exit)
    dialog.wait_window()


class HydraGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Hydra GUI")
        self.root.geometry("980x680")
        self.root.minsize(780, 520)
        self.root.configure(bg=BG_DARK)

        # Icona applicazione (path relativo allo script)
        self._icon_image = None
        try:
            _script_dir = os.path.dirname(os.path.abspath(__file__))
            _icon_path = os.path.join(_script_dir, "hydra_icon.png")
            if os.path.isfile(_icon_path):
                self._icon_image = tk.PhotoImage(file=_icon_path)
                self.root.iconphoto(True, self._icon_image)
        except (tk.TclError, Exception):
            pass

        self._last_dir = os.path.expanduser("~")
        self._process = None
        self._stop_requested = False
        self._output_queue = queue.Queue()
        self._worker_thread = None
        self._running = False
        self._temp_pass_file = None
        self._temp_user_file = None

        self._build_styles()
        self._build_ui()
        self._setup_output_tags()
        self._bind_events()
        self._poll_output_queue()
        self._update_port_from_protocol()

        self.status_var.set("Ready")
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)

    def _build_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(".", background=BG_DARK, foreground=FG_BRIGHT, font=(FONT_FAMILY, FONT_SIZE))
        style.configure("TFrame", background=BG_FRAME)
        style.configure("TLabelframe", background=BG_CARD, foreground=ACCENT_CYAN, padding=10,
                       font=(FONT_FAMILY, FONT_SIZE, "bold"))
        style.configure("TLabelframe.Label", background=BG_CARD, foreground=ACCENT_CYAN,
                        font=(FONT_FAMILY, FONT_SIZE, "bold"))
        style.configure("TLabel", background=BG_FRAME, foreground=FG_BRIGHT, font=(FONT_FAMILY, FONT_SIZE))
        btn_bg = ENTRY_BG
        style.configure("TButton", padding=8, font=(FONT_FAMILY, FONT_SIZE),
                        background=btn_bg, foreground=FG_BRIGHT)
        style.map("TButton",
                  background=[("active", "#484f58"), ("pressed", "#3d444d"), ("focus", "#484f58")],
                  foreground=[("active", FG_BRIGHT), ("pressed", FG_BRIGHT), ("focus", FG_BRIGHT)])
        style.configure("TCheckbutton", background=BG_FRAME, foreground=FG_BRIGHT, font=(FONT_FAMILY, FONT_SIZE))
        style.map("TCheckbutton", background=[("active", BG_FRAME)], foreground=[("active", FG_BRIGHT)])
        style.configure("TRadiobutton", background=BG_FRAME, foreground=FG_BRIGHT, font=(FONT_FAMILY, FONT_SIZE))
        style.map("TRadiobutton", background=[("active", BG_FRAME)], foreground=[("active", FG_BRIGHT)])
        style.configure("TCombobox", fieldbackground=ENTRY_BG, foreground=FG_BRIGHT, font=(FONT_FAMILY, FONT_SIZE))
        style.configure("TEntry", fieldbackground=ENTRY_BG, foreground=FG_BRIGHT, font=(FONT_FAMILY, FONT_SIZE))
        style.configure("TSpinbox", fieldbackground=ENTRY_BG, foreground=FG_BRIGHT, font=(FONT_FAMILY, FONT_SIZE))

    def _build_ui(self):
        main = ttk.Frame(self.root, padding=12)
        main.pack(fill=tk.BOTH, expand=True)

        # ---------- HEADER ----------
        header = tk.Frame(main, bg=HEADER_BG, height=56)
        header.pack(fill=tk.X, pady=(0, 12))
        header.pack_propagate(False)
        tk.Label(header, text="HYDRA GUI", font=FONT_TITLE, bg=HEADER_BG, fg=HEADER_ACCENT).pack(side=tk.LEFT, padx=(16, 8), pady=12)
        tk.Label(header, text="  ·  ", font=(FONT_FAMILY, 14), bg=HEADER_BG, fg=FG_LIGHT).pack(side=tk.LEFT, pady=12)
        tk.Label(header, text="Interfaccia per THC-Hydra", font=(FONT_FAMILY, 11), bg=HEADER_BG, fg=FG_LIGHT).pack(side=tk.LEFT, pady=12)
        tk.Label(header, text="Realizzata con \u2665 da Ethical Hacker Italiani", font=(FONT_FAMILY, 9), bg=HEADER_BG, fg=FG_LIGHT).pack(side=tk.RIGHT, padx=16, pady=12)
        tk.Label(main, text="", bg=BG_DARK).pack(fill=tk.X)  # spacer

        # ---------- BARRA CONTROLLI IN ALTO (sempre visibile) ----------
        toolbar = tk.Frame(main, bg=HEADER_BG, height=52)
        toolbar.pack(fill=tk.X, pady=(0, 12))
        toolbar.pack_propagate(False)
        self.btn_start = tk.Button(toolbar, text="  AVVIA ATTACCO  ", command=self._start_attack,
                                   bg=GREEN_START, fg="white", activebackground="#238636", activeforeground="white",
                                   font=(FONT_FAMILY, FONT_SIZE, "bold"), relief=tk.FLAT, cursor="hand2", padx=14, pady=6)
        self.btn_start.pack(side=tk.LEFT, padx=(16, 8))
        self.btn_stop = tk.Button(toolbar, text="  STOP  ", command=self._stop_attack, state=tk.DISABLED,
                                  bg=RED_STOP, fg="white", activebackground="#b62324", activeforeground="white",
                                  font=(FONT_FAMILY, FONT_SIZE, "bold"), relief=tk.FLAT, cursor="hand2", padx=14, pady=6)
        self.btn_stop.pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(toolbar, text="Salva log", command=self._save_log).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(toolbar, text="Pulisci output", command=self._clear_output).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(toolbar, text="Copia comando", command=self._copy_command).pack(side=tk.LEFT, padx=(0, 12))
        self.progress = ttk.Progressbar(toolbar, mode="indeterminate", length=180)
        self.progress.pack(side=tk.LEFT, padx=(0, 10))
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(toolbar, textvariable=self.status_var).pack(side=tk.LEFT)
        tk.Label(main, text="", bg=BG_DARK).pack(fill=tk.X)

        # ---------- SEZIONE 1: TARGET ----------
        f_target = ttk.LabelFrame(main, text="  Target  ", padding=12)
        f_target.pack(fill=tk.X, pady=(0, 10))
        row0 = ttk.Frame(f_target)
        row0.pack(fill=tk.X, pady=(0, 4))
        ttk.Label(row0, text="Host/IP:").pack(side=tk.LEFT, padx=(0, 8))
        self.host_var = tk.StringVar(value="192.168.1.100")
        self.host_entry = _styled_entry(row0, textvariable=self.host_var, width=25)
        self.host_entry.pack(side=tk.LEFT, padx=(0, 15))
        ttk.Label(row0, text="Porta:").pack(side=tk.LEFT, padx=(0, 5))
        self.port_var = tk.StringVar(value="22")
        self.port_entry = _styled_entry(row0, textvariable=self.port_var, width=8)
        self.port_entry.pack(side=tk.LEFT, padx=(0, 12))
        self.cidr_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(row0, text="Usa CIDR notation (es. 192.168.1.0/24)", variable=self.cidr_var).pack(side=tk.LEFT, padx=(18, 0))

        # ---------- SEZIONE 2: PROTOCOLLO ----------
        f_proto = ttk.LabelFrame(main, text="  Protocollo  ", padding=12)
        f_proto.pack(fill=tk.X, pady=(0, 10))
        row1 = ttk.Frame(f_proto)
        row1.pack(fill=tk.X, pady=(0, 4))
        ttk.Label(row1, text="Protocollo:").pack(side=tk.LEFT, padx=(0, 8))
        self.protocol_var = tk.StringVar(value="ssh")
        self._protocol_menu = tk.OptionMenu(row1, self.protocol_var, *PROTOCOLS, command=lambda v: self._on_protocol_change(v))
        self._protocol_menu.config(bg=ENTRY_BG, fg=FG_BRIGHT, activebackground="#484f58", activeforeground=FG_BRIGHT,
                                  font=(FONT_FAMILY, FONT_SIZE), relief=tk.RAISED, bd=1, highlightthickness=0,
                                  indicatoron=tk.TRUE)
        self._protocol_menu.pack(side=tk.LEFT, padx=(0, 15))
        self._protocol_menu["menu"].config(bg=ENTRY_BG, fg=FG_BRIGHT, activebackground=ACCENT, activeforeground=FG_BRIGHT,
                                           font=(FONT_FAMILY, FONT_SIZE))
        self._http_params_label = ttk.Label(row1, text="Parametri HTTP (solo per HTTP*):")
        self._http_params_label.pack(side=tk.LEFT, padx=(15, 5))
        self.http_params_var = tk.StringVar(value="")
        self.http_params_entry = _styled_entry(row1, textvariable=self.http_params_var, width=55)
        self.http_params_entry.pack(side=tk.LEFT, padx=(0, 5), fill=tk.X, expand=True)
        self.http_params_entry.insert(0, "/login.php:user=^USER^&pass=^PASS^:F=incorrect")
        self._http_help_btn = ttk.Button(row1, text="?", width=2, command=self._show_http_post_form_help)
        self._http_help_btn.pack(side=tk.LEFT, padx=(5, 0))
        self._hide_http_params()

        # ---------- SEZIONE 3: CREDENZIALI ----------
        f_creds = ttk.LabelFrame(main, text="  Credenziali  ", padding=12)
        f_creds.pack(fill=tk.X, pady=(0, 10))
        # Username
        row_u = ttk.Frame(f_creds)
        row_u.pack(fill=tk.X, pady=(0, 6))
        self.user_mode_var = tk.StringVar(value="single")
        ttk.Radiobutton(row_u, text="Username singolo", variable=self.user_mode_var, value="single", command=self._toggle_user_mode).pack(side=tk.LEFT, padx=(0, 18))
        ttk.Radiobutton(row_u, text="Lista username", variable=self.user_mode_var, value="list", command=self._toggle_user_mode).pack(side=tk.LEFT, padx=(0, 12))
        self.user_entry = _styled_entry(row_u, width=15)
        self.user_entry.pack(side=tk.LEFT, padx=(0, 8))
        self.user_entry.insert(0, "admin")
        self.user_file_var = tk.StringVar(value="")
        self.user_file_label = ttk.Label(row_u, text="(nessun file)")
        self.user_file_label.pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(row_u, text="Seleziona file", command=self._choose_user_file).pack(side=tk.LEFT, padx=(8, 0))
        # Password
        row_p = ttk.Frame(f_creds)
        row_p.pack(fill=tk.X, pady=(8, 0))
        self.pass_mode_var = tk.StringVar(value="single")
        ttk.Radiobutton(row_p, text="Password singola", variable=self.pass_mode_var, value="single", command=self._toggle_pass_mode).pack(side=tk.LEFT, padx=(0, 18))
        ttk.Radiobutton(row_p, text="Wordlist", variable=self.pass_mode_var, value="list", command=self._toggle_pass_mode).pack(side=tk.LEFT, padx=(0, 12))
        self.pass_entry = _styled_entry(row_p, width=15, show="*")
        self.pass_entry.pack(side=tk.LEFT, padx=(0, 8))
        self.pass_file_var = tk.StringVar(value="")
        self.pass_file_label = ttk.Label(row_p, text="(nessun file)")
        self.pass_file_label.pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(row_p, text="Seleziona wordlist", command=self._choose_pass_file).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(row_p, text="Wordlist comuni", command=self._show_common_wordlists).pack(side=tk.LEFT, padx=(12, 0))

        # ---------- SEZIONE 4: OPZIONI AVANZATE ----------
        f_adv = ttk.LabelFrame(main, text="  Opzioni avanzate  ", padding=12)
        f_adv.pack(fill=tk.X, pady=(0, 10))
        row_adv = ttk.Frame(f_adv)
        row_adv.pack(fill=tk.X, pady=(0, 4))
        ttk.Label(row_adv, text="Threads:").pack(side=tk.LEFT, padx=(0, 5))
        self.threads_var = tk.IntVar(value=16)
        self.threads_spin = ttk.Spinbox(row_adv, from_=1, to=64, textvariable=self.threads_var, width=5)
        self.threads_spin.pack(side=tk.LEFT, padx=(0, 15))
        ttk.Label(row_adv, text="Timeout (s):").pack(side=tk.LEFT, padx=(0, 5))
        self.timeout_var = tk.IntVar(value=30)
        self.timeout_spin = ttk.Spinbox(row_adv, from_=1, to=999, textvariable=self.timeout_var, width=5)
        self.timeout_spin.pack(side=tk.LEFT, padx=(0, 15))
        self.verbose_var = tk.BooleanVar(value=False)
        self.verboseV_var = tk.BooleanVar(value=False)
        self.debug_var = tk.BooleanVar(value=False)
        self.stop_first_var = tk.BooleanVar(value=False)
        self.ignore_restore_var = tk.BooleanVar(value=False)
        self.exit_found_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(row_adv, text="-v", variable=self.verbose_var).pack(side=tk.LEFT, padx=(15, 5))
        ttk.Checkbutton(row_adv, text="-V", variable=self.verboseV_var).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Checkbutton(row_adv, text="-d", variable=self.debug_var).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Checkbutton(row_adv, text="-f", variable=self.stop_first_var).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Checkbutton(row_adv, text="-R", variable=self.ignore_restore_var).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Checkbutton(row_adv, text="-F", variable=self.exit_found_var).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(row_adv, text="Opzioni extra:").pack(side=tk.LEFT, padx=(12, 8))
        self.extra_opts_var = tk.StringVar(value="")
        self.extra_opts_entry = _styled_entry(row_adv, textvariable=self.extra_opts_var, width=25)
        self.extra_opts_entry.pack(side=tk.LEFT, padx=(0, 8), fill=tk.X, expand=True)
        # Legenda opzioni
        row_legend = ttk.Frame(f_adv)
        row_legend.pack(fill=tk.X, pady=(12, 0))
        legend_text = (
            "Legenda: -v = Verbose  |  -V = Verbose dettagliato  |  -d = Debug  |  "
            "-f = Stop al primo successo  |  -R = Ignora file di restore  |  -F = Esci quando login/password trovati"
        )
        leg = tk.Label(row_legend, text=legend_text, font=(FONT_FAMILY, 9),
                      bg=BG_CARD, fg=FG_LIGHT, wraplength=750, justify=tk.LEFT)
        leg.pack(anchor=tk.W)

        # ---------- SEZIONE 5: OUTPUT ----------
        f_out = ttk.LabelFrame(main, text="  Output  ", padding=12)
        f_out.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        self.output_text = scrolledtext.ScrolledText(
            f_out, height=8, wrap=tk.WORD,
            bg=OUTPUT_BG, fg=FG_BRIGHT, insertbackground=FG_BRIGHT,
            font=(FONT_FAMILY + " Mono", FONT_SIZE), relief=tk.FLAT
        )
        self.output_text.pack(fill=tk.BOTH, expand=True)

        # ---------- MENU ----------
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        menu_file = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=menu_file)
        menu_file.add_command(label="Salva configurazione", command=self._save_config)
        menu_file.add_command(label="Carica configurazione", command=self._load_config)
        menu_file.add_separator()
        menu_file.add_command(label="Esci", command=self._on_closing)
        menu_tools = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Tools", menu=menu_tools)
        menu_tools.add_command(label="Genera wordlist personalizzata", command=self._wordlist_dialog)
        menu_tools.add_command(label="Test connessione target", command=self._test_connection)
        menu_tools.add_command(label="Controlla servizio attivo (nmap)", command=self._nmap_scan)
        menu_help = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=menu_help)
        menu_help.add_command(label="Guida utilizzo", command=self._show_usage_guide)
        menu_help.add_command(label="Sintassi HTTP-POST-FORM", command=self._show_http_post_form_help)
        menu_help.add_command(label="About", command=self._show_about)

    def _setup_output_tags(self):
        self.output_text.tag_configure("success", foreground=GREEN)
        self.output_text.tag_configure("error", foreground=RED)
        self.output_text.tag_configure("info", foreground=BLUE)
        self.output_text.tag_configure("credential", background=GREEN_DARK_BG, foreground=GREEN)

    def _bind_events(self):
        pass  # OptionMenu usa command= per cambio protocollo

    def _on_protocol_change(self, selected=None):
        proto = (selected or self.protocol_var.get() or "ssh").strip().lower()
        if proto in DEFAULT_PORTS:
            self.port_var.set(str(DEFAULT_PORTS[proto]))
        if proto in HTTP_PROTOCOLS:
            self._http_params_label.pack(side=tk.LEFT, padx=(15, 5))
            self.http_params_entry.pack(side=tk.LEFT, padx=(0, 5), fill=tk.X, expand=True)
            self._http_help_btn.pack(side=tk.LEFT, padx=(5, 0))
        else:
            self._hide_http_params()

    def _hide_http_params(self):
        self._http_params_label.pack_forget()
        self.http_params_entry.pack_forget()
        self._http_help_btn.pack_forget()

    def _update_port_from_protocol(self):
        proto = self.protocol_var.get().lower()
        if proto in DEFAULT_PORTS:
            self.port_var.set(str(DEFAULT_PORTS[proto]))

    def _toggle_user_mode(self):
        pass  # UI già gestita da pack; eventuale enable/disable entry vs file

    def _toggle_pass_mode(self):
        pass

    def _choose_user_file(self):
        start = WORDLISTS_DIR if os.path.isdir(WORDLISTS_DIR) else self._last_dir
        path = filedialog.askopenfilename(title="Seleziona file username", initialdir=start)
        if path:
            self._last_dir = os.path.dirname(path)
            self.user_file_var.set(path)
            self.user_file_label.config(text=os.path.basename(path))

    def _choose_pass_file(self):
        start = WORDLISTS_DIR if os.path.isdir(WORDLISTS_DIR) else self._last_dir
        path = filedialog.askopenfilename(title="Seleziona wordlist", initialdir=start)
        if path:
            self._last_dir = os.path.dirname(path)
            self.pass_file_var.set(path)
            self.pass_file_label.config(text=os.path.basename(path))
            if os.path.isfile(path):
                try:
                    size = os.path.getsize(path)
                    self.pass_file_label.config(text="{} ({:.1f} MB)".format(os.path.basename(path), size / (1024 * 1024)))
                except OSError:
                    pass
            # Avviso se non e' un file di testo: Hydra richiede wordlist in plain text
            ext = os.path.splitext(path)[1].lower()
            if ext in (".rtf", ".doc", ".docx", ".odt", ".pages"):
                messagebox.showwarning(
                    "Formato file",
                    "Hydra richiede una wordlist in TESTO PIANO (.txt).\n\n"
                    "Il file selezionato e' in formato {} (documento formattato).\n"
                    "Salva le password in un file .txt (una per riga).".format(ext),
                    parent=self.root
                )

    def _show_common_wordlists(self):
        menu = tk.Menu(self.root, tearoff=0)
        for name, path in COMMON_WORDLISTS:
            menu.add_command(label="{} - {}".format(name, path), command=lambda p=path: self._set_wordlist(p))
        menu.add_separator()
        menu.add_command(label="Custom (file browser)...", command=lambda: self._choose_pass_file())
        menu.tk_popup(self.root.winfo_pointerx(), self.root.winfo_pointery())

    def _set_wordlist(self, path):
        if os.path.isfile(path):
            self.pass_file_var.set(path)
            self.pass_file_label.config(text=os.path.basename(path))
            self.pass_mode_var.set("list")
        else:
            messagebox.showwarning("File non trovato", "Il file non esiste:\n{}".format(path), parent=self.root)

    def _show_http_post_form_help(self):
        win = tk.Toplevel(self.root)
        win.title("Sintassi HTTP-POST-FORM")
        win.geometry("600x280")
        win.configure(bg=BG_DARK)
        text = (
            "Sintassi: \"URL:PARAMETRI_POST:CONDIZIONE_FALLIMENTO\"\n\n"
            "• URL = path della pagina di login (es. /login o /login.php)\n"
            "• PARAMETRI_POST = campi del form. Usa ^USER^ per il login e ^PASS^ per la password.\n"
            "  Esempio: username=^USER^&password=^PASS^\n"
            "• CONDIZIONE = F=testo che compare in caso di login fallito (es. F=incorrect o F=Login failed)\n\n"
            "Esempio completo:\n"
            "/login.php:user=^USER^&pass=^PASS^:F=incorrect"
        )
        tk.Label(win, text=text, bg=BG_DARK, fg=FG_LIGHT, justify=tk.LEFT, font=("DejaVu Sans", 10), padx=15, pady=15).pack(anchor=tk.W)
        ttk.Button(win, text="Chiudi", command=win.destroy).pack(pady=10)

    def _show_usage_guide(self):
        win = tk.Toplevel(self.root)
        win.title("Guida utilizzo")
        win.geometry("700x400")
        win.configure(bg=BG_DARK)
        text = (
            "Esempi comuni:\n\n"
            "1) SSH con wordlist:\n"
            "   Host: 192.168.1.1, Porta: 22, Protocollo: ssh\n"
            "   Username singolo: admin, Wordlist: /usr/share/wordlists/rockyou.txt\n\n"
            "2) HTTP-POST-FORM (form web):\n"
            "   Host e porta del sito, Protocollo: http-post-form\n"
            "   Parametri HTTP: /login.php:user=^USER^&pass=^PASS^:F=incorrect\n\n"
            "3) Subnet (CIDR):\n"
            "   Spunta 'Usa CIDR', Host: 192.168.1.0/24\n\n"
            "Usa 'Copia comando' per vedere il comando Hydra generato."
        )
        tk.Label(win, text=text, bg=BG_DARK, fg=FG_LIGHT, justify=tk.LEFT, font=("DejaVu Sans", 10), padx=15, pady=15).pack(anchor=tk.W)
        ttk.Button(win, text="Chiudi", command=win.destroy).pack(pady=10)

    def _show_about(self):
        messagebox.showinfo("About", "Hydra GUI v{}\n\nInterfaccia grafica per THC-Hydra.\nSolo uso legale e autorizzato.".format(VERSION), parent=self.root)

    def _wordlist_dialog(self):
        win = tk.Toplevel(self.root)
        win.title("Genera wordlist")
        win.geometry("400x200")
        win.configure(bg=BG_DARK)
        ttk.Label(win, text="Lunghezza min:").grid(row=0, column=0, padx=5, pady=5, sticky=tk.W)
        len_min_var = tk.IntVar(value=4)
        ttk.Spinbox(win, from_=1, to=20, textvariable=len_min_var, width=5).grid(row=0, column=1, padx=5, pady=5)
        ttk.Label(win, text="Lunghezza max:").grid(row=1, column=0, padx=5, pady=5, sticky=tk.W)
        len_max_var = tk.IntVar(value=6)
        ttk.Spinbox(win, from_=1, to=20, textvariable=len_max_var, width=5).grid(row=1, column=1, padx=5, pady=5)
        ttk.Label(win, text="Charset (a=minuscole A=maiusc 1=numeri):").grid(row=2, column=0, padx=5, pady=5, sticky=tk.W)
        charset_var = tk.StringVar(value="a1")
        ttk.Entry(win, textvariable=charset_var, width=15).grid(row=2, column=1, padx=5, pady=5)
        def do_generate():
            try:
                import itertools
                chars = {"a": "abcdefghijklmnopqrstuvwxyz", "A": "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "1": "0123456789"}
                c = "".join(chars.get(x, x) for x in charset_var.get())
                mn, mx = len_min_var.get(), len_max_var.get()
                if not c or mx < mn:
                    messagebox.showerror("Errore", "Charset vuoto o lunghezza non valida.", parent=win)
                    return
                total = sum(len(c) ** length for length in range(mn, mx + 1))
                if total > 500000:
                    if not messagebox.askyesno("Conferma", "La wordlist avra' circa {} righe. Continuare?".format(total), parent=win):
                        return
                path = filedialog.asksaveasfilename(title="Salva wordlist", defaultextension=".txt")
                if not path:
                    return
                with open(path, "w") as f:
                    for length in range(mn, mx + 1):
                        for combo in itertools.product(c, repeat=length):
                            f.write("".join(combo) + "\n")
                messagebox.showinfo("OK", "Wordlist salvata in:\n{}".format(path), parent=win)
            except Exception as ex:
                messagebox.showerror("Errore", str(ex), parent=win)
        ttk.Button(win, text="Genera e salva", command=do_generate).grid(row=3, column=0, columnspan=2, pady=15)
        win.transient(self.root)

    def _test_connection(self):
        host = self.host_var.get().strip()
        try:
            port = int(self.port_var.get())
        except ValueError:
            port = 22
        if not host:
            messagebox.showwarning("Attenzione", "Inserisci un host.", parent=self.root)
            return
        def run():
            import socket
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(5)
                s.connect((host, port))
                s.close()
                self.root.after(0, lambda: messagebox.showinfo("Test", "Connessione a {}:{} riuscita.".format(host, port), parent=self.root))
            except Exception as ex:
                self.root.after(0, lambda: messagebox.showerror("Test", "Connessione fallita: {}".format(ex), parent=self.root))
        threading.Thread(target=run, daemon=True).start()

    def _nmap_scan(self):
        host = self.host_var.get().strip()
        if not host:
            messagebox.showwarning("Attenzione", "Inserisci un host.", parent=self.root)
            return
        def run():
            try:
                out = subprocess.run(["nmap", "-sV", "-p", self.port_var.get(), host], capture_output=True, text=True, timeout=30)
                msg = out.stdout or out.stderr or "Nessun output"
                self.root.after(0, lambda: self._show_text_window("Nmap result", msg))
            except FileNotFoundError:
                self.root.after(0, lambda: messagebox.showerror("Errore", "nmap non trovato. Installalo su Kali.", parent=self.root))
            except subprocess.TimeoutExpired:
                self.root.after(0, lambda: messagebox.showerror("Timeout", "nmap in timeout.", parent=self.root))
            except Exception as ex:
                self.root.after(0, lambda: messagebox.showerror("Errore", str(ex), parent=self.root))
        threading.Thread(target=run, daemon=True).start()

    def _show_text_window(self, title, text):
        w = tk.Toplevel(self.root)
        w.title(title)
        w.geometry("700x400")
        t = scrolledtext.ScrolledText(w, wrap=tk.WORD, font=("DejaVu Sans Mono", 9))
        t.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        t.insert(tk.END, text)
        ttk.Button(w, text="Chiudi", command=w.destroy).pack(pady=5)

    # ---------------------------------------------------------------------------
    # Validazione e costruzione comando
    # ---------------------------------------------------------------------------
    def _validate_inputs(self):
        host = self.host_var.get().strip()
        if not host:
            self._highlight_error(self.host_entry)
            messagebox.showerror("Errore", "Inserisci Host/IP.", parent=self.root)
            return False
        if not self.cidr_var.get():
            if not re.match(r"^[\w\.\-]+$", host) and not re.match(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$", host):
                self._highlight_error(self.host_entry)
                messagebox.showerror("Errore", "Host/IP non valido.", parent=self.root)
                return False
        else:
            if not re.match(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}/\d{1,2}$", host):
                self._highlight_error(self.host_entry)
                messagebox.showerror("Errore", "CIDR non valido (es. 192.168.1.0/24).", parent=self.root)
                return False
        try:
            port = int(self.port_var.get())
            if port < 1 or port > 65535:
                raise ValueError("out of range")
        except ValueError:
            self._highlight_error(self.port_entry)
            messagebox.showerror("Errore", "Porta deve essere 1-65535.", parent=self.root)
            return False
        proto = self.protocol_var.get().lower()
        if proto in HTTP_PROTOCOLS:
            params = self.http_params_var.get().strip()
            if not params or "^USER^" not in params or "^PASS^" not in params:
                self._highlight_error(self.http_params_entry)
                messagebox.showerror("Errore", "Parametri HTTP richiedono ^USER^ e ^PASS^.", parent=self.root)
                return False
        if self.user_mode_var.get() == "list":
            uf = self.user_file_var.get().strip()
            if not uf or not os.path.isfile(uf):
                messagebox.showerror("Errore", "Seleziona un file username valido.", parent=self.root)
                return False
        if self.pass_mode_var.get() == "list":
            pf = self.pass_file_var.get().strip()
            if not pf or not os.path.isfile(pf):
                messagebox.showerror("Errore", "Seleziona una wordlist valida.", parent=self.root)
                return False
        self._clear_highlight(self.host_entry)
        self._clear_highlight(self.port_entry)
        self._clear_highlight(self.http_params_entry)
        return True

    def _highlight_error(self, widget):
        try:
            widget.configure(bg="#4a1c1c")
        except tk.TclError:
            try:
                widget.configure(background="#4a1c1c")
            except tk.TclError:
                pass

    def _clear_highlight(self, widget):
        try:
            widget.configure(bg=ENTRY_BG)
        except tk.TclError:
            try:
                widget.configure(background="")
            except tk.TclError:
                pass

    def _build_hydra_command(self):
        """Restituisce (args_list, cmd_string). args_list per subprocess, cmd_string per clipboard."""
        args = ["hydra"]
        host = self.host_var.get().strip()
        try:
            port = int(self.port_var.get())
        except (TypeError, ValueError):
            port = 22
        port = max(1, min(65535, port))
        proto = self.protocol_var.get().lower()

        if self.user_mode_var.get() == "single":
            args.extend(["-l", self.user_entry.get().strip() or "admin"])
        else:
            path_u = self.user_file_var.get().strip()
            path_u, temp_u = _wordlist_path_for_hydra(path_u)
            self._temp_user_file = temp_u
            args.extend(["-L", path_u])
        if self.pass_mode_var.get() == "single":
            args.extend(["-p", self.pass_entry.get()])
        else:
            path_p = self.pass_file_var.get().strip()
            path_p, temp_p = _wordlist_path_for_hydra(path_p)
            self._temp_pass_file = temp_p
            args.extend(["-P", path_p])

        try:
            threads = max(1, min(64, int(self.threads_var.get())))
        except (TypeError, ValueError):
            threads = 16
        args.extend(["-t", str(threads)])
        try:
            timeout = int(self.timeout_var.get())
            if timeout > 0:
                args.extend(["-w", str(timeout)])
        except (TypeError, ValueError):
            pass
        if self.verbose_var.get():
            args.append("-v")
        if self.verboseV_var.get():
            args.append("-V")
        if self.debug_var.get():
            args.append("-d")
        if self.stop_first_var.get():
            args.append("-f")
        if self.ignore_restore_var.get():
            args.append("-R")
        if self.exit_found_var.get():
            args.append("-F")

        extra = self.extra_opts_var.get().strip()
        if extra:
            args.extend(extra.split())

        if proto in HTTP_PROTOCOLS:
            args.extend(["-s", str(port)])
            params = self.http_params_var.get().strip()
            if " " in params:
                params = '"' + params + '"'
            args.extend([host, proto, params])
        else:
            # Sintassi Hydra: protocol://target:port/ oppure protocol://[cidr]/ con -s port
            if self.cidr_var.get():
                args.extend(["-s", str(port)])
                args.append("{}://[{}]/".format(proto, host))
            else:
                args.append("{}://{}:{}/".format(proto, host, port))

        cmd_string = " ".join(args)
        return args, cmd_string

    def _copy_command(self):
        if not self._validate_inputs():
            return
        _, cmd = self._build_hydra_command()
        self.root.clipboard_clear()
        self.root.clipboard_append(cmd)
        self._append_output("[INFO] Comando copiato nella clipboard.\n", "info")

    def _save_config(self):
        path = filedialog.asksaveasfilename(title="Salva configurazione", defaultextension=".json")
        if not path:
            return
        cfg = {
            "target": self.host_var.get(),
            "port": self.port_var.get(),
            "protocol": self.protocol_var.get(),
            "cidr": self.cidr_var.get(),
            "username_single": self.user_entry.get(),
            "username_file": self.user_file_var.get(),
            "user_mode": self.user_mode_var.get(),
            "password_single": self.pass_entry.get(),
            "password_file": self.pass_file_var.get(),
            "pass_mode": self.pass_mode_var.get(),
            "http_params": self.http_params_var.get(),
            "threads": self.threads_var.get(),
            "timeout": self.timeout_var.get(),
            "verbose": self.verbose_var.get(),
            "verboseV": self.verboseV_var.get(),
            "debug": self.debug_var.get(),
            "stop_on_success": self.stop_first_var.get(),
            "ignore_restore": self.ignore_restore_var.get(),
            "exit_found": self.exit_found_var.get(),
            "extra_opts": self.extra_opts_var.get(),
        }
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2)
            messagebox.showinfo("OK", "Configurazione salvata.", parent=self.root)
        except Exception as ex:
            messagebox.showerror("Errore", str(ex), parent=self.root)

    def _load_config(self):
        path = filedialog.askopenfilename(title="Carica configurazione", filetypes=[("JSON", "*.json")])
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                cfg = json.load(f)
            self.host_var.set(cfg.get("target", ""))
            self.port_var.set(cfg.get("port", "22"))
            self.protocol_var.set(cfg.get("protocol", "ssh"))
            self.cidr_var.set(cfg.get("cidr", False))
            self.user_entry.delete(0, tk.END)
            self.user_entry.insert(0, cfg.get("username_single", "admin"))
            self.user_file_var.set(cfg.get("username_file", ""))
            self.user_file_label.config(text=os.path.basename(cfg.get("username_file", "")) or "(nessun file)")
            self.user_mode_var.set(cfg.get("user_mode", "single"))
            self.pass_entry.delete(0, tk.END)
            self.pass_entry.insert(0, cfg.get("password_single", ""))
            self.pass_file_var.set(cfg.get("password_file", ""))
            self.pass_file_label.config(text=os.path.basename(cfg.get("password_file", "")) or "(nessun file)")
            self.pass_mode_var.set(cfg.get("pass_mode", "single"))
            self.http_params_var.set(cfg.get("http_params", ""))
            self.threads_var.set(cfg.get("threads", 16))
            self.timeout_var.set(cfg.get("timeout", 30))
            self.verbose_var.set(cfg.get("verbose", False))
            self.verboseV_var.set(cfg.get("verboseV", False))
            self.debug_var.set(cfg.get("debug", False))
            self.stop_first_var.set(cfg.get("stop_on_success", False))
            self.ignore_restore_var.set(cfg.get("ignore_restore", False))
            self.exit_found_var.set(cfg.get("exit_found", False))
            self.extra_opts_var.set(cfg.get("extra_opts", ""))
            self._update_port_from_protocol()
            messagebox.showinfo("OK", "Configurazione caricata.", parent=self.root)
        except Exception as ex:
            messagebox.showerror("Errore", str(ex), parent=self.root)

    # ---------------------------------------------------------------------------
    # Esecuzione attacco (thread + subprocess)
    # ---------------------------------------------------------------------------
    def _start_attack(self):
        if self._running:
            return
        if not self._validate_inputs():
            return
        self._cleanup_temp_wordlists()
        args, cmd = self._build_hydra_command()
        self._running = True
        self._stop_requested = False
        self.btn_start.config(state=tk.DISABLED)
        self.btn_stop.config(state=tk.NORMAL)
        self.progress.start(10)
        self.status_var.set("Running...")
        self._append_output("[INFO] Comando: {}\n".format(cmd), "info")

        def worker():
            try:
                self._process = subprocess.Popen(
                    args,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    universal_newlines=True,
                    bufsize=1,
                )
                for line in iter(self._process.stdout.readline, ""):
                    if self._stop_requested:
                        break
                    self._output_queue.put(("line", line))
                self._process.wait()
                self._output_queue.put(("done", self._process.returncode))
            except FileNotFoundError:
                self._output_queue.put(("line", "[ERROR] Hydra non trovato. Installalo (apt install hydra o brew install hydra).\n"))
                self._output_queue.put(("done", -1))
            except Exception as ex:
                self._output_queue.put(("line", "[ERROR] {}\n".format(ex)))
                self._output_queue.put(("done", -1))

        self._worker_thread = threading.Thread(target=worker, daemon=True)
        self._worker_thread.start()

    def _poll_output_queue(self):
        try:
            while True:
                msg = self._output_queue.get_nowait()
                if msg[0] == "line":
                    self._append_parsed_line(msg[1])
                elif msg[0] == "done":
                    self.root.after(0, lambda rc=msg[1]: self._attack_finished(rc))
        except queue.Empty:
            pass
        self.root.after(100, self._poll_output_queue)

    def _append_parsed_line(self, line):
        tag = None
        if "[ERROR]" in line or "Error" in line:
            tag = "error"
        elif "login:" in line and "password:" in line:
            tag = "credential"
        elif "[SUCCESS]" in line or "success" in line.lower():
            tag = "success"
        elif "[INFO]" in line or line.strip().startswith("["):
            tag = "info"
        self._append_output(line, tag)

    def _append_output(self, text, tag=None):
        self.output_text.insert(tk.END, text, tag)
        self.output_text.see(tk.END)
        self.output_text.update_idletasks()

    def _cleanup_temp_wordlists(self):
        """Rimuove i file temporanei delle wordlist normalizzate."""
        for path in (self._temp_pass_file, self._temp_user_file):
            if path and os.path.isfile(path):
                try:
                    os.remove(path)
                except OSError:
                    pass
        self._temp_pass_file = None
        self._temp_user_file = None

    def _attack_finished(self, returncode):
        self._running = False
        self._process = None
        self.progress.stop()
        self.btn_start.config(state=tk.NORMAL)
        self.btn_stop.config(state=tk.DISABLED)
        self._cleanup_temp_wordlists()
        if self._stop_requested:
            self.status_var.set("Stopped by user")
        else:
            self.status_var.set("Completed" if returncode == 0 else "Completed (exit {})".format(returncode))

    def _stop_attack(self):
        if not self._running or self._process is None:
            return
        self._stop_requested = True
        try:
            self._process.terminate()
            self._process.wait(timeout=3)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try:
                self._process.kill()
            except ProcessLookupError:
                pass
        self._append_output("[INFO] Stop richiesto.\n", "info")

    def _save_log(self):
        default_dir = DEFAULT_LOGS_DIR
        if not os.path.isdir(default_dir):
            default_dir = os.path.expanduser("~")
        path = filedialog.asksaveasfilename(
            title="Salva log",
            initialdir=default_dir,
            initialfile="hydra_log_{}.txt".format(datetime.now().strftime("%Y%m%d_%H%M%S")),
            defaultextension=".txt",
        )
        if not path:
            return
        try:
            content = self.output_text.get("1.0", tk.END)
            with open(path, "w", encoding="utf-8") as f:
                f.write("Hydra GUI Log - {}\n\n".format(datetime.now().isoformat()))
                f.write(content)
            messagebox.showinfo("OK", "Log salvato in:\n{}".format(path), parent=self.root)
        except Exception as ex:
            messagebox.showerror("Errore", str(ex), parent=self.root)

    def _clear_output(self):
        self.output_text.delete("1.0", tk.END)
        self.status_var.set("Ready")

    def _on_closing(self):
        if self._running:
            if messagebox.askyesno("Conferma", "Attacco in corso. Vuoi uscire?", parent=self.root):
                self._stop_attack()
                self.root.after(500, self.root.destroy)
        else:
            self.root.destroy()

    def run(self):
        self.root.mainloop()


def main():
    show_disclaimer(lambda: HydraGUI().run())


if __name__ == "__main__":
    main()
