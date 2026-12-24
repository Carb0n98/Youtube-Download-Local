"""Interface Tkinter e integração com o motor de downloads."""
from __future__ import annotations

import queue
import math
from threading import Thread
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

from downloader import DownloadEngine
from ipc import LocalProtocolServer
from models import DownloadTask, default_destination
from protocol import task_from_uri
from history import DownloadHistory
from settings import load_settings, save_settings


class DownloadApp:
    def __init__(self, initial_uri: str | None = None):
        self.root = tk.Tk()
        self.root.title("YouTube Downloader Local")
        self.root.geometry("1280x820")
        self.root.minsize(980, 640)
        self.root.configure(bg="#080c1b")
        self._configure_theme()

        self.events = queue.Queue()
        self.incoming_uris = queue.Queue()
        self.settings = load_settings()
        self.engine = DownloadEngine(self.events, self.settings["max_concurrent_downloads"],
                                     self.settings["download_limit_mbps"])
        self.history = DownloadHistory()
        self.server = LocalProtocolServer(self.incoming_uris)
        self.cards = {}
        self.tasks = {}
        self.default_folder = tk.StringVar(value=self.settings["destination"])
        self.url_var = tk.StringVar()
        self.format_var = tk.StringVar(value=self.settings["format"])
        self.quality_var = tk.StringVar(value=self.settings["quality"])
        self.scope_var = tk.StringVar(value=self.settings["scope"])
        self.count_var = tk.StringVar(value="Fila vazia")

        self._build_ui()
        self.server.start()
        if initial_uri:
            self.incoming_uris.put(initial_uri)
        self.root.after(100, self._poll_queues)
        self.root.protocol("WM_DELETE_WINDOW", self._close)

    def _configure_theme(self):
        self.colors = {"bg": "#080c1b", "sidebar": "#0b1022", "panel": "#11182d",
                       "panel2": "#151e38", "border": "#222d50", "text": "#f4f6ff",
                       "muted": "#9ba6c2", "purple": "#7957ff", "purple2": "#9b83ff",
                       "blue": "#3897ff", "green": "#21d59b", "orange": "#f2a93b", "red": "#f26d78"}
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background=self.colors["bg"])
        style.configure("TLabel", background=self.colors["bg"], foreground=self.colors["text"], font=("Segoe UI", 10))
        style.configure("TLabelframe", background=self.colors["panel"], foreground=self.colors["muted"], bordercolor=self.colors["border"])
        style.configure("TLabelframe.Label", background=self.colors["panel"], foreground=self.colors["muted"], font=("Segoe UI", 9, "bold"))
        style.configure("TButton", background=self.colors["panel2"], foreground=self.colors["text"], borderwidth=0, focusthickness=0, padding=(12, 8), font=("Segoe UI", 9, "bold"))
        style.map("TButton", background=[("active", self.colors["purple"]), ("disabled", self.colors["panel"])], foreground=[("disabled", self.colors["muted"])])
        style.configure("TEntry", fieldbackground="#0c1327", foreground=self.colors["text"], insertcolor=self.colors["text"], bordercolor=self.colors["border"], padding=8)
        style.configure("TCombobox", fieldbackground="#0c1327", background=self.colors["panel2"], foreground=self.colors["text"], arrowcolor=self.colors["purple2"], padding=7)
        style.map("TCombobox", fieldbackground=[("readonly", "#0c1327")], foreground=[("readonly", self.colors["text"])])
        style.configure("Accent.Horizontal.TProgressbar", troughcolor="#252e49", background=self.colors["purple"], bordercolor="#252e49", lightcolor=self.colors["purple"], darkcolor=self.colors["purple"])
        for name, color in (("Completed", self.colors["green"]), ("Paused", self.colors["orange"]), ("Failed", self.colors["red"])):
            style.configure(f"{name}.Horizontal.TProgressbar", troughcolor="#252e49", background=color, bordercolor="#252e49", lightcolor=color, darkcolor=color)
        style.configure("Treeview", background=self.colors["panel"], fieldbackground=self.colors["panel"], foreground=self.colors["text"], rowheight=34, borderwidth=0, font=("Segoe UI", 9))
        style.configure("Treeview.Heading", background=self.colors["panel2"], foreground=self.colors["muted"], relief="flat", font=("Segoe UI", 9, "bold"), padding=8)
        style.map("Treeview", background=[("selected", "#44328f")], foreground=[("selected", "#ffffff")])

    def _build_ui(self):
        shell = tk.Frame(self.root, bg=self.colors["bg"])
        shell.pack(fill="both", expand=True)
        sidebar = tk.Frame(shell, bg=self.colors["sidebar"], width=184, highlightthickness=1, highlightbackground=self.colors["border"])
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        brand = tk.Frame(sidebar, bg=self.colors["sidebar"])
        brand.pack(fill="x", padx=18, pady=(20, 30))
        tk.Label(brand, text="DF", bg=self.colors["purple"], fg="white", font=("Segoe UI", 12, "bold"), width=3, height=1).pack(side="left", padx=(0, 9))
        tk.Label(brand, text="DownForge", bg=self.colors["sidebar"], fg=self.colors["text"], font=("Segoe UI", 13, "bold")).pack(side="left")

        self.nav_buttons = {}
        self._nav_button(sidebar, "center", "▣   Central de downloads", lambda: self._show_page("center"))
        self._nav_button(sidebar, "history", "◷   Histórico", lambda: self._show_page("history"))
        self._nav_button(sidebar, "queue", "☷   Fila", lambda: (self._set_filter("Pendente"), self._show_page("center")))
        tk.Frame(sidebar, bg=self.colors["border"], height=1).pack(fill="x", padx=16, pady=(18, 14))
        tk.Button(sidebar, text="＋  Novo download", command=self._open_new_download, bg=self.colors["sidebar"], fg=self.colors["purple2"], activebackground=self.colors["panel2"], activeforeground="white", relief="flat", anchor="w", padx=17, pady=11, font=("Segoe UI", 10, "bold"), cursor="hand2").pack(fill="x", padx=8)

        main = tk.Frame(shell, bg=self.colors["bg"])
        main.pack(side="left", fill="both", expand=True)
        topbar = tk.Frame(main, bg=self.colors["sidebar"], height=62, highlightthickness=1, highlightbackground=self.colors["border"])
        topbar.pack(fill="x")
        topbar.pack_propagate(False)
        tk.Label(topbar, text="Downloads", bg=self.colors["sidebar"], fg=self.colors["muted"], font=("Segoe UI", 10, "bold")).pack(side="left", padx=24)
        ttk.Button(topbar, text="⚙  Configurações", command=self._open_settings).pack(side="right", padx=18, pady=12)
        tk.Label(topbar, textvariable=self.count_var, bg=self.colors["sidebar"], fg=self.colors["muted"], font=("Segoe UI", 9)).pack(side="right", padx=12)

        self.page_host = tk.Frame(main, bg=self.colors["bg"])
        self.page_host.pack(fill="both", expand=True)
        self.pages = {"center": tk.Frame(self.page_host, bg=self.colors["bg"]),
                      "history": tk.Frame(self.page_host, bg=self.colors["bg"])}
        self._build_center_page(self.pages["center"])
        self._build_history_page(self.pages["history"])
        self._show_page("center")
        self._refresh_history()

    def _nav_button(self, parent, key, text, command):
        button = tk.Button(parent, text=text, command=command, bg=self.colors["sidebar"], fg=self.colors["muted"],
                           activebackground=self.colors["panel2"], activeforeground="white", relief="flat",
                           anchor="w", padx=16, pady=13, font=("Segoe UI", 9, "bold"), cursor="hand2")
        button.pack(fill="x", padx=8, pady=3)
        self.nav_buttons[key] = button

    def _show_page(self, name):
        for page in self.pages.values():
            page.pack_forget()
        self.pages[name].pack(fill="both", expand=True)
        for key, button in self.nav_buttons.items():
            active = key == name or (key == "queue" and name == "center" and getattr(self, "current_filter", "All") == "Pendente")
            button.configure(bg=self.colors["panel2"] if active else self.colors["sidebar"],
                             fg=self.colors["purple2"] if active else self.colors["muted"])

    def _build_center_page(self, page):
        header = tk.Frame(page, bg=self.colors["bg"])
        header.pack(fill="x", padx=30, pady=(26, 18))
        tk.Label(header, text="Central de downloads", bg=self.colors["bg"], fg=self.colors["text"], font=("Segoe UI", 23, "bold")).pack(anchor="w")
        tk.Label(header, text="Acompanhe downloads ativos, concluídos e com falha em um só lugar.", bg=self.colors["bg"], fg=self.colors["muted"], font=("Segoe UI", 10)).pack(anchor="w", pady=(3, 0))

        tools = tk.Frame(page, bg=self.colors["bg"])
        tools.pack(fill="x", padx=30, pady=(0, 14))
        filters = tk.Frame(tools, bg=self.colors["panel"], highlightthickness=1, highlightbackground=self.colors["border"])
        filters.pack(side="left")
        self.filter_buttons = {}
        for label in ("All", "Baixando", "Concluído", "Erro"):
            button = tk.Button(filters, text=label, command=lambda value=label: self._set_filter(value),
                               bg=self.colors["panel"], fg=self.colors["muted"], activebackground=self.colors["purple"],
                               activeforeground="white", relief="flat", padx=18, pady=9, font=("Segoe UI", 9, "bold"), cursor="hand2")
            button.pack(side="left")
            self.filter_buttons[label] = button
        ttk.Button(tools, text="＋  Adicionar download", command=self._open_new_download).pack(side="right")

        container = tk.Frame(page, bg=self.colors["bg"])
        container.pack(fill="both", expand=True, padx=(30, 20), pady=(0, 20))
        self.canvas = tk.Canvas(container, bg=self.colors["bg"], highlightthickness=0, bd=0)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=self.canvas.yview)
        self.list_frame = tk.Frame(self.canvas, bg=self.colors["bg"])
        self.list_frame.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas_window = self.canvas.create_window((0, 0), window=self.list_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.canvas_window, width=e.width))
        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self._set_filter("All")

    def _build_history_page(self, page):
        header = tk.Frame(page, bg=self.colors["bg"])
        header.pack(fill="x", padx=30, pady=(26, 16))
        tk.Label(header, text="Histórico", bg=self.colors["bg"], fg=self.colors["text"], font=("Segoe UI", 23, "bold")).pack(anchor="w")
        tk.Label(header, text="Seus downloads permanecem salvos neste dispositivo.", bg=self.colors["bg"], fg=self.colors["muted"], font=("Segoe UI", 10)).pack(anchor="w", pady=(3, 0))
        table_wrap = tk.Frame(page, bg=self.colors["bg"])
        table_wrap.pack(fill="both", expand=True, padx=30, pady=(0, 12))
        columns = ("date", "title", "url", "format", "status", "destination", "size", "error")
        self.history_tree = ttk.Treeview(table_wrap, columns=columns, show="headings")
        headings = (("date", "Data"), ("title", "Título"), ("url", "URL"), ("format", "Formato"),
                    ("status", "Estado"), ("destination", "Destino"), ("size", "Bytes"), ("error", "Erro"))
        for key, label in headings:
            self.history_tree.heading(key, text=label)
        for key, width in (("date", 145), ("title", 200), ("url", 220), ("format", 70), ("status", 100), ("destination", 220), ("size", 90), ("error", 240)):
            self.history_tree.column(key, width=width, minwidth=60, stretch=key in ("title", "url", "destination", "error"))
        history_scroll = ttk.Scrollbar(table_wrap, orient="vertical", command=self.history_tree.yview)
        self.history_tree.configure(yscrollcommand=history_scroll.set)
        history_scroll.pack(side="right", fill="y")
        self.history_tree.pack(side="left", fill="both", expand=True)
        actions = tk.Frame(page, bg=self.colors["bg"])
        actions.pack(fill="x", padx=30, pady=(0, 20))
        for label, command in (("Atualizar", self._refresh_history), ("Retomar / Reprocessar", self._retry_history_item),
                               ("Abrir arquivo", self._open_history_file), ("Abrir pasta", self._open_history_folder),
                               ("Limpar registros antigos", self._clear_history)):
            ttk.Button(actions, text=label, command=command).pack(side="left", padx=(0, 8))

    def _set_filter(self, value):
        self.current_filter = value
        if not hasattr(self, "cards"):
            return
        for card in self.cards.values():
            state = card["state"]
            visible = (value == "All" or (value == "Baixando" and state in ("Baixando", "Obtendo informações", "Processando arquivo"))
                       or state == value or (value == "Pendente" and state == "Pendente"))
            is_visible = card["frame"].winfo_manager() == "pack"
            if visible and not is_visible:
                card["frame"].pack(fill="x", pady=7, padx=2)
            elif not visible and is_visible:
                card["frame"].pack_forget()
        if hasattr(self, "filter_buttons"):
            for label, button in self.filter_buttons.items():
                selected = label == value
                button.configure(bg=self.colors["purple"] if selected else self.colors["panel"],
                                 fg="white" if selected else self.colors["muted"])

    def _open_new_download(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Novo download")
        dialog.geometry("760x330")
        dialog.configure(bg=self.colors["bg"])
        dialog.transient(self.root)
        dialog.resizable(False, False)
        form = ttk.Frame(dialog, padding=18)
        form.pack(fill="both", expand=True)
        ttk.Label(form, text="URL do vídeo ou playlist").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 4))
        url = ttk.Entry(form, textvariable=self.url_var, width=72)
        url.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(0, 12))
        ttk.Label(form, text="Formato").grid(row=2, column=0, sticky="w")
        ttk.Label(form, text="Qualidade").grid(row=2, column=1, sticky="w")
        ttk.Label(form, text="Escopo").grid(row=2, column=2, sticky="w")
        ttk.Combobox(form, textvariable=self.format_var, values=("mp4", "mp3", "avi", "m4a", "wav", "best"), state="readonly", width=16).grid(row=3, column=0, sticky="ew", padx=(0, 8), pady=(4, 12))
        ttk.Combobox(form, textvariable=self.quality_var, values=("best", "360", "480", "720", "1080", "1440", "2160"), state="readonly", width=16).grid(row=3, column=1, sticky="ew", padx=8, pady=(4, 12))
        ttk.Combobox(form, textvariable=self.scope_var, values=("video", "playlist"), state="readonly", width=16).grid(row=3, column=2, sticky="ew", padx=(8, 0), pady=(4, 12))
        ttk.Label(form, text="Pasta de destino").grid(row=4, column=0, columnspan=3, sticky="w")
        ttk.Entry(form, textvariable=self.default_folder).grid(row=5, column=0, columnspan=2, sticky="ew", padx=(0, 8), pady=(4, 14))
        ttk.Button(form, text="Escolher…", command=self._choose_folder).grid(row=5, column=2, sticky="ew", pady=(4, 14))
        ttk.Button(form, text="Adicionar à fila", command=lambda: self._add_manual(dialog)).grid(row=6, column=0, columnspan=3, sticky="ew")
        for col in range(3):
            form.columnconfigure(col, weight=1)
        url.focus_set()
        dialog.bind("<Return>", lambda _event: self._add_manual(dialog))

    def _selected_history_row(self):
        selected = self.history_tree.selection()
        if not selected:
            messagebox.showinfo("Histórico", "Selecione um registro primeiro.")
            return None
        row = self.history.get(selected[0])
        if not row:
            self._refresh_history()
            messagebox.showinfo("Histórico", "Esse registro não está mais disponível.")
        return row

    def _open_settings(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Configurações")
        dialog.transient(self.root)
        dialog.resizable(False, False)
        frame = ttk.Frame(dialog, padding=16)
        frame.pack(fill="both", expand=True)
        folder = tk.StringVar(value=self.default_folder.get())
        fmt = tk.StringVar(value=self.format_var.get())
        quality = tk.StringVar(value=self.quality_var.get())
        scope = tk.StringVar(value=self.scope_var.get())
        notifications = tk.BooleanVar(value=self.settings.get("notifications", True))
        concurrency = tk.StringVar(value=str(self.settings.get("max_concurrent_downloads", 1)))
        speed_limit = tk.StringVar(value=str(self.settings.get("download_limit_mbps", 0)))

        ttk.Label(frame, text="Pasta padrão").grid(row=0, column=0, sticky="w", pady=5)
        ttk.Entry(frame, textvariable=folder, width=48).grid(row=0, column=1, sticky="ew", padx=8)

        def choose_settings_folder():
            chosen = filedialog.askdirectory(parent=dialog, title="Pasta padrão para downloads", mustexist=False)
            if chosen:
                folder.set(chosen)

        ttk.Button(frame, text="Escolher…", command=choose_settings_folder).grid(row=0, column=2)
        for row, label, variable, values in (
            (1, "Formato padrão", fmt, ("mp4", "mp3", "avi", "m4a", "wav", "best")),
            (2, "Qualidade padrão", quality, ("best", "360", "480", "720", "1080", "1440", "2160")),
            (3, "Escopo padrão", scope, ("video", "playlist")),
        ):
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=5)
            ttk.Combobox(frame, textvariable=variable, values=values, state="readonly", width=16).grid(row=row, column=1, sticky="w", padx=8)
        ttk.Checkbutton(frame, text="Notificar ao concluir ou falhar downloads", variable=notifications).grid(row=4, column=0, columnspan=3, sticky="w", pady=(10, 6))
        ttk.Label(frame, text="Downloads simultâneos (máximo 4)").grid(row=5, column=0, sticky="w", pady=5)
        ttk.Combobox(frame, textvariable=concurrency, values=("1", "2", "3", "4"), state="readonly", width=8).grid(row=5, column=1, sticky="w", padx=8)
        ttk.Label(frame, text="Limite por download (MB/s; 0 = sem limite)").grid(row=6, column=0, sticky="w", pady=5)
        ttk.Entry(frame, textvariable=speed_limit, width=12).grid(row=6, column=1, sticky="w", padx=8)
        ttk.Label(frame, text="A alteração de velocidade vale para downloads iniciados depois de salvar.", foreground="#666666").grid(row=7, column=0, columnspan=3, sticky="w", pady=(4, 0))

        def save_and_close():
            destination = folder.get().strip()
            if not destination:
                messagebox.showerror("Configurações", "Informe a pasta padrão.", parent=dialog)
                return
            try:
                max_concurrent = max(1, min(4, int(concurrency.get())))
                limit_mbps = float(speed_limit.get().strip().replace(",", "."))
                if not math.isfinite(limit_mbps) or not 0 <= limit_mbps <= 1024:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Configurações", "Concorrência ou limite de velocidade inválido.", parent=dialog)
                return
            values = {"destination": destination, "format": fmt.get(), "quality": quality.get(),
                      "scope": scope.get(), "notifications": notifications.get(),
                      "max_concurrent_downloads": max_concurrent, "download_limit_mbps": limit_mbps}
            try:
                save_settings(values)
            except OSError as exc:
                messagebox.showerror("Configurações", f"Não foi possível salvar as preferências:\n{exc}", parent=dialog)
                return
            self.settings = values
            self.default_folder.set(destination)
            self.format_var.set(fmt.get())
            self.quality_var.set(quality.get())
            self.scope_var.set(scope.get())
            self.engine.set_configuration(max_concurrent, limit_mbps)
            dialog.destroy()

        actions = ttk.Frame(frame)
        actions.grid(row=8, column=0, columnspan=3, sticky="e", pady=(10, 0))
        ttk.Button(actions, text="Cancelar", command=dialog.destroy).pack(side="right")
        ttk.Button(actions, text="Salvar", command=save_and_close).pack(side="right", padx=8)
        frame.columnconfigure(1, weight=1)

    def _notify(self, title, message):
        if not self.settings.get("notifications", True):
            return
        def show():
            try:
                from win11toast import toast
                toast(title, message)
            except Exception:
                # Falhas nas notificações do sistema não devem interromper a fila.
                pass
        Thread(target=show, daemon=True, name="windows-notification").start()

    def _retry_history_item(self):
        row = self._selected_history_row()
        if not row:
            return
        if row["status"] not in ("Erro", "Cancelado", "Interrompido"):
            messagebox.showinfo("Histórico", "Somente downloads com erro, cancelados ou interrompidos podem ser reprocessados.")
            return
        try:
            task = DownloadTask.direct(row["url"], row["format"], row["quality"],
                                       row["scope"], row["destination"])
            task.title = row["title"] or "Obtendo título..."
            self._enqueue(task)
            self._select_tab(0)
        except Exception as exc:
            messagebox.showerror("Não foi possível reprocessar", str(exc))

    def _open_history_file(self):
        row = self._selected_history_row()
        if not row:
            return
        import os
        path = Path(row["output_path"]) if row["output_path"] else None
        if not path or not path.is_file():
            messagebox.showinfo("Arquivo indisponível", "O arquivo final não foi localizado. Use ‘Abrir pasta’ para verificar o destino.")
            return
        os.startfile(str(path))

    def _open_history_folder(self):
        row = self._selected_history_row()
        if not row:
            return
        import os
        path = Path(row["destination"])
        if not path.is_dir():
            messagebox.showerror("Pasta indisponível", f"A pasta não existe mais:\n{path}")
            return
        os.startfile(str(path))

    def _select_tab(self, index):
        if index == 0:
            self._set_filter("All")
        self._show_page("center" if index == 0 else "history")

    def _refresh_history(self):
        for item in self.history_tree.get_children():
            self.history_tree.delete(item)
        for row in self.history.recent():
            self.history_tree.insert("", "end", iid=row["id"], values=(row["created_at"], row["title"], row["url"],
                row["format"].upper(), row["status"], row["destination"],
                row["downloaded_bytes"], row["error"]))

    def _clear_history(self):
        if not messagebox.askyesno("Limpar histórico", "Apagar os registros com mais de 90 dias? Os arquivos baixados não serão apagados."):
            return
        removed = self.history.clear_older_than(90)
        self._refresh_history()
        messagebox.showinfo("Histórico", f"{removed} registro(s) removido(s). Os arquivos baixados não foram apagados.")

    def _choose_folder(self):
        chosen = filedialog.askdirectory(title="Escolha a pasta de destino", mustexist=True)
        if chosen:
            self.default_folder.set(chosen)

    def _open_default_folder(self):
        path = Path(self.default_folder.get()).expanduser()
        path.mkdir(parents=True, exist_ok=True)
        import os
        os.startfile(str(path))

    def _add_manual(self, dialog=None):
        try:
            self.settings.update(destination=self.default_folder.get(), format=self.format_var.get(),
                                 quality=self.quality_var.get(), scope=self.scope_var.get())
            try:
                save_settings(self.settings)
            except OSError:
                pass
            task = DownloadTask.direct(
                self.url_var.get(), self.format_var.get(), self.quality_var.get(),
                self.scope_var.get(), self.default_folder.get()
            )
            self._enqueue(task)
            self.url_var.set("")
            if dialog:
                dialog.destroy()
        except Exception as exc:
            messagebox.showerror("Não foi possível adicionar", str(exc))

    def _add_protocol(self, uri):
        try:
            task = task_from_uri(uri)
            self._enqueue(task)
            self.root.deiconify()
            self.root.lift()
        except Exception as exc:
            messagebox.showerror("URI ytdlp inválida", str(exc))

    def _enqueue(self, task):
        self.tasks[task.id] = task
        self.history.add(task)
        self._refresh_history()
        self._create_card(task)
        self._set_filter(self.current_filter)
        self.engine.add(task)
        self._update_count()

    def _create_card(self, task):
        frame = tk.Frame(self.list_frame, bg=self.colors["border"], padx=1, pady=1)
        frame.pack(fill="x", pady=7, padx=2)
        body = tk.Frame(frame, bg=self.colors["panel"], padx=14, pady=13)
        body.pack(fill="x")
        top = tk.Frame(body, bg=self.colors["panel"])
        top.pack(fill="x")
        thumbnail = tk.Label(top, text="▶", bg="#202c52", fg=self.colors["purple2"], font=("Segoe UI Symbol", 21, "bold"), width=6, height=2)
        thumbnail.pack(side="left", padx=(0, 16))
        details = tk.Frame(top, bg=self.colors["panel"])
        details.pack(side="left", fill="x", expand=True)
        title = tk.Label(details, text=task.title, bg=self.colors["panel"], fg=self.colors["text"], font=("Segoe UI", 12, "bold"), anchor="w")
        title.pack(fill="x", pady=(2, 5))
        from urllib.parse import urlsplit
        site = urlsplit(task.url).netloc or task.url
        source = tk.Label(details, text=site, bg=self.colors["panel"], fg=self.colors["muted"], font=("Segoe UI", 9), anchor="w")
        source.pack(fill="x")
        badge = tk.Label(top, text=task.status, bg="#342b66", fg=self.colors["purple2"], font=("Segoe UI", 9, "bold"), padx=12, pady=6)
        badge.pack(side="right", anchor="n", padx=(12, 0))

        metadata = tk.Frame(body, bg=self.colors["panel"])
        metadata.pack(fill="x", pady=(11, 9))
        for text in (f"Formato  {task.format.upper()}", f"Qualidade  {task.quality}", f"Escopo  {task.scope}", f"Destino  {task.destination.name}"):
            tk.Label(metadata, text=text, bg=self.colors["panel2"], fg=self.colors["muted"], font=("Segoe UI", 8), padx=9, pady=5).pack(side="left", padx=(0, 7))
        progress = ttk.Progressbar(body, mode="determinate", maximum=100, style="Accent.Horizontal.TProgressbar")
        progress.pack(fill="x")
        status = tk.Label(body, text="Pendente · Aguardando na fila", bg=self.colors["panel"], fg=self.colors["muted"], font=("Segoe UI", 9), anchor="w")
        status.pack(fill="x", pady=(7, 0))
        controls = tk.Frame(body, bg=self.colors["panel"])
        controls.pack(fill="x", pady=(9, 0))
        pause_button = ttk.Button(controls, text="Ⅱ  Pausar", command=lambda t=task: self._toggle_pause(t))
        pause_button.pack(side="left")
        cancel_button = ttk.Button(controls, text="×  Cancelar", command=lambda t=task: self._cancel_task(t))
        cancel_button.pack(side="left", padx=(7, 0))
        open_button = ttk.Button(controls, text="Abrir pasta", command=lambda t=task: self._open_task_folder(t))
        open_button.pack(side="right")
        self.cards[task.id] = {"frame": frame, "title": title, "detail": source,
                               "progress": progress, "status": status, "badge": badge, "state": "Pendente",
                               "pause_button": pause_button, "cancel_button": cancel_button}

    def _toggle_pause(self, task):
        card = self.cards.get(task.id)
        if not card:
            return
        state = card["state"]
        if state == "Pausado":
            self.engine.resume(task)
            card["pause_button"].configure(text="Ⅱ  Pausar")
        elif state in ("Baixando", "Obtendo informações"):
            self.engine.pause(task)
            card["pause_button"].configure(text="↻  Retomar")

    def _cancel_task(self, task):
        card = self.cards.get(task.id)
        if not card or card["state"] in ("Concluído", "Erro", "Cancelado"):
            return
        self.engine.cancel(task)
        card["cancel_button"].configure(state="disabled")
        card["pause_button"].configure(state="disabled")

    def _open_task_folder(self, task):
        import os
        if task.destination.is_dir():
            os.startfile(str(task.destination))

    def _update_count(self):
        states = [card["state"] for card in self.cards.values()]
        active = sum(states.count(state) for state in ("Baixando", "Obtendo informações", "Processando arquivo", "Pendente"))
        done = states.count("Concluído")
        errors = states.count("Erro")
        self.count_var.set(f"{len(states)} itens · {active} ativos/fila · {done} concluídos · {errors} erros")

    @staticmethod
    def _format_bytes(value):
        if value is None:
            return "Tamanho não informado"
        size = float(value)
        for unit in ("B", "KB", "MB", "GB", "TB"):
            if size < 1024 or unit == "TB":
                return f"{size:.1f} {unit}"
            size /= 1024

    def _handle_event(self, event):
        card = self.cards.get(event.get("id"))
        if not card:
            return
        kind = event.get("type")
        update = {"status": event.get("status")}
        if kind == "metadata":
            update.update(title=event.get("title"), estimated=event.get("estimated"))
        elif kind == "progress":
            update.update(downloaded=event.get("downloaded"), estimated=event.get("total"), output_path=event.get("filename"))
        elif kind == "error":
            update["error"] = event.get("error", "")
        task = self.tasks.get(event.get("id"))
        if task:
            self.history.update(task.id, **update)
            if kind in ("status", "metadata", "completed", "error", "cancelled"):
                self._refresh_history()
        if kind == "status":
            card["state"] = event["status"]
            self._set_card_state(card, event["status"])
            card["status"].configure(text=event["status"])
            if event["status"] == "Pausado":
                card["pause_button"].configure(text="↻  Retomar")
            elif event["status"] == "Baixando":
                card["pause_button"].configure(text="Ⅱ  Pausar")
        elif kind == "metadata":
            card["title"].configure(text=event.get("title") or "Download")
            card["status"].configure(text=f"Estimativa: {self._format_bytes(event.get('estimated'))} · Preparando download")
        elif kind == "progress":
            status = event.get("status", "Baixando")
            card["state"] = status
            self._set_card_state(card, status)
            percent = float(event.get("percent") or 0)
            card["progress"]["value"] = percent
            downloaded = self._format_bytes(event.get("downloaded"))
            total = self._format_bytes(event.get("total"))
            speed = event.get("speed")
            speed_text = f" · {self._format_bytes(speed)}/s" if speed else ""
            eta = event.get("eta")
            eta_text = f" · ETA {int(eta)}s" if eta is not None else ""
            card["status"].configure(text=f"{status} · {percent:.1f}% · {downloaded} / {total}{speed_text}{eta_text}")
        elif kind == "cancelled":
            card["state"] = "Cancelado"
            self._set_card_state(card, "Cancelado")
            card["status"].configure(text="Download cancelado pelo usuário")
            card["pause_button"].configure(state="disabled")
            card["cancel_button"].configure(state="disabled")
        elif kind == "completed":
            card["state"] = "Concluído"
            self._set_card_state(card, "Concluído")
            card["progress"]["value"] = 100
            card["status"].configure(text=f"Concluído · Tamanho estimado: {self._format_bytes(event.get('estimated'))}")
            card["pause_button"].configure(state="disabled")
            card["cancel_button"].configure(state="disabled")
            self._notify("Download concluído", task.title if task else "O arquivo está pronto.")
        elif kind == "error":
            card["state"] = "Erro"
            self._set_card_state(card, "Erro")
            card["status"].configure(text=f"Erro: {event.get('error', 'Falha desconhecida')}")
            card["pause_button"].configure(state="disabled")
            card["cancel_button"].configure(state="disabled")
            self._notify("Falha no download", task.title if task else event.get("error", "Verifique o histórico."))
        self._update_count()
        self._set_filter(self.current_filter)

    def _set_card_state(self, card, status):
        colors = {"Concluído": ("#103b38", self.colors["green"]),
                  "Baixando": ("#152d52", self.colors["blue"]),
                  "Obtendo informações": ("#152d52", self.colors["blue"]),
                  "Processando arquivo": ("#342b66", self.colors["purple2"]),
                  "Pausado": ("#46351e", self.colors["orange"]),
                  "Erro": ("#482a37", self.colors["red"]),
                  "Cancelado": ("#252c40", self.colors["muted"]),
                  "Interrompido": ("#46351e", self.colors["orange"]),
                  "Cancelando": ("#46351e", self.colors["orange"]),
                  "Pendente": ("#342b66", self.colors["purple2"])}
        background, foreground = colors.get(status, ("#252c40", self.colors["muted"]))
        card["badge"].configure(text=status, bg=background, fg=foreground)
        bar_style = ("Completed" if status == "Concluído" else "Failed" if status == "Erro"
                     else "Paused" if status in ("Pausado", "Interrompido") else "Accent")
        card["progress"].configure(style=f"{bar_style}.Horizontal.TProgressbar")

    def _poll_queues(self):
        while True:
            try:
                uri = self.incoming_uris.get_nowait()
            except queue.Empty:
                break
            self._add_protocol(uri)
        while True:
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break
            self._handle_event(event)
        self.root.after(100, self._poll_queues)

    def _close(self):
        self.server.stop()
        self.root.destroy()

    def run(self):
        self.root.mainloop()
