"""Local, interactive walkthrough for the SOD device report."""
import sys
import tkinter as tk
from tkinter import ttk
from time import monotonic
import webbrowser
from PIL import Image, ImageTk

from neto_incident_monitor.login_diagnostics import LoginDiagnostics
from neto_incident_monitor.runtime_paths import ROOT
from neto_incident_monitor.theme import BG, EQUIPMENT_ACCENT, EQUIPMENT_BUTTON_PALETTE, MUTED, SURFACE, TEXT
from neto_incident_monitor.widgets import RoundedButton
from neto_incident_monitor.window_style import move_popup


REPORT_URL = 'https://sod.leroymerlin.pl/PlusWorkflow/CreateSavedReport.do?reportId=6'
# Highlight bounds in the original screenshots, before fitting them to the window.
SCREENSHOTS = {
    2: ('sod-filter.png', (463, 73, 563, 129)),
    3: ('sod-excel.png', (155, 54, 230, 94)),
}
PAGES = (
    ('Przygotuj plik Excel z SOD',
     'Najpierw pobierz raport urządzeń z systemu SOD. Jeśli masz już plik .xlsx, kliknij „Importuj”.'),
    ('Otwórz raport w SOD',
     'Kliknij poniżej, aby otworzyć raport „10 ZIT - lista urządzeń w lokalizacji” w przeglądarce. '
     'W razie potrzeby zaloguj się do SOD.'),
    ('Wyświetl wszystkie urządzenia',
     'W sekcji „Filtruj wyniki raportu” pozostaw pola „Ograniczenia” puste. '
     'Zachowaj domyślne ustawienia i kliknij „Filtruj” pod formularzem.'),
    ('Pobierz plik Excel',
     'Poczekaj, aż pojawi się lista urządzeń. Przewiń stronę na sam dół. '
     'Pod listą, na środku strony, kliknij „Excel” między „CSV” i „PDF”.'),
    ('Wybierz pobrany plik',
     'Wróć do tego okna, kliknij „Importuj” i wybierz pobrany plik .xlsx. '
     'Przed zatwierdzeniem sprawdź podsumowanie zmian.'),
)


class ImportGuide(tk.Toplevel):
    def __init__(self, parent, skip, decision):
        super().__init__(parent, bg=BG)
        self.withdraw()
        self.transient(parent)
        self.title('Import pliku Excel z SOD')
        self.resizable(False, False)
        self.decision = decision
        self.skip = tk.BooleanVar(self, value=skip)
        self.log = LoginDiagnostics(source='equipment')
        self.started = monotonic()
        self.log.record('equipment_import', equipment_stage='guide', outcome='started')
        self.protocol('WM_DELETE_WINDOW', self.finish)
        self.bind('<Escape>', lambda _: self.finish())
        self.bind('<Left>', lambda _: self.show(self.page - 1))
        self.bind('<Right>', lambda _: self.show(self.page + 1))
        self.body = tk.Frame(self, bg=BG, padx=24, pady=22)
        self.body.pack(fill='both', expand=True)
        self.show(0)

    def show_screenshot(self, parent, page, available):
        filename, bounds = SCREENSHOTS[page]
        try:
            with Image.open(ROOT / 'assets' / filename) as source:
                ratio = min(1, available / source.width)
                size = round(source.width * ratio), round(source.height * ratio)
                photo = ImageTk.PhotoImage(source.resize(size, Image.Resampling.LANCZOS), master=parent)
        except OSError:
            self.log.record('equipment_import', equipment_stage='guide_image', outcome='error')
            tk.Label(parent, text='Nie udało się wyświetlić zrzutu ekranu SOD.', bg=SURFACE, fg=MUTED).pack()
            return
        canvas = tk.Canvas(parent, width=size[0], height=size[1], bd=0, highlightthickness=0, bg=SURFACE)
        canvas.pack()
        canvas.photo = photo
        canvas.create_image(0, 0, image=photo, anchor='nw')
        canvas.create_rectangle(*(round(n * ratio) for n in bounds), outline=EQUIPMENT_ACCENT, width=3)

    def show(self, page):
        if not 0 <= page < len(PAGES):
            return
        self.page = page
        for widget in self.body.winfo_children():
            widget.destroy()
        title, instructions = PAGES[page]
        caption = f'SOD     /     KROK {page} Z {len(PAGES)-1}' if page else 'ZARZĄDZANIE SPRZĘTEM'
        tk.Label(self.body, text=caption, fg=EQUIPMENT_ACCENT, bg=BG,
                 font=('Segoe UI', 9, 'bold')).pack(anchor='w')
        tk.Label(self.body, text=title, fg=TEXT, bg=BG, font=('Segoe UI', 15, 'bold')).pack(anchor='w', pady=(6, 8))
        scale = max(1, self.winfo_fpixels('1i') / 96)
        line_width = round(468 * min(scale, 1.65))
        if page:
            line_width = min(1055, max(468, self.winfo_screenwidth() - 112))
        tk.Label(self.body, text=instructions, fg=MUTED, bg=BG, font=('Segoe UI', 10),
                 wraplength=line_width, justify='left').pack(anchor='w')
        if page:
            sample = tk.Frame(self.body, bg=SURFACE, padx=16, pady=16)
            sample.pack(fill='x', pady=(16, 0))
            if page == 1:
                RoundedButton(sample, 'Otwórz raport w SOD  ↗', self.open_report,
                              palette=EQUIPMENT_BUTTON_PALETTE).pack()
                self.link_status = tk.Label(sample, text='sod.leroymerlin.pl', bg=SURFACE, fg=MUTED)
                self.link_status.pack(pady=(6, 0))
            elif page in SCREENSHOTS:
                self.show_screenshot(sample, page, line_width - 32)
            else:
                tk.Label(sample, text='Po zatwierdzeniu nowy raport zastąpi cały dotychczasowy zestaw urządzeń.',
                         bg=SURFACE, fg=TEXT, wraplength=line_width-40, justify='left').pack(anchor='w')
        if page in (0, len(PAGES)-1):
            self.checkbox = ttk.Checkbutton(self.body, text='Nie pokazuj ponownie', variable=self.skip,
                                            style='App.TCheckbutton')
            self.checkbox.pack(anchor='w', pady=(18, 0))
            tk.Label(self.body, text='F1 otwiera tę instrukcję w oknie zarządzania sprzętem.',
                     bg=BG, fg=MUTED, wraplength=line_width, justify='left').pack(anchor='w')
        actions = tk.Frame(self.body, bg=BG)
        actions.pack(side='bottom', fill='x', pady=(20, 0))
        last = page in (0, len(PAGES)-1)
        self.primary = RoundedButton(actions, 'Importuj' if last else 'Dalej',
                                     (lambda: self.finish(self.skip.get())) if last else (lambda: self.show(page + 1)),
                                     background=BG, palette=EQUIPMENT_BUTTON_PALETTE)
        self.primary.pack(side='right')
        self.secondary = RoundedButton(actions, 'Wstecz' if page else 'Instrukcja',
                                       lambda: self.show(page - 1 if page else 1), background=BG)
        self.secondary.pack(side='right', padx=8)
        self.update_idletasks()
        width = max(line_width + 52, self.winfo_reqwidth())
        height = max(round(260 + 180 * scale) if page else 0, self.winfo_reqheight())
        self.geometry(f'{width}x{height}')
        self.update_idletasks()
        if self.state() == 'withdrawn':
            self.deiconify()
            self.update_idletasks()
        if sys.platform == 'win32':
            move_popup(self, self.master.winfo_rootx() + self.master.winfo_width() // 2,
                       self.master.winfo_rooty() + self.master.winfo_height() // 2, center=True)
        else:
            self.geometry(f'+{max(0, (self.winfo_screenwidth()-width)//2)}+{max(0, (self.winfo_screenheight()-height)//2)}')
        self.primary.focus_set()

    def open_report(self):
        start = monotonic()
        try:
            opened = webbrowser.open(REPORT_URL)
        except (OSError, webbrowser.Error):
            opened = False
        self.log.record('equipment_import', equipment_stage='sod_report',
                        outcome='returned' if opened else 'error', duration_ms=round((monotonic()-start)*1000))
        if not opened:
            self.link_status.configure(text='Nie udało się otworzyć raportu. Skopiuj adres do przeglądarki.')
            if not hasattr(self, 'address') or not self.address.winfo_exists():
                self.address = ttk.Entry(self.link_status.master)
                self.address.insert(0, REPORT_URL)
                self.address.configure(state='readonly')
                self.address.pack(fill='x')
                self.update_idletasks()
                if self.winfo_reqheight() > self.winfo_height():
                    self.geometry(f'{self.winfo_width()}x{self.winfo_reqheight()}')
            self.address.focus_set()
            self.address.select_range(0, 'end')

    def finish(self, skip=None):
        self.log.record('equipment_import', equipment_stage='guide',
                        outcome='cancelled' if skip is None else 'confirmed',
                        duration_ms=round((monotonic()-self.started)*1000))
        self.destroy()
        self.decision(skip, self.log)

    def destroy(self):
        super().destroy()
        # Release the Tcl variable on the Tk thread before starting a file operation.
        self.skip = None
