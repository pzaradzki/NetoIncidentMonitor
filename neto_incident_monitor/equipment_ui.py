"""Independent Tk window for importing and exploring equipment records."""
from datetime import date
from queue import Empty, SimpleQueue
from threading import Event, Thread
from time import monotonic
import tkinter as tk
from tkinter import filedialog, ttk
from tkinter.font import Font
from PIL import Image, ImageDraw, ImageTk

from neto_incident_monitor.equipment_data import (
    ALL_EQUIPMENT, DUE_LONG_TERM, MISSING_LEASE_END, STATUS_GROUPS, EquipmentImportError, StoreRecords, load_equipment,
)
from neto_incident_monitor.equipment_export import export_equipment
from neto_incident_monitor.equipment_filter_dialogs import CategoryFilterDialog, DateRangeDialog, EquipmentColumnsDialog
from neto_incident_monitor.equipment_location_picker import EquipmentLocationPicker
from neto_incident_monitor.equipment_controls import (
    SELECTED_ROW, EquipmentCellStyles, ToolbarButton, equipment_menu, rounded_edges, small_icon, toolbar_fields,
)
from neto_incident_monitor.equipment_tile_art import TILE_ART, tile_icon, tint_surface
from neto_incident_monitor.equipment_import_guide import ImportGuide
from neto_incident_monitor.equipment_store import EquipmentPreview, EquipmentStore, SavedEquipment
from neto_incident_monitor.equipment_table import (
    DEFAULT_COLUMNS, TABLE_COLUMNS, EquipmentTableState, cell_text, column_value,
)
from neto_incident_monitor.login_diagnostics import LoginDiagnostics
from neto_incident_monitor.read_errors import Cancelled
from neto_incident_monitor.sod_report import ERRORS as SOD_ERRORS, MESSAGES as SOD_MESSAGES
from neto_incident_monitor.theme import BG, EQUIPMENT_ACCENT, MUTED, SURFACE, TEXT
from neto_incident_monitor.tree_cell_outline import TreeCellOutline
from neto_incident_monitor.tree_column_drag import TreeColumnDrag, column_at, move_visible_column
from neto_incident_monitor.widgets import (
    RoundedButton, TabTooltip, TreeHeadingTooltip, open_confirmation, rounded_surface, update_grid_scrollbar,
)
from neto_incident_monitor.xlsx_rows import WorkbookSizeError


HEADER = '#202329'
BORDER = '#3b414b'
SELECTED = '#302a24'
PAGE_SIZE = 100
# NUL cannot occur in an XML location name. Only the preference uses this key.
ALL_STORES = '\0all'
SEARCH_DELAY_MS = 120
MIN_WINDOW_WIDTH = 875
MIN_WINDOW_HEIGHT = 650
TILE_ROWS = (
    tuple((status, status) for status in STATUS_GROUPS),
    ((ALL_EQUIPMENT, 'Wszystkie urządzenia'), ('due', 'Statusy do zmiany'),
     (DUE_LONG_TERM, 'Statusy do zmiany (Long-term)'),
     ('late', 'Zaległe statusy do zmiany'),
     (MISSING_LEASE_END, 'Urządzenia bez daty końca leasingu')),
)
TILE_SCOPE = ('Liczone są rekordy z wybranej lokalizacji po uwzględnieniu przełączników Urządzenia i Telefony '
              'oraz wykluczeń kategorii.')
INSTALLED_LEASE_DATE = ('Dla Installed i Released liczy się wcześniejsza z poprawnych dat „Koniec leasingu” '
                        'i „Pierwotna data”. Jeśli poprawna jest tylko jedna, używana jest ta data.')
TILE_DESCRIPTIONS = {
    'Installed': 'Zlicza rekordy ze statusem „Installed” lub „Released”.',
    'due': ('Sprzęt ze statusem Installed lub Released, któremu w tym miesiącu trzeba zmienić status, '
            'bo jego leasing kończy się w następnym kwartale.\n\n'
            'Przykład. Leasing kończy się 20 czerwca. Sprzęt jest na tym kafelku od 1 do 31 marca.\n\n'
            f'{INSTALLED_LEASE_DATE}'),
    DUE_LONG_TERM: ('Sprzęt ze statusem Long-term extension, któremu w tym miesiącu trzeba zmienić status, '
                    'bo przedłużony leasing kończy się w następnym kwartale.\n\n'
                    'Przykład. Jeśli „Przedłużona data” to 20 czerwca, sprzęt jest na tym kafelku od 1 do 31 marca.'),
    'late': ('Sprzęt ze statusem Installed, Released lub Long-term extension, dla którego minął termin zmiany statusu.\n\n'
             'Przykład. Jeśli leasing kończy się 20 czerwca, status trzeba zmienić do 31 marca. '
             'Jeśli sprzęt nadal ma jeden z tych statusów, trafia tutaj od 1 kwietnia.'),
    MISSING_LEASE_END: ('Zlicza rekordy, dla których brakuje poprawnej daty końca leasingu. '
                        f'{INSTALLED_LEASE_DATE} Dla Long-term extension liczy się „Przedłużona data”. '
                        'Dla pozostałych statusów liczy się „Koniec leasingu”. '
                        'Puste i niepoprawne daty, w tym daty z 1899 roku, są traktowane jako brak wartości.'),
    ALL_EQUIPMENT: 'Zlicza wszystkie rekordy, niezależnie od statusu i daty końca leasingu.',
}
DEFAULT_TILE = (1, 1)
CLEAR_SORT_LABEL = 'Wyczyść sortowanie'
EXCLUSIONS_LABEL = 'Wykluczone kategorie'
LOCAL_EDITS = {'location', 'comment', 'exclusions', 'store_pin', 'columns', 'guide_preference'}
IMPORT_ERRORS = {
    **SOD_ERRORS,
    'header': 'Brakuje wymaganych nagłówków albo nagłówki są powtórzone.',
    'ambiguous_sheet': 'Plik zawiera więcej niż jeden pasujący arkusz.',
    'cell': 'Pole używane przez moduł zawiera formułę lub błąd Excela.',
    'record': 'Pozycja sprzętu nie zawiera identyfikatora SOD lub statusu.',
    'duplicate_device': 'Identyfikator SOD występuje w pliku więcej niż raz. Sprawdź eksport.',
    'access': 'Nie udało się otworzyć pliku. Sprawdź dostęp i spróbuj ponownie.',
    'size': 'Arkusz jest zbyt duży do jednorazowego wczytania.',
    'format': 'Nie udało się odczytać struktury pliku Excel.',
    'comparison': 'Liczebności zestawów nie zgadzają się z podsumowaniem importu.',
    'database_busy': 'Lokalna baza sprzętu jest zajęta. Zaczekaj chwilę i spróbuj ponownie.',
    'database_read': 'Nie udało się odczytać lokalnej bazy sprzętu.',
    'database_write': 'Nie udało się zapisać zestawu w lokalnej bazie sprzętu.',
    'record_missing': 'Tego urządzenia nie ma już w aktualnym zestawie sprzętu.',
    'unexpected': 'Nie udało się zakończyć operacji na zestawie sprzętu.',
}
EXPORT_ERRORS = {
    'export_access': 'Nie udało się zapisać pliku. Sprawdź uprawnienia i zamknij plik, jeśli jest otwarty w Excelu.',
    'export_write': 'Nie udało się zapisać pliku. Sprawdź, czy folder jest dostępny i jest w nim wolne miejsce.',
    'export_size': 'Wynik przekracza limit wierszy Excela. Zawęź widok i spróbuj ponownie.',
    'unexpected': 'Nie udało się zakończyć eksportu sprzętu.',
}


def run_equipment_job(stage, repository, argument, stop, results, log):
    log = log if log is not None else LoginDiagnostics(source='equipment')
    start = monotonic()
    if stage == 'export':
        event = 'equipment_export'
    else:
        event = 'equipment_edit' if stage in LOCAL_EDITS else 'equipment_import'
    scope = {'equipment_stage': stage}
    if stage == 'exclusions':
        scope['equipment_exclusion_count'] = len(argument)
    elif stage == 'store_pin':
        scope['equipment_store_pinned'] = argument[1]
    elif stage == 'columns':
        columns, order, action = argument
        scope.update(equipment_visible_column_count=len(columns), equipment_table_action=action)
    elif stage == 'export':
        destination, records = argument
        scope['row_count'] = len(records)
    log.record(event, **scope, outcome='started')
    result = None
    error = None
    start_compare = None
    try:
        if stage == 'restore':
            repository.skip_guide = repository.guide_marker.is_file()
            result = repository.load(stop)
        elif stage == 'guide_preference':
            repository.save_guide_preference(argument)
        elif stage in ('prepare', 'sod_queue'):
            if stage == 'sod_queue':
                report, count = argument(stop, results, log)
                with report:
                    results.put(('progress', SOD_MESSAGES['sod_parse'], None, log))
                    snapshot = load_equipment(report, stop, log, expected_rows=count)
            else:
                snapshot = load_equipment(argument, stop, log)
            if stop.is_set():
                raise Cancelled()
            log.record('equipment_import', equipment_stage='compare', outcome='started', row_count=snapshot.row_count)
            start_compare = monotonic()
            result = repository.compare(snapshot, stop)
        elif stage == 'write':
            result = repository.save(argument, stop)
        elif stage == 'export':
            result = export_equipment(destination, records, stop)
        elif stage == 'location':
            result = repository.save_location(argument, stop)
        elif stage == 'comment':
            result = repository.save_comment(argument, stop)
        elif stage == 'store_pin':
            result = repository.save_store_pin(argument, stop)
        elif stage == 'columns':
            result = repository.save_column_layout(columns, order, stop)
        else:
            result = repository.save_excluded_categories(argument, stop)
        outcome = 'returned'
    except Cancelled:
        outcome = 'cancelled'
    except EquipmentImportError as failure:
        outcome, error = 'error', failure.reason
    except WorkbookSizeError:
        outcome, error = 'error', 'export_size'
    except OSError as failure:
        outcome, error = 'error', 'unexpected'
        if stage == 'export':
            error = 'export_access' if isinstance(failure, PermissionError) else 'export_write'
    except Exception:
        outcome, error = 'error', 'unexpected'
    facts = {**scope, 'outcome': outcome, 'duration_ms': round((monotonic() - start) * 1000)}
    if isinstance(result, (EquipmentPreview, SavedEquipment)):
        snapshot = result.snapshot
        facts.update(row_count=snapshot.row_count, group_count=len(snapshot.stores), invalid_lease_dates=snapshot.invalid_dates)
    if isinstance(result, EquipmentPreview):
        facts.update(equipment_previous_rows=result.previous_count, equipment_added=result.added,
                     equipment_removed=result.removed, equipment_updated=result.updated)
        if stage == 'write':
            facts['outcome'] = 'conflict'
    if error is not None:
        facts['equipment_error'] = error
    if start_compare is not None:
        log.record('equipment_import', **{**facts, 'equipment_stage': 'compare',
                   'duration_ms': round((monotonic() - start_compare) * 1000)})
    log.record(event, **facts)
    results.put((outcome, result, error, log))


def format_count(number):
    return f'{number:,}'.replace(',', '\u202f')


def record_count(number):
    suffix = 'rekordów'
    if number == 1:
        suffix = 'rekord'
    elif number % 10 in (2, 3, 4) and number % 100 not in (12, 13, 14):
        suffix = 'rekordy'
    return format_count(number) + ' ' + suffix


def heading_images(master):
    images = {}
    for direction in (None, 'ascending', 'descending'):
        for filtered in (False, True):
            image = Image.new('RGBA', (22, 14))
            draw = ImageDraw.Draw(image)
            draw.line(((15, 5), (18, 8), (21, 5)), fill=MUTED, width=1)
            if filtered:
                draw.ellipse((0, 5, 4, 9), fill=EQUIPMENT_ACCENT)
            if direction:
                tip, base = (4, 9) if direction == 'ascending' else (9, 4)
                draw.polygon(((9, tip), (6, base), (12, base)), fill=TEXT)
            images[direction, filtered] = ImageTk.PhotoImage(image, master=master)
    return images


class EquipmentTileTooltip(TabTooltip):
    def is_hovered(self, event):
        left, top, right, bottom = self.widget.coords(self.widget.info_circle)
        return left <= event.x <= right and top <= event.y <= bottom


class EquipmentTile(tk.Canvas):
    INFO_INSET = 8
    INFO_SIZE = 14

    def __init__(self, parent, key, title, description, summary, select):
        super().__init__(parent, bg=BG, height=96, width=1, bd=0, highlightthickness=0,
                         cursor='hand2', takefocus=True)
        self.key = key
        self.summary = summary
        self.symbol, self.tone = TILE_ART[key]
        self.hover = False
        self.icon_size = 0
        self.selected = False
        self.compact = False
        self.background_key = None
        self.surface = self.create_image(0, 0, anchor='nw')
        self.icon = self.create_image(0, 0, anchor='se')
        self.caption = self.create_text(10, 10, anchor='nw', text=title, fill=TEXT, font=('Segoe UI', 9, 'bold'))
        self.number = self.create_text(14, 75, anchor='sw', text='—', fill=TEXT)
        self.info_circle = self.create_oval(0, 0, 0, 0, outline=MUTED)
        self.info_letter = self.create_text(0, 0, text='i', fill=MUTED, font=('Segoe UI', -10, 'bold'))
        for event in ('<Configure>', '<FocusIn>', '<FocusOut>', '<Enter>', '<Leave>'):
            self.bind(event, self.draw_surface)
        self.info_tooltip = EquipmentTileTooltip(self, None, f'{description}\n\n{TILE_SCOPE}')
        for event in ('<Configure>', '<Unmap>', '<Button-1>'):
            self.bind(event, self.info_tooltip.hide, add='+')
        for event in ('<Button-1>', '<Return>', '<space>'):
            self.bind(event, select, add='+')

    def draw_surface(self, event=None):
        width, height = self.winfo_width(), self.winfo_height()
        if min(width, height) < 6:
            return
        if event and event.type in (tk.EventType.Enter, tk.EventType.Leave):
            self.hover = event.type == tk.EventType.Enter
        background = SELECTED if self.selected else '#303640' if self.hover else SURFACE
        border = EQUIPMENT_ACCENT if self.selected else self.tone if self.hover or self.focus_get() is self else BORDER
        key = width, height, background, border
        if key != self.background_key:
            self.background_key = key
            picture = rounded_surface(width, height, BG, background, border).resize(
                (width, height), Image.Resampling.LANCZOS)
            tint_surface(picture, self.tone, self.selected)
            self.picture = ImageTk.PhotoImage(picture, master=self)
            self.itemconfigure(self.surface, image=self.picture)
        info_right = width - self.INFO_INSET
        info_bottom = self.INFO_INSET + self.INFO_SIZE
        self.coords(self.info_circle, info_right - self.INFO_SIZE, self.INFO_INSET, info_right, info_bottom)
        self.coords(self.info_letter, info_right - self.INFO_SIZE / 2, self.INFO_INSET + self.INFO_SIZE / 2)
        self.fit_text(width, height)

    def fit_text(self, width, height):
        padding = 7 if self.compact else 10
        self.coords(self.caption, padding, padding)
        info_left = width - self.INFO_INSET - self.INFO_SIZE
        self.itemconfigure(self.caption, width=max(20, info_left - padding - 5),
                           font=('Segoe UI', -11 if self.compact else -12, 'bold'))
        icon_size = 33 if self.summary else 24 if self.compact else 29
        if self.icon_size != icon_size:
            self.icon_size = icon_size
            self.icon_image = ImageTk.PhotoImage(tile_icon(self.symbol, self.tone, icon_size), master=self)
            self.itemconfigure(self.icon, image=self.icon_image)
        self.coords(self.icon, width - padding, height - 9)
        self.coords(self.number, padding, height - 6)
        size = 29 if self.summary else 22 if self.compact else 25
        self.itemconfigure(self.number, font=('Segoe UI', -size, 'bold'))
        number_height = max(icon_size + 3, height - 6 - self.bbox(self.number)[1])
        limit = self.bbox(self.icon)[0] - 5
        while size > 1 and self.bbox(self.number)[2] > limit:
            size -= 1
            self.itemconfigure(self.number, font=('Segoe UI', -size, 'bold'))
        return self.bbox(self.caption)[3] + number_height + 12

    def show(self, count, selected):
        self.selected = selected
        accent = EQUIPMENT_ACCENT if selected else MUTED
        self.itemconfigure(self.info_circle, outline=accent)
        self.itemconfigure(self.info_letter, fill=accent)
        color = self.tone if self.key == 'late' and count else MUTED if count == 0 and not selected else TEXT
        self.itemconfigure(self.number, text='—' if count is None else format_count(count), fill=color)
        self.draw_surface()


class EquipmentTypeButton(ToolbarButton):
    def __init__(self, parent, text, on_change, icon):
        self.on_change = on_change
        super().__init__(parent, text, self.toggle, icon)

    def toggle(self):
        self.active = not self.active
        self.redraw()
        self.on_change()


class EquipmentCommentDialog(tk.Toplevel):
    def __init__(self, parent, device, comment, save, close):
        super().__init__(parent, bg=BG)
        self.title('Edytuj komentarz')
        self.transient(parent)
        body = ttk.Frame(self, padding=16)
        body.pack(fill='both', expand=True)
        ttk.Label(body, text='ID SOD · ' + device).pack(anchor='w', pady=(0, 8))
        entry = ttk.Frame(body)
        entry.pack(fill='both', expand=True)
        entry.columnconfigure(0, weight=1)
        entry.rowconfigure(0, weight=1)
        self.text = tk.Text(entry, width=52, height=7, wrap='word', bg=SURFACE, fg=TEXT,
                            insertbackground=TEXT, relief='flat', highlightthickness=1,
                            highlightbackground=BORDER, highlightcolor='#929dab',
                            padx=8, pady=6, font=('Segoe UI', 10), undo=True)
        self.text.insert('1.0', comment)
        scrollbar = ttk.Scrollbar(entry, orient='vertical', command=self.text.yview)
        self.text.configure(yscrollcommand=lambda first, last: update_grid_scrollbar(scrollbar, first, last))
        scrollbar.grid(row=0, column=1, sticky='ns')
        self.text.grid(row=0, column=0, sticky='nsew')
        self.error = ttk.Label(body, foreground='#ff9a9c', wraplength=410)
        self.error.pack(anchor='w', pady=(4, 0))
        actions = ttk.Frame(body)
        actions.pack(fill='x', pady=(8, 0))
        self.save_button = RoundedButton(actions, 'Zapisz', lambda: save(device, self.text.get('1.0', 'end-1c')),
                                         primary=True, background=BG)
        self.save_button.pack(side='right')
        self.cancel_button = RoundedButton(actions, 'Anuluj', close, background=BG)
        self.cancel_button.pack(side='right', padx=8)
        self.protocol('WM_DELETE_WINDOW', close)
        self.bind('<Escape>', lambda _: close())
        self.update_idletasks()
        width, height = self.winfo_reqwidth(), self.winfo_reqheight()
        x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - height) // 2
        self.geometry(f'{width}x{height}+{max(0, x)}+{max(0, y)}')
        self.minsize(width, height)
        self.text.focus_set()

    def set_saving(self, saving, message=''):
        state = 'disabled' if saving else 'normal'
        self.text.configure(state=state)
        self.save_button.configure(state=state)
        self.cancel_button.configure(state=state)
        self.error.configure(text=message)
        if not saving:
            self.text.focus_set()


class EquipmentWindow(tk.Toplevel):
    def __init__(self, root, *, database_path=None, layout=None, download_sod=None):
        super().__init__(root, bg=BG)
        self.withdraw()
        self.title('Zarządzanie sprzętem')
        self.minsize(MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)
        self.protocol('WM_DELETE_WINDOW', self.request_close)
        self.repository = EquipmentStore(database_path)
        self.download_sod = download_sod
        self.import_guide = None
        self.bind('<F1>', lambda _: self.request_import(show_guide=True))
        self.revision = None
        self.snapshot = None
        self.preferred_store = None
        self.pinned_stores = frozenset()
        self.excluded_categories = frozenset()
        self.exclusions_dialog = None
        self.columns_dialog = None
        self.visible_columns = DEFAULT_COLUMNS
        self.column_order = tuple(TABLE_COLUMNS)
        self.cell_column = None
        self.comments = {}
        self.comment_dialog = None
        self.store_keys = ()
        self.active = DEFAULT_TILE
        self.page = 0
        self.group_rows = self.visible_rows = ()
        self.table_state = EquipmentTableState()
        self.filter_dialog = None
        self.as_of = date.today()
        self.poll_timer = self.calendar_timer = None
        self.search_timer = None
        self.stop_import = self.results = None
        self.import_thread = self.import_stage = self.import_log = None
        self.prepared_import = self.import_confirmation = None
        self.confirmation_started = None
        self.closing = False
        self.tiles = {}
        self.build()
        layout = layout if isinstance(layout, dict) else {}
        width, height = layout.get('width'), layout.get('height')
        if type(width) is not int or type(height) is not int or width <= 0 or height <= 0:
            width, height = min(1032, self.winfo_screenwidth() - 64), MIN_WINDOW_HEIGHT
        max_width, max_height = self.maxsize()
        width = max(MIN_WINDOW_WIDTH, min(width, max_width, self.winfo_screenwidth()))
        height = max(MIN_WINDOW_HEIGHT, min(height, max_height, self.winfo_screenheight() - 40))
        self.geometry(f'{width}x{height}+{max(0, (self.winfo_screenwidth() - width) // 2)}'
                      f'+{max(0, (self.winfo_screenheight() - height) // 2)}')
        self.render()
        self.deiconify()
        if layout.get('maximized') is True:
            self.state('zoomed')
        self.calendar_timer = self.after(60_000, self.refresh_calendar)
        self.start_job('restore', None, 'Wczytywanie zapisanego zestawu…')

    def build(self):
        self.file_state = tk.StringVar(self, value='Brak wczytanego pliku')
        self.filter_status = tk.StringVar(self)
        footer = tk.Frame(self, bg=BG)
        footer.pack(side='bottom', fill='x', padx=22)
        self.database_icon = small_icon(self, 'database', '#72dfb1')
        self.file_label = tk.Label(footer, textvariable=self.file_state, compound='left', bg=BG, fg=MUTED,
                                   font=('Segoe UI', -12), padx=5, pady=6)
        self.file_label.pack(side='right')
        self.file_trace = self.file_state.trace_add('write', self.show_database_icon)
        tk.Label(footer, textvariable=self.filter_status, bg=BG, fg=MUTED, anchor='w',
                 font=('Segoe UI', -12), padx=0, pady=6).pack(side='left')

        content = tk.Frame(self, bg=BG)
        content.pack(fill='both', expand=True, padx=22, pady=(19, 0))
        toolbar = self.toolbar = tk.Frame(content, bg=BG)
        toolbar.pack(fill='x', pady=(0, 18))
        toolbar.columnconfigure(1, weight=1)
        self.toolbar_wrapped = None
        self.toolbar_filters = tk.Frame(toolbar, bg=BG)
        stores = tk.Frame(self.toolbar_filters, bg=BG, width=140, height=36)
        stores.grid(row=0, column=0, sticky='w')
        stores.pack_propagate(False)
        toolbar_fields(self)
        self.store = EquipmentLocationPicker(stores, self.toggle_store_pin)
        self.store.configure(style='SodLocation.TCombobox', font=('Segoe UI', -12, 'bold'))
        self.store.pack(fill='both', expand=True)
        self.store.bind('<<ComboboxSelected>>', self.select_store)
        filter_buttons = tk.Frame(self.toolbar_filters, bg=BG)
        filter_buttons.grid(row=0, column=1, sticky='w', padx=(10, 0))
        self.devices_button = EquipmentTypeButton(filter_buttons, 'Urządzenia', self.apply_type_filters, 'monitor')
        self.devices_button.pack(side='left', padx=(0, 1))
        self.phones_button = EquipmentTypeButton(filter_buttons, 'Telefony', self.apply_type_filters, 'phone')
        self.phones_button.pack(side='left', padx=(0, 8))
        self.exclusions_button = ToolbarButton(filter_buttons, 'Wykluczenia', self.open_exclusions, 'filter')
        self.exclusions_button.pack(side='left')
        self.search_query = tk.StringVar(self)
        self.search_hint = tk.StringVar(self, value='Szukaj w tabeli')
        self.search_frame = tk.Frame(toolbar, bg=BG)
        self.search_entry = ttk.Entry(self.search_frame, textvariable=self.search_query, width=12,
                                      style='SodSearch.TEntry', font=('Segoe UI', -12))
        self.search_entry.pack(fill='both', expand=True)
        self.search_entry.bind('<ButtonPress-1>', self.show_search_hint, add='+')
        self.search_entry.bind('<FocusIn>', self.show_search_hint, add='+')
        self.search_entry.bind('<FocusOut>', self.show_search_hint, add='+')
        self.search_entry.bind('<Escape>', self.clear_search)
        self.search_trace = self.search_query.trace_add('write', self.schedule_search)
        self.show_search_hint()
        actions = self.toolbar_actions = tk.Frame(toolbar, bg=BG)
        self.columns_button = ToolbarButton(actions, 'Kolumny', self.open_columns, 'columns')
        self.columns_button.pack(side='left', padx=(6, 8))
        self.search_frame.configure(width=self.search_entry.winfo_reqwidth(), height=self.columns_button.button_height)
        self.search_frame.pack_propagate(False)
        self.export_button = ToolbarButton(actions, 'Eksportuj widok', self.request_export, 'export')
        self.export_button.pack(side='left', padx=(0, 8))
        self.sod_button = ToolbarButton(actions, 'Pobierz z SOD', self.request_sod, 'download')
        self.sod_button.pack(side='left', padx=(0, 8))
        self.import_button = ToolbarButton(actions, 'Importuj Excel', self.request_import, 'sheet')
        self.import_button.pack(side='left')
        self.error = tk.Label(toolbar, bg=BG, fg='#ff9a9c', font=('Segoe UI', 9), padx=0, anchor='w')
        toolbar.bind('<Configure>', self.fit_search_toolbar, add='+')
        self.toolbar_filters.bind('<Configure>', self.fit_search_toolbar, add='+')
        actions.bind('<Configure>', self.fit_search_toolbar, add='+')
        self.fit_search_toolbar()

        for row, definitions in enumerate(TILE_ROWS):
            strip = tk.Frame(content, bg=BG)
            strip.pack(fill='x', pady=(0, 8 if row == 0 else 18))
            row_tiles = []
            for index, (key, title) in enumerate(definitions):
                strip.columnconfigure(index, weight=1, uniform='metric')
                position = row, index
                description = TILE_DESCRIPTIONS.get(key, f'Zlicza rekordy ze statusem „{title}”.')
                tile = EquipmentTile(strip, key, title, description, row == 1, lambda _, pos=position: self.select_tile(pos))
                tile.grid(row=0, column=index, sticky='ew', padx=(0, 8 if index < len(definitions) - 1 else 0))
                self.tiles[position] = tile
                row_tiles.append(tile)
            strip.bind('<Configure>', lambda event, tiles=row_tiles: self.fit_tile_row(event.width, tiles))

        self.build_details(content)

    def show_database_icon(self, *_):
        self.file_label.configure(image=self.database_icon if self.file_state.get().startswith('Wczytano ') else '')

    @staticmethod
    def fit_tile_row(width, tiles):
        available = width // len(tiles) - 8
        if available < 40:
            return
        for tile in tiles:
            tile.compact = available < 120
        height = max(96, *(tile.fit_text(available, tile.winfo_height()) for tile in tiles))
        for tile in tiles:
            if int(tile.cget('height')) != height:
                tile.configure(height=height)

    def build_details(self, parent):
        detail = tk.Frame(parent, bg=HEADER, highlightthickness=1, highlightbackground=BORDER)
        detail.pack(fill='both', expand=True)

        style = ttk.Style(self)
        style.configure('Equipment.Treeview', background=HEADER, fieldbackground=HEADER, foreground=TEXT,
                        rowheight=38, borderwidth=0, lightcolor=HEADER, darkcolor=HEADER, bordercolor=HEADER)
        style.map('Equipment.Treeview', background=[('selected', SELECTED_ROW)], foreground=[('selected', TEXT)])
        heading_font = ('Segoe UI', -12, 'bold')
        heading_padding = 6
        style.configure('Equipment.Treeview.Heading', background='#292d35', foreground='#bec8d7',
                        padding=(heading_padding, 8), font=heading_font, relief='flat',
                        bordercolor='#292d35', lightcolor='#292d35', darkcolor='#292d35')
        table_frame = tk.Frame(detail, bg=HEADER)
        table_frame.pack(fill='both', expand=True)
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)
        self.table = ttk.Treeview(table_frame, columns=tuple(TABLE_COLUMNS), displaycolumns=self.visible_columns,
                                  show='headings', style='Equipment.Treeview', selectmode='browse')
        self.heading_icons = heading_images(self.table)
        measure = Font(self, font=heading_font).measure
        for key, column in TABLE_COLUMNS.items():
            width = measure(column.title) + self.heading_icons[None, False].width() + 2 * heading_padding + 4
            if column.kind == 'status':
                row_font = Font(self, font=style.lookup('Equipment.Treeview', 'font') or 'TkDefaultFont')
                width = max(width, max(map(row_font.measure, STATUS_GROUPS)) + 36)
            if key == 'category':
                width += 20
            if column.kind == 'comment':
                width = max(width, 152)
            self.table.heading(key, text=column.title, anchor='w', image=self.heading_icons[None, False],
                               command=lambda field=key: self.open_column_menu(field))
            self.table.column(key, width=width, minwidth=width, anchor='w')
        self.heading_tooltip = TreeHeadingTooltip(self.table, {key: column.description for key, column in TABLE_COLUMNS.items()
                                                             if column.description})
        self.cell_outline = TreeCellOutline(self.table, EQUIPMENT_ACCENT)
        self.cell_styles = EquipmentCellStyles(self.table, self.cell_outline)
        self.table.bind('<B1-Motion>', self.cell_styles.refresh, add='+')
        self.heading_drag = TreeColumnDrag(self.table, self.open_column_menu, self.reorder_column,
                                          before_press=self.heading_tooltip.hide, after_resize=self.show_cell_outline,
                                          accent=EQUIPMENT_ACCENT)
        self.table.bind('<Shift-F10>', self.open_keyboard_menu)
        self.table.bind('<KeyPress-Menu>', self.open_keyboard_menu)
        self.table.bind('<F2>', lambda _: self.edit_comment(self.table.focus()))
        self.table.bind('<ButtonPress-1>', self.select_table_cell, add='+')
        self.table.bind('<ButtonPress-3>', self.open_cell_menu)
        self.table.bind('<Double-1>', self.double_click_comment)
        self.table.bind('<<Copy>>', lambda _: self.copy_cell(self.table.focus(), self.cell_column))
        self.table.bind('<<TreeviewSelect>>', self.show_cell_outline, add='+')
        self.table.bind('<Configure>', self.show_cell_outline, add='+')
        vertical = ttk.Scrollbar(table_frame, orient='vertical', command=self.table.yview)
        horizontal = ttk.Scrollbar(table_frame, orient='horizontal', command=self.table.xview)
        self.table.configure(yscrollcommand=lambda first, last: self.sync_table_scroll(vertical, first, last),
                             xscrollcommand=lambda first, last: self.sync_table_scroll(horizontal, first, last))
        vertical.grid(row=0, column=1, sticky='ns')
        horizontal.grid(row=1, column=0, sticky='ew')
        self.table.grid(row=0, column=0, sticky='nsew')
        self.empty = tk.Label(table_frame, bg=HEADER, fg=MUTED, font=('Segoe UI', 9), padx=8, pady=6)

        self.pager = tk.Frame(detail, bg=HEADER)
        self.previous = RoundedButton(self.pager, 'Poprzednia', lambda: self.move_page(-1), background=HEADER, compact=True)
        self.previous.pack(side='left')
        self.page_range = tk.Label(self.pager, bg=HEADER, fg=MUTED, font=('Segoe UI', 9), padx=8)
        self.page_range.pack(side='left')
        self.next = RoundedButton(self.pager, 'Następna', lambda: self.move_page(1), background=HEADER, compact=True)
        self.next.pack(side='left')
        rounded_edges(detail, '#292d35', HEADER, BORDER)

    def sync_table_scroll(self, scrollbar, first, last):
        update_grid_scrollbar(scrollbar, first, last)
        self.show_cell_outline()

    def show_cell_outline(self, _event=None):
        self.cell_styles.refresh()
        item = self.table.focus()
        if self.cell_column in self.visible_columns and item in self.table.selection():
            self.cell_outline.show(item, self.cell_column)
        else:
            self.cell_outline.show(None, None)

    def point_cell(self, event):
        if self.table.identify_region(event.x, event.y) == 'cell':
            return self.table.identify_row(event.y), column_at(self.table, event.x)
        return '', None

    def select_cell(self, item, column):
        self.cell_column = column
        self.table.focus(item)
        self.table.selection_set(item)
        self.table.focus_set()
        self.show_cell_outline()

    def select_table_cell(self, event):
        item, column = self.point_cell(event)
        if item and column:
            self.select_cell(item, column)
            return 'break'

    def open_cell_menu(self, event):
        item, column = self.point_cell(event)
        if not item or not column:
            return
        self.heading_tooltip.hide()
        self.select_cell(item, column)
        menu = equipment_menu(self.table)
        enabled = bool(self.copy_value(item, column))
        menu.add_command('Kopiuj', lambda: self.copy_cell(item, column), enabled=enabled)
        menu.copy_icon = small_icon(menu, 'copy', EQUIPMENT_ACCENT if enabled else MUTED, 18)
        menu.rows[0][0].configure(image=menu.copy_icon, compound='left', padx=12, pady=7,
                                  font=('Segoe UI', -12, 'bold'))
        if enabled:
            menu.select(0)
        menu.show(event.x_root, event.y_root)
        return 'break'

    def copy_value(self, item, column):
        if item and column in self.visible_columns and self.table.exists(item):
            record = self.visible_rows[self.page * PAGE_SIZE + self.table.index(item)]
            return cell_text(record, column, self.comments)
        return ''

    def copy_cell(self, item, column):
        value = self.copy_value(item, column)
        if not value:
            return 'break'
        start = monotonic()
        log = LoginDiagnostics(source='equipment')
        facts = {'equipment_table_action': 'copy_cell', 'equipment_column_kind': TABLE_COLUMNS[column].kind}
        log.record('equipment_table', outcome='started', **facts)
        try:
            self.clipboard_clear()
            self.clipboard_append(value)
            outcome = 'returned'
        except tk.TclError:
            self.show_error('Nie udało się skopiować wartości do schowka. Spróbuj ponownie.')
            outcome = 'error'
        log.record('equipment_table', outcome=outcome, duration_ms=round((monotonic() - start) * 1000), **facts)
        self.table.focus_set()
        return 'break'

    def open_column_menu(self, key, *, keyboard_position=None):
        self.heading_tooltip.hide()
        self.table.focus_set()
        column = TABLE_COLUMNS[key]
        menu = equipment_menu(self.table)
        labels = {'date': ('Od najstarszych', 'Od najnowszych'), 'number': ('Rosnąco', 'Malejąco')}
        for descending, label in enumerate(labels.get(column.kind, ('Sortuj A–Z', 'Sortuj Z–A'))):
            menu.add_command(label=label, command=lambda reverse=bool(descending): self.sort_table(key, reverse))
        if column.filterable:
            menu.add_command(label='Filtruj', command=lambda: self.open_filter(key))
        elif column.kind == 'comment':
            menu.add_command(label='Edytuj komentarz', command=lambda: self.edit_comment(self.table.focus()))
        menu.add_command(label=CLEAR_SORT_LABEL, command=self.sort_table, enabled=self.table_state.sort_column is not None)
        if keyboard_position is not None:
            def back(_event):
                menu.destroy()
                return self.open_keyboard_menu()
            menu.bind('<Left>', back)
            menu.select(0)
        menu.show(*(keyboard_position if keyboard_position is not None else self.table.winfo_pointerxy()))
        return menu

    def open_keyboard_menu(self, _event=None):
        self.heading_tooltip.hide()
        position = self.table.winfo_rootx() + 8, self.table.winfo_rooty() + 12
        menu = equipment_menu(self.table)
        for key in self.visible_columns:
            menu.add_command(TABLE_COLUMNS[key].title, lambda field=key: self.open_column_menu(field, keyboard_position=position))
        menu.bind('<Right>', lambda _: menu.invoke(menu.selected))
        menu.select(0)
        menu.show(*position)
        return 'break'

    def double_click_comment(self, event):
        if self.table.identify_region(event.x, event.y) == 'heading':
            return self.heading_drag.press(event)
        item, column = self.point_cell(event)
        if item and column:
            self.select_cell(item, column)
            if column == 'comment':
                return self.edit_comment(item)
            return 'break'

    def edit_comment(self, item):
        if self.comment_dialog is not None:
            self.comment_dialog.lift()
        elif self.revision is not None and self.ready_for_edit() and item:
            device = self.visible_rows[self.page * PAGE_SIZE + self.table.index(item)].device
            self.heading_tooltip.hide()
            self.comment_dialog = EquipmentCommentDialog(self, device, self.comments.get(device, ''),
                                                          self.save_comment, self.close_comment)
            self.sync_controls()
        return 'break'

    def close_comment(self):
        if self.comment_dialog is not None and self.import_stage != 'comment':
            self.comment_dialog.destroy()
            self.comment_dialog = None
            self.sync_controls()
            self.table.focus_set()

    def save_comment(self, device, text):
        if self.comment_dialog is not None and self.stop_import is None:
            self.comment_dialog.set_saving(True, 'Zapisywanie…')
            self.start_job('comment', (device, text))

    def open_filter(self, column):
        preference_dialog = self.exclusions_dialog or self.columns_dialog
        if preference_dialog is not None:
            preference_dialog.lift()
            return
        if self.filter_dialog is not None:
            self.filter_dialog.lift()
            return
        spec = TABLE_COLUMNS[column]
        if not spec.filterable:
            return
        title = f'Filtruj · {spec.title}'
        commit = lambda selection: self.apply_filter(column, selection)
        if spec.kind == 'date':
            bounds = self.table_state.date_ranges.get(column, (None, None))
            dialog = DateRangeDialog(self, title, bounds, commit)
        else:
            values = {column_value(record, column) for record in self.group_rows}
            excluded = self.table_state.excluded_categories.get(column, ())
            dialog = CategoryFilterDialog(self, title, values, excluded, commit)
        self.filter_dialog = dialog
        dialog.bind('<Destroy>', self.filter_closed, add='+')

    def filter_closed(self, event):
        if event.widget is self.filter_dialog:
            self.filter_dialog = None

    def open_exclusions(self):
        if not self.ready_for_edit() or self.snapshot is None or self.snapshot.row_count == 0:
            return
        if self.filter_dialog is not None:
            self.filter_dialog.destroy()
        self.heading_tooltip.hide()
        values = {record.category for record in self.snapshot.records()} | self.excluded_categories
        dialog = self.exclusions_dialog = CategoryFilterDialog(
            self, EXCLUSIONS_LABEL, values, self.excluded_categories, self.save_exclusions, mark_excluded=True,
        )
        dialog.bind('<Destroy>', self.preference_dialog_closed, add='+')
        self.sync_controls()

    def open_columns(self):
        if not self.ready_for_edit() or self.snapshot is None:
            return
        if self.filter_dialog is not None:
            self.filter_dialog.destroy()
        self.heading_tooltip.hide()
        dialog = self.columns_dialog = EquipmentColumnsDialog(self, self.visible_columns, self.save_columns)
        dialog.bind('<Destroy>', self.preference_dialog_closed, add='+')
        self.sync_controls()

    def preference_dialog_closed(self, event):
        if event.widget is self.exclusions_dialog:
            self.exclusions_dialog = None
        elif event.widget is self.columns_dialog:
            self.columns_dialog = None
        else:
            return
        if self.columns_button.winfo_exists():
            self.sync_controls()
            self.table.focus_set()

    def save_columns(self, columns, reset_order):
        if self.columns_dialog is None or self.stop_import is not None:
            return
        order = tuple(TABLE_COLUMNS) if reset_order else self.column_order
        selected = tuple(key for key in order if key in columns)
        if selected == self.visible_columns and order == self.column_order:
            self.columns_dialog.destroy()
            return
        self.columns_dialog.set_saving(True)
        self.start_job('columns', (selected, order, 'select_columns'))

    def reorder_column(self, source, target):
        if self.snapshot is None or not self.ready_for_edit():
            return
        order = move_visible_column(self.column_order, self.visible_columns, source, target)
        if order != self.column_order:
            self.error.grid_remove()
            self.start_job('columns', (self.visible_columns, order, 'reorder_columns'))

    def set_column_layout(self, columns, order):
        self.heading_drag.cancel()
        self.column_order = tuple(dict.fromkeys(key for key in (*order, *TABLE_COLUMNS) if key in TABLE_COLUMNS))
        self.visible_columns = tuple(key for key in self.column_order if key in columns) or DEFAULT_COLUMNS
        if self.cell_column not in self.visible_columns:
            self.cell_column = None
        self.table.configure(displaycolumns=self.visible_columns)
        self.show_cell_outline()

    def save_exclusions(self, selection):
        if self.exclusions_dialog is None or self.stop_import is not None:
            return
        if selection == self.excluded_categories:
            self.exclusions_dialog.destroy()
            return
        self.exclusions_dialog.set_saving(True)
        self.start_job('exclusions', selection)

    def sort_table(self, column=None, descending=False):
        affected_column = column if column is not None else self.table_state.sort_column
        if affected_column is None:
            return
        self.table_state.sort_column = column
        self.table_state.descending = descending
        action = 'clear_sort' if column is None else 'sort_descending' if descending else 'sort_ascending'
        self.apply_table_change(affected_column, action)

    def apply_filter(self, column, selection):
        self.table_state.set_filter(column, selection)
        self.apply_table_change(column, 'clear_filter' if selection is None else 'apply_filter')

    def fit_search_toolbar(self, _event=None):
        needed = (self.toolbar_filters.winfo_reqwidth() + self.toolbar_actions.winfo_reqwidth()
                  + self.search_entry.winfo_reqwidth() + 10)
        wrap = self.toolbar.winfo_width() < needed
        if wrap == self.toolbar_wrapped:
            return
        self.toolbar_wrapped = wrap
        self.toolbar_filters.grid(row=0, column=0, columnspan=3 if wrap else 1, sticky='w')
        self.search_frame.grid(row=int(wrap), column=0 if wrap else 1, columnspan=2 if wrap else 1,
                               sticky='ew', padx=(0 if wrap else 10, 0), pady=(6 if wrap else 0, 0))
        self.toolbar_actions.grid(row=int(wrap), column=2, sticky='e', pady=(6 if wrap else 0, 0))

    def show_search_hint(self, event=None):
        focused = self.search_entry.instate(['focus']) if event is None else event.type != tk.EventType.FocusOut
        show_hint = not focused and not self.search_query.get()
        variable = self.search_hint if show_hint else self.search_query
        if str(self.search_entry.cget('textvariable')) != str(variable):
            self.search_entry.configure(textvariable=variable)
            self.search_entry.state(['alternate' if show_hint else '!alternate'])

    def clear_search(self, _event=None):
        if self.search_query.get():
            self.search_query.set('')
        return 'break'

    def cancel_search(self):
        if self.search_timer is not None:
            self.after_cancel(self.search_timer)
            self.search_timer = None

    def schedule_search(self, *_):
        self.show_search_hint()
        self.cancel_search()
        self.search_timer = self.after(SEARCH_DELAY_MS, self.apply_search)

    def apply_search(self):
        self.search_timer = None
        self.render_table(search_changed=True)

    def apply_table_change(self, column, action):
        start = monotonic()
        log = LoginDiagnostics(source='equipment')
        facts = {'equipment_table_action': action, 'equipment_column_kind': TABLE_COLUMNS[column].kind,
                 'total_rows': len(self.group_rows)}
        log.record('equipment_table', outcome='started', **facts)
        self.render_table()
        log.record('equipment_table', outcome='returned', row_count=len(self.visible_rows),
                   duration_ms=round((monotonic() - start) * 1000), **facts)
        self.table.focus_set()

    def request_sod(self):
        if self.import_stage == 'sod_queue':
            self.stop_import.set()
            self.file_state.set('Anulowanie pobierania z SOD…')
            self.sync_controls()
        elif self.ready_for_edit() and self.download_sod is not None:
            self.error.grid_remove()
            self.start_job('sod_queue', self.download_sod, 'Oczekiwanie na sesję dla SOD…')

    def request_import(self, *, show_guide=False):
        if self.stop_import is not None:
            if self.import_stage == 'prepare' and not show_guide:
                self.stop_import.set()
                self.import_button.configure(state='disabled')
                self.file_state.set('Anulowanie importu…')
            return
        if self.import_guide is not None:
            self.import_guide.lift()
            return
        if not self.ready_for_edit():
            return
        if show_guide or not self.repository.skip_guide:
            self.import_guide = ImportGuide(self, self.repository.skip_guide, self.guide_decision)
            self.sync_controls()
            return
        self.choose_import_file()

    def guide_decision(self, skip, log):
        self.import_guide = None
        self.sync_controls()
        if skip is None or not self.ready_for_edit():
            return
        if skip != self.repository.skip_guide:
            self.start_job('guide_preference', skip, log=log)
        else:
            self.choose_import_file(log)

    def choose_import_file(self, log=None):
        path = filedialog.askopenfilename(parent=self, title='Importuj plik Excel', filetypes=[('Excel', '*.xlsx')])
        if path and self.winfo_exists():
            self.start_import(path, log=log)

    def start_import(self, path, *, log=None):
        if not self.ready_for_edit():
            return
        self.error.grid_remove()
        self.start_job('prepare', path, 'Wczytywanie pliku…', log=log)

    def request_export(self):
        if self.snapshot is None or not self.ready_for_edit():
            return
        if self.search_timer is not None:
            self.render_table()
        records = tuple(self.visible_rows)
        log = LoginDiagnostics(source='equipment')
        start = monotonic()
        log.record('equipment_export', equipment_stage='export_dialog', outcome='started', row_count=len(records))
        try:
            path = filedialog.asksaveasfilename(
                parent=self, title='Eksportuj widok', initialfile=f'Sprzet-SOD-{date.today().isoformat()}.xlsx',
                defaultextension='.xlsx', filetypes=[('Excel', '*.xlsx')], confirmoverwrite=True,
            )
        except tk.TclError:
            log.record('equipment_export', equipment_stage='export_dialog', outcome='error',
                       equipment_error='export_access', duration_ms=round((monotonic() - start) * 1000))
            self.show_error('Nie udało się otworzyć okna zapisu pliku.')
            return
        valid = bool(path) and path.lower().endswith('.xlsx')
        outcome = 'confirmed' if valid else 'error' if path else 'cancelled'
        facts = {'equipment_error': 'export_extension'} if path and not valid else {}
        log.record('equipment_export', equipment_stage='export_dialog', outcome=outcome, row_count=len(records),
                   duration_ms=round((monotonic() - start) * 1000), **facts)
        if not path or not self.winfo_exists():
            return
        if not valid:
            self.show_error('Wybierz nazwę pliku z rozszerzeniem .xlsx.')
            return
        if self.ready_for_edit():
            self.error.grid_remove()
            self.start_job('export', (path, records), 'Eksportowanie widoku…', log=log)

    def ready_for_edit(self):
        return (not self.closing and self.stop_import is None and self.prepared_import is None and self.import_guide is None
                and self.comment_dialog is None and self.exclusions_dialog is None and self.columns_dialog is None)

    def sync_controls(self):
        idle = self.ready_for_edit()
        preparing = self.import_stage == 'prepare'
        downloading = self.import_stage == 'sod_queue'
        self.sod_button.text = 'Anuluj' if downloading else 'Pobierz z SOD'
        can_download = self.download_sod is not None and (idle or (downloading and not self.stop_import.is_set()))
        self.sod_button.configure(state='normal' if can_download else 'disabled')
        self.import_button.text = 'Anuluj import' if preparing else 'Importuj Excel'
        self.import_button.configure(state='normal' if idle or (preparing and not self.stop_import.is_set()) else 'disabled')
        self.store.saving_pin = self.import_stage == 'store_pin'
        if self.snapshot is not None and (idle or self.store.saving_pin):
            self.store.configure(state='readonly')
        else:
            self.store.close_popup()
            self.store.configure(state='disabled')
        self.exclusions_button.set_count(len(self.excluded_categories))
        enabled = idle and self.snapshot is not None and self.snapshot.row_count > 0
        self.exclusions_button.configure(state='normal' if enabled else 'disabled')
        self.columns_button.configure(state='normal' if idle and self.snapshot is not None else 'disabled')
        self.export_button.configure(state='normal' if idle and self.snapshot is not None else 'disabled')

    def start_job(self, stage, argument, message=None, *, log=None):
        self.stop_import = Event()
        self.results = SimpleQueue()
        self.import_stage = stage
        if message is not None:
            self.file_state.set(message)
        self.sync_controls()
        log = self.import_log if log is None else log
        self.import_thread = Thread(target=run_equipment_job, args=(stage, self.repository, argument,
                                    self.stop_import, self.results, log),
                                    name='equipment-operation', daemon=True)
        try:
            self.import_thread.start()
        except RuntimeError:
            self.results.put(('error', None, 'unexpected', log))
        self.poll_timer = self.after(50, self.poll_import)

    def poll_import(self):
        self.poll_timer = None
        try:
            outcome, result, error, log = self.results.get_nowait()
        except Empty:
            self.poll_timer = self.after(50, self.poll_import)
            return
        stage = self.import_stage
        if outcome == 'progress':
            if not self.stop_import.is_set():
                self.file_state.set(result)
            self.poll_timer = self.after(50, self.poll_import)
            return
        if self.stop_import.is_set() and stage not in {'write', 'export'}:
            outcome = 'cancelled'
        self.stop_import = self.results = None
        self.import_thread = self.import_stage = None
        if self.closing:
            self.destroy()
            return
        if stage == 'guide_preference':
            self.sync_controls()
            self.choose_import_file(log)
            if outcome == 'error' and self.winfo_exists():
                self.show_error('Nie udało się zapisać ustawienia instrukcji. Poprzedni wybór pozostaje w mocy.')
            return
        if stage in LOCAL_EDITS:
            self.apply_local_edit(stage, outcome, result, error)
            self.sync_controls()
            return
        if stage == 'export':
            if outcome == 'returned':
                self.file_state.set('Wyeksportowano ' + record_count(result))
            elif outcome == 'error':
                self.file_state.set('Eksport nieudany')
                self.show_error(EXPORT_ERRORS[error])
            else:
                self.file_state.set('Eksport anulowany')
            self.sync_controls()
            if log is not None:
                log.record('equipment_export', equipment_stage='apply', outcome=outcome)
            return
        if outcome == 'returned' and isinstance(result, EquipmentPreview):
            self.import_log = log
            self.open_import_preview(result, refreshed=stage == 'write')
            return
        self.import_log = None
        start = monotonic()
        if outcome == 'returned':
            self.adopt_saved(result)
        elif outcome == 'error':
            self.file_state.set('Błąd odczytu bazy sprzętu' if stage == 'restore' else 'Import nieudany')
            statement = IMPORT_ERRORS[error]
            if self.snapshot is not None:
                statement += ' Widoczne są dane z poprzedniego importu.'
            self.show_error(statement)
        else:
            self.file_state.set('Import anulowany')
        self.sync_controls()
        if log is not None:
            log.record('equipment_import', equipment_stage='apply', outcome=outcome,
                       duration_ms=round((monotonic() - start) * 1000))

    def apply_local_edit(self, stage, outcome, result, error):
        if stage == 'location':
            if outcome == 'returned':
                self.preferred_store = result
            else:
                details = IMPORT_ERRORS[error] if error == 'database_busy' else 'Spróbuj wybrać lokalizację ponownie.'
                self.show_error('Nie zapisano wyboru lokalizacji. ' + details)
        elif stage == 'store_pin':
            if outcome == 'returned':
                location = self.selected_store()
                highlight, self.pinned_stores = result
                self.refresh_store_list(location, highlight=highlight)
            else:
                self.store.close_popup(restore_focus=True)
                details = IMPORT_ERRORS[error] if error == 'database_busy' else 'Spróbuj ponownie.'
                self.show_error('Nie zapisano przypięcia lokalizacji. ' + details)
        elif stage == 'exclusions':
            if outcome == 'returned':
                self.excluded_categories = result
                self.exclusions_dialog.destroy()
                self.render()
            else:
                details = IMPORT_ERRORS[error] if error == 'database_busy' else 'Spróbuj ponownie.'
                self.exclusions_dialog.set_saving(False, 'Nie zapisano wykluczonych kategorii. ' + details)
        elif stage == 'columns':
            if outcome == 'returned':
                previous = set(self.visible_columns)
                self.set_column_layout(*result)
                if self.search_query.get().strip() and previous != set(self.visible_columns):
                    self.render_table()
                if self.columns_dialog is not None:
                    self.columns_dialog.destroy()
            else:
                details = IMPORT_ERRORS[error] if error == 'database_busy' else 'Spróbuj ponownie.'
                if self.columns_dialog is not None:
                    self.columns_dialog.set_saving(False, 'Nie zapisano kolumn. ' + details)
                else:
                    self.show_error('Nie zapisano kolejności kolumn. ' + details)
        elif outcome == 'returned':
            device, comment = result
            if comment:
                self.comments[device] = comment
            else:
                self.comments.pop(device, None)
            self.render_table(keep_page=True)
            start = self.page * PAGE_SIZE
            for record, item in zip(self.visible_rows[start:start + PAGE_SIZE], self.table.get_children()):
                if record.device == device:
                    self.table.selection_set(item)
                    self.table.focus(item)
                    self.table.see(item)
                    break
            self.close_comment()
        else:
            details = IMPORT_ERRORS[error] if error in ('database_busy', 'record_missing') else 'Spróbuj ponownie.'
            self.comment_dialog.set_saving(False, 'Nie zapisano komentarza. ' + details)

    def show_error(self, statement):
        self.error.configure(text=statement)
        self.error.grid(row=2, column=0, columnspan=3, sticky='ew', pady=(6, 0))

    def open_import_preview(self, preview, *, refreshed):
        self.prepared_import = preview
        revision = preview.previous.revision if preview.previous is not None else None
        if self.revision != revision:
            self.adopt_saved(preview.previous)
        self.file_state.set('Oczekiwanie na zatwierdzenie importu')
        self.sync_controls()
        self.confirmation_started = monotonic()
        self.import_log.record('equipment_import', equipment_stage='confirmation', outcome='started')
        counts = (f'Aktualny zestaw · {record_count(preview.previous_count)}\n'
                  f'Plik do zaimportowania · {record_count(preview.snapshot.row_count)}\n\n'
                  f'Dodane rekordy · {format_count(preview.added)}\n'
                  f'Usunięte z zestawu · {format_count(preview.removed)}\n'
                  f'Zaktualizowane rekordy · {format_count(preview.updated)}')
        replacement = ('Zatwierdzenie zastąpi cały aktualny zestaw sprzętu.' if preview.snapshot.row_count else
                       'Plik nie zawiera rekordów sprzętu. Zatwierdzenie zapisze pusty zestaw sprzętu.')
        if refreshed:
            replacement = 'Zapisany zestaw zmienił się. Sprawdź przeliczone podsumowanie.\n\n' + replacement
        self.import_confirmation = open_confirmation(self, 'Podsumowanie importu',
                                                     counts + '\n\n' + replacement, self.import_decision,
                                                     confirm_text='Zatwierdź import')

    def import_decision(self, confirmed):
        preview = self.prepared_import
        if preview is None:
            return
        self.prepared_import = self.import_confirmation = None
        self.import_log.record('equipment_import', equipment_stage='confirmation',
                               outcome='confirmed' if confirmed else 'cancelled',
                               duration_ms=round((monotonic() - self.confirmation_started) * 1000))
        if confirmed:
            self.start_job('write', preview, 'Zapisywanie zestawu sprzętu…')
        else:
            self.import_log = None
            self.file_state.set('Import anulowany')
            self.sync_controls()

    def adopt_saved(self, saved):
        self.revision = saved.revision if saved is not None else None
        self.preferred_store = saved.preferred_store if saved is not None else None
        self.pinned_stores = saved.pinned_stores if saved is not None else frozenset()
        self.excluded_categories = saved.excluded_categories if saved is not None else frozenset()
        self.comments = saved.comments if saved is not None else {}
        if saved is not None:
            self.set_column_layout(saved.visible_columns, saved.column_order)
            self.apply_snapshot(saved.snapshot)
        else:
            self.set_column_layout((), ())
            self.snapshot = None
            self.all_store_records = None
            self.store_keys = ()
            self.store.set('')
            self.store.configure(values=(), state='disabled')
            self.file_state.set('Brak zapisanego zestawu')
            self.render()

    def apply_snapshot(self, snapshot):
        previous_store = self.selected_store()
        if self.snapshot is None:
            self.active = DEFAULT_TILE
        self.snapshot = snapshot
        self.all_store_records = None
        selected = (self.preferred_store if self.preferred_store in ('', ALL_STORES)
                    or self.preferred_store in snapshot.stores else previous_store)
        self.refresh_store_list(selected)
        self.sync_controls()
        self.file_state.set('Wczytano ' + record_count(snapshot.row_count))
        self.render()

    def selected_store(self):
        index = self.store.current()
        return self.store_keys[index] if index >= 0 else None

    def refresh_store_list(self, selected, *, highlight=None):
        def display_name(key):
            if key == ALL_STORES:
                return 'Wszystkie'
            return f'{key} (lokalizacja)' if key in ('Puste', 'Wszystkie') else key or 'Puste'

        def order(key):
            pinned = key in self.pinned_stores
            return not pinned, not pinned and key == '', display_name(key).casefold(), key

        keys = sorted(self.snapshot.stores.keys() | {''}, key=order)
        if selected not in keys and selected != ALL_STORES:
            selected = min((key for key in keys if key), key=lambda key: (key.casefold(), key), default='')
        all_index = sum(key in self.pinned_stores for key in keys)
        keys.insert(all_index, ALL_STORES)
        self.store_keys = tuple(keys)
        self.store.configure(values=[display_name(key) for key in self.store_keys])
        self.store.current(self.store_keys.index(selected))
        self.store.set_pins(range(all_index), all_index=all_index,
                            highlight=self.store_keys.index(highlight) if highlight in self.store_keys else None)

    def toggle_store_pin(self, index):
        if self.revision is not None and self.ready_for_edit():
            location = self.store_keys[index]
            self.error.grid_remove()
            self.start_job('store_pin', (location, location not in self.pinned_stores))

    def select_store(self, _event=None):
        self.render()
        index = self.store.current()
        if index >= 0 and self.revision is not None and self.ready_for_edit():
            selection = self.store_keys[index]
            if selection != self.preferred_store:
                self.error.grid_remove()
                self.start_job('location', selection)

    def select_tile(self, position):
        self.tiles[position].focus_set()
        self.active = position
        self.render()
        return 'break'

    def apply_type_filters(self):
        start = monotonic()
        log = LoginDiagnostics(source='equipment')
        facts = {'equipment_include_devices': self.devices_button.active,
                 'equipment_include_phones': self.phones_button.active}
        log.record('equipment_type_filter', outcome='started', **facts)
        self.render()
        log.record('equipment_type_filter', outcome='returned', total_rows=len(self.group_rows), row_count=len(self.visible_rows),
                   duration_ms=round((monotonic() - start) * 1000), **facts)

    def render(self, _event=None):
        if self.filter_dialog is not None:
            self.filter_dialog.destroy()
        self.as_of = date.today()
        location = self.selected_store()
        if location == ALL_STORES:
            if self.all_store_records is None:
                self.all_store_records = StoreRecords(self.snapshot.records())
            records = self.all_store_records
        else:
            records = self.snapshot.stores.get(location) if self.snapshot is not None else None
        groups = {}
        if records is not None:
            groups = records.groups(self.as_of, devices=self.devices_button.active, phones=self.phones_button.active,
                                    excluded_categories=self.excluded_categories)
        for position, tile in self.tiles.items():
            key, _ = TILE_ROWS[position[0]][position[1]]
            tile.show(len(groups.get(key, ())) if self.snapshot is not None else None, self.active == position)
        key, _ = TILE_ROWS[self.active[0]][self.active[1]]
        self.group_rows = groups.get(key, ())
        self.render_table()

    def render_table(self, *, keep_page=False, search_changed=False):
        query = self.search_query.get().strip()
        search_changed = search_changed or self.search_timer is not None
        self.cancel_search()
        log = None
        if search_changed:
            log = LoginDiagnostics(source='equipment')
            start = monotonic()
            facts = {'equipment_table_action': 'apply_search' if query else 'clear_search',
                     'total_rows': len(self.group_rows), 'equipment_visible_column_count': len(self.visible_columns)}
            log.record('equipment_table', outcome='started', **facts)
        state = self.table_state
        self.visible_rows = state.select(self.group_rows, comments=self.comments, query=query,
                                         columns=self.visible_columns)
        self.page = min(self.page, max(0, (len(self.visible_rows) - 1) // PAGE_SIZE)) if keep_page else 0
        filtered = bool(query)
        for column in TABLE_COLUMNS:
            active = state.has_filter(column)
            filtered |= active
            direction = None
            if state.sort_column == column:
                direction = 'descending' if state.descending else 'ascending'
            self.table.heading(column, image=self.heading_icons[direction, active])
        total = len(self.group_rows)
        suffix = 'rekordu' if total == 1 else 'rekordów'
        title = TILE_ROWS[self.active[0]][self.active[1]][1]
        summary = f'{title} · {format_count(total)}' if self.snapshot is not None else ''
        self.filter_status.set(f'Po filtrach: {format_count(len(self.visible_rows))} z {format_count(total)} {suffix}'
                               if filtered and self.snapshot is not None else summary)
        self.render_page()
        if log is not None:
            log.record('equipment_table', outcome='returned', row_count=len(self.visible_rows),
                       duration_ms=round((monotonic() - start) * 1000), **facts)

    def render_page(self):
        start = self.page * PAGE_SIZE
        page_rows = self.visible_rows[start:start + PAGE_SIZE]
        selected_item = self.table.focus() if self.cell_column is not None else ''
        children = self.table.get_children()
        if children:
            self.table.delete(*children)
        for record in page_rows:
            values = [cell_text(record, column, self.comments, single_line=True) or '—' for column in TABLE_COLUMNS]
            self.table.insert('', 'end', iid=f'device:{record.device}', values=values)
        self.table.yview_moveto(0)
        if selected_item and self.table.exists(selected_item):
            self.table.focus(selected_item)
            self.table.selection_set(selected_item)
            self.table.see(selected_item)
        else:
            self.cell_column = None
        self.show_cell_outline()
        if self.visible_rows:
            self.empty.place_forget()
        else:
            if self.group_rows and self.search_query.get().strip():
                text = 'Brak wyników wyszukiwania w tej tabeli.'
            elif self.group_rows:
                text = 'Brak rekordów pasujących do filtrów kolumn.'
            elif self.snapshot is not None and not (self.devices_button.active or self.phones_button.active):
                text = 'Włącz Urządzenia lub Telefony, aby wyświetlić rekordy.'
            elif self.snapshot is not None:
                text = 'Brak rekordów dla wybranego sklepu i kafelka.'
            else:
                text = 'Zaimportuj plik Excel, aby zobaczyć sprzęt.'
            self.empty.configure(text=text)
            self.empty.place(relx=.5, rely=.57, anchor='center')
        if len(self.visible_rows) > PAGE_SIZE:
            self.pager.pack(side='bottom', before=self.table.master, padx=12, pady=6)
            self.page_range.configure(text=f'{start + 1}–{start + len(page_rows)} z {len(self.visible_rows)}')
            self.previous.configure(state='normal' if self.page else 'disabled')
            self.next.configure(state='normal' if start + PAGE_SIZE < len(self.visible_rows) else 'disabled')
        else:
            self.pager.pack_forget()

    def move_page(self, change):
        self.page += change
        self.render_page()

    def refresh_calendar(self):
        if self.as_of != date.today():
            self.render()
        self.calendar_timer = self.after(60_000, self.refresh_calendar)

    def request_close(self):
        if self.stop_import is not None:
            self.closing = True
            if self.import_stage not in LOCAL_EDITS:
                self.stop_import.set()
            self.withdraw()
        else:
            self.destroy()

    def destroy(self):
        self.cell_styles.cancel()
        self.file_state.trace_remove('write', self.file_trace)
        self.cancel_search()
        self.search_query.trace_remove('write', self.search_trace)
        if self.prepared_import is not None:
            self.import_decision(False)
        if self.stop_import is not None and self.import_stage not in LOCAL_EDITS:
            self.stop_import.set()
        for timer in (self.poll_timer, self.calendar_timer):
            if timer is not None:
                self.after_cancel(timer)
        super().destroy()
