"""Local filter dialogs for the equipment table."""
from calendar import Calendar
from datetime import date
import tkinter as tk
from tkinter import ttk

from neto_incident_monitor.equipment_data import DEFAULT_EXCLUDED_CATEGORIES
from neto_incident_monitor.equipment_table import DEFAULT_COLUMNS, TABLE_COLUMNS, date_text
from neto_incident_monitor.theme import BG, SURFACE, TEXT
from neto_incident_monitor.widgets import RoundedButton, checkbox_images, update_grid_scrollbar


MONTHS = ('Styczeń', 'Luty', 'Marzec', 'Kwiecień', 'Maj', 'Czerwiec',
          'Lipiec', 'Sierpień', 'Wrzesień', 'Październik', 'Listopad', 'Grudzień')
WEEKDAYS = ('Pn', 'Wt', 'Śr', 'Cz', 'Pt', 'So', 'Nd')


class EquipmentFilterDialog(tk.Toplevel):
    def __init__(self, parent, title, commit):
        super().__init__(parent, bg=BG)
        self.withdraw()
        self.title(title)
        self.transient(parent)
        self.saving = False
        self.bind('<Escape>', lambda _: self.cancel())
        self.protocol('WM_DELETE_WINDOW', self.cancel)
        self.commit = commit
        self.body = ttk.Frame(self, padding=12)
        self.body.pack(fill='both', expand=True)

    def open(self, focus, *, resizable, show_clear=True):
        self.actions = ttk.Frame(self, padding=(12, 0, 12, 12))
        self.actions.pack(fill='x')
        if show_clear:
            RoundedButton(self.actions, 'Wyczyść filtr', lambda: self.finish(None), compact=True, background=BG).pack(side='left')
        self.apply_button = RoundedButton(self.actions, 'Zastosuj', self.apply, primary=True, compact=True, background=BG)
        self.apply_button.pack(side='right')
        self.cancel_button = RoundedButton(self.actions, 'Anuluj', self.cancel, compact=True, background=BG)
        self.cancel_button.pack(side='right', padx=8)
        self.update_idletasks()
        width, height = self.winfo_reqwidth(), self.winfo_reqheight()
        x = self.master.winfo_rootx() + (self.master.winfo_width() - width) // 2
        y = self.master.winfo_rooty() + (self.master.winfo_height() - height) // 2
        self.minsize(width, height)
        self.resizable(resizable, resizable)
        self.geometry(f'+{max(0, x)}+{max(0, y)}')
        self.deiconify()
        focus.focus_set()

    def finish(self, selection):
        self.destroy()
        self.commit(selection)

    def cancel(self):
        if not self.saving:
            self.destroy()

    def set_saving(self, saving):
        self.saving = saving
        state = 'disabled' if saving else 'normal'
        self.apply_button.configure(state=state)
        self.cancel_button.configure(state=state)
        return state


class EquipmentColumnsDialog(EquipmentFilterDialog):
    def __init__(self, parent, visible, commit):
        super().__init__(parent, 'Kolumny tabeli', commit)
        self.choices = {}
        self.checkboxes = []
        self.reset_order = False
        for index, (key, column) in enumerate(TABLE_COLUMNS.items()):
            variable = tk.BooleanVar(self, value=key in visible)
            self.choices[key] = variable
            checkbox = ttk.Checkbutton(self.body, text=column.title, variable=variable, style='App.TCheckbutton')
            checkbox.grid(row=index // 2, column=index % 2, sticky='w', padx=(0, 14), pady=4)
            self.checkboxes.append(checkbox)
        self.message = ttk.Label(self.body, foreground='#ff9a9c', wraplength=410)
        self.message.grid(row=(len(self.choices) + 1) // 2, column=0, columnspan=2, sticky='w')
        self.open(self.checkboxes[0], resizable=False, show_clear=False)
        self.defaults_button = RoundedButton(self.actions, 'Przywróć domyślne', self.restore_defaults,
                                            compact=True, background=BG)
        self.defaults_button.pack(side='left')

    def restore_defaults(self):
        self.reset_order = True
        for key, choice in self.choices.items():
            choice.set(key in DEFAULT_COLUMNS)
        self.message.configure(text='')

    def apply(self):
        selected = tuple(key for key, choice in self.choices.items() if choice.get())
        if selected:
            self.commit(selected, self.reset_order)
        else:
            self.message.configure(text='Wybierz co najmniej jedną kolumnę.')

    def set_saving(self, saving, message=''):
        state = super().set_saving(saving)
        for checkbox in self.checkboxes:
            checkbox.configure(state=state)
        self.defaults_button.configure(state=state)
        self.message.configure(text='Zapisywanie…' if saving else message)


class CategoryFilterDialog(EquipmentFilterDialog):
    def __init__(self, parent, title, values, excluded, commit, *, mark_excluded=False):
        super().__init__(parent, title, commit)
        self.mark_excluded = mark_excluded
        if mark_excluded:
            values = set(values) | DEFAULT_EXCLUDED_CATEGORIES
        blank = 'Brak kategorii' if mark_excluded else 'Brak wartości'
        self.values = tuple(sorted(values, key=lambda value: (not value and not mark_excluded,
                                                              (value or blank).casefold(), value)))
        self.category_labels = tuple(value or blank for value in self.values)
        self.excluded = set(excluded)
        self.icons = checkbox_images(self, background=None)
        self.body.columnconfigure(0, weight=1)
        list_row = 2 if mark_excluded else 0
        self.body.rowconfigure(list_row, weight=1)
        style = ttk.Style(self)
        style.configure('EquipmentFilter.Treeview', rowheight=26, background=SURFACE, fieldbackground=SURFACE,
                        foreground=TEXT)
        self.list = self.make_list(list_row, 0, checked=False)
        if mark_excluded:
            self.body.columnconfigure(2, weight=1)
            self.excluded_list = self.make_list(list_row, 2, checked=True)
            ttk.Label(self.body, text='Dostępne kategorie').grid(row=1, column=0, sticky='w', pady=(0, 6))
            ttk.Label(self.body, text='Wykluczone kategorie').grid(row=1, column=2, sticky='w', padx=(12, 0), pady=(0, 6))
            search_bar = ttk.Frame(self.body)
            search_bar.grid(row=0, column=0, columnspan=4, sticky='ew', pady=(0, 12))
            ttk.Label(search_bar, text='Szukaj w dostępnych').pack(side='left', padx=(0, 8))
            self.search = tk.StringVar(self)
            self.search_entry = ttk.Entry(search_bar, textvariable=self.search)
            self.search_entry.pack(side='left', fill='x', expand=True)
            self.no_matches = ttk.Label(self.list, style='Muted.TLabel')
            self.no_exclusions = ttk.Label(self.excluded_list, text='Brak wykluczeń', style='Muted.TLabel')
            trace = self.search.trace_add('write', lambda *_: self.filter_categories(reset=True))
            self.search_entry.bind('<Destroy>', lambda _: self.search.trace_remove('write', trace), add='+')
            self.filter_categories()
        else:
            actions = ttk.Frame(self.body)
            actions.grid(row=1, column=0, columnspan=2, sticky='w', pady=(8, 0))
            RoundedButton(actions, 'Zaznacz wszystkie', lambda: self.select_all(True), compact=True, background=BG).pack(side='left')
            RoundedButton(actions, 'Odznacz wszystkie', lambda: self.select_all(False), compact=True, background=BG).pack(side='left', padx=8)
        self.open(self.search_entry if mark_excluded else self.list, resizable=True, show_clear=not mark_excluded)
        if mark_excluded:
            self.defaults_button = RoundedButton(self.actions, 'Przywróć domyślne', self.restore_defaults,
                                                 compact=True, background=BG)
            self.defaults_button.pack(side='left', padx=(0, 12))
            self.selection_count = ttk.Label(self.actions, style='Muted.TLabel')
            self.selection_count.pack(side='left')
            self.message = ttk.Label(self.body, foreground='#ff9a9c', wraplength=390)
            self.update_selection_count()

    def make_list(self, row, column, *, checked):
        tree = ttk.Treeview(self.body, show='tree', selectmode='browse', height=10, style='EquipmentFilter.Treeview')
        tree.column('#0', width=300 if self.mark_excluded else 420, minwidth=250 if self.mark_excluded else 310)
        tree.grid(row=row, column=column, sticky='nsew', padx=(12 if column else 0, 0))
        bar = ttk.Scrollbar(self.body, orient='vertical', command=tree.yview)
        bar.grid(row=row, column=column + 1, sticky='ns')
        tree.configure(yscrollcommand=lambda first, last: update_grid_scrollbar(bar, first, last))
        for index, value in enumerate(self.values):
            selected = checked if self.mark_excluded else value not in self.excluded
            tree.insert('', 'end', iid=str(index), text=self.category_labels[index], image=self.icons[selected])
        if not self.mark_excluded:
            if self.values:
                tree.focus('0')
                tree.selection_set('0')
            else:
                ttk.Label(tree, text='Brak wartości w wybranym sklepie i kafelku.').place(relx=.5, rely=.5, anchor='center')
        tree.bind('<ButtonRelease-1>', lambda event: self.toggle(tree.identify_row(event.y)))
        tree.bind('<space>', lambda _: self.toggle(tree.focus()))
        return tree

    @staticmethod
    def show_categories(tree, items, empty_label, *, reset=False):
        focused = tree.focus()
        previous = tree.get_children()
        index = previous.index(focused) if focused in previous else 0
        tree.set_children('', *items)
        if items:
            empty_label.place_forget()
            target = items[0] if reset else items[min(index, len(items) - 1)]
            if not reset and focused in items:
                target = focused
            tree.focus(target)
            tree.selection_set(target)
            if reset or focused not in items:
                tree.see(target)
        else:
            tree.focus('')
            tree.selection_remove(tree.selection())
            empty_label.place(relx=.5, rely=.5, anchor='center')

    def filter_categories(self, *, reset=False):
        query = self.search.get().strip().casefold()
        available = [str(i) for i, value in enumerate(self.values)
                     if value not in self.excluded and query in self.category_labels[i].casefold()]
        self.no_matches.configure(text='Nie znaleziono pasujących kategorii.' if query else 'Brak dostępnych kategorii')
        self.show_categories(self.list, available, self.no_matches, reset=reset)
        selected = [str(i) for i, value in enumerate(self.values) if value in self.excluded]
        self.show_categories(self.excluded_list, selected, self.no_exclusions)

    def restore_defaults(self):
        self.excluded = set(DEFAULT_EXCLUDED_CATEGORIES)
        self.search.set('')
        self.update_selection_count()

    def toggle(self, item):
        if item and not self.saving:
            value = self.values[int(item)]
            self.excluded.symmetric_difference_update((value,))
            if self.mark_excluded:
                self.filter_categories()
                self.update_selection_count()
            else:
                self.list.item(item, image=self.icons[value not in self.excluded])
        return 'break'

    def update_selection_count(self):
        self.selection_count.configure(text='Zapisywanie…' if self.saving else f'Zaznaczono {len(self.excluded)}')

    def set_saving(self, saving, message=''):
        state = super().set_saving(saving)
        self.search_entry.configure(state=state)
        self.defaults_button.configure(state=state)
        self.update_selection_count()
        if message:
            self.message.configure(text=message)
            self.message.grid(row=3, column=0, columnspan=4, sticky='w', pady=(6, 0))
        else:
            self.message.grid_remove()
        if not saving:
            self.list.focus_set()

    def select_all(self, selected):
        if selected:
            self.excluded.difference_update(self.values)
        else:
            self.excluded.update(self.values)
        for item in self.list.get_children():
            self.list.item(item, image=self.icons[selected])

    def apply(self):
        selection = frozenset(self.excluded)
        if self.mark_excluded:
            if not self.saving:
                self.commit(selection)
        else:
            self.finish(selection or None)


class MonthPicker(ttk.Frame):
    def __init__(self, parent, initial, choose):
        super().__init__(parent)
        self.choose = choose
        self.month = initial.replace(day=1)
        self.selected = None
        self.year = tk.StringVar(self, value=str(initial.year))
        self.previous = ttk.Button(self, text='‹', width=3, command=lambda: self.shift(-1))
        self.previous.grid(row=0, column=0, pady=(0, 6))
        self.month_input = ttk.Combobox(self, values=MONTHS, width=12, state='readonly')
        self.month_input.grid(row=0, column=1, columnspan=3, pady=(0, 6))
        self.month_input.bind('<<ComboboxSelected>>', self.read_header)
        self.year_input = ttk.Spinbox(self, from_=1, to=9999, width=5, textvariable=self.year,
                                      command=self.read_header, style='Equipment.TSpinbox')
        self.year_input.grid(row=0, column=4, columnspan=2, pady=(0, 6))
        self.year_input.bind('<Return>', self.read_header)
        self.year_input.bind('<FocusOut>', self.read_header)
        self.next = ttk.Button(self, text='›', width=3, command=lambda: self.shift(1))
        self.next.grid(row=0, column=6, pady=(0, 6))
        for index, text in enumerate(WEEKDAYS):
            ttk.Label(self, text=text, anchor='center').grid(row=1, column=index, sticky='ew')
        self.days = []
        for index in range(42):
            button = ttk.Button(self, width=4)
            row = index // 7 + 2
            button.grid(row=row, column=index % 7, sticky='ew', padx=1, pady=1)
            self.rowconfigure(row, minsize=button.winfo_reqheight() + 2)
            self.days.append(button)
        self.render()

    def shift(self, amount):
        index = (self.month.year - 1) * 12 + self.month.month - 1 + amount
        year, month = divmod(index, 12)
        if 0 <= year < 9999:
            self.month = date(year + 1, month + 1, 1)
            self.render()

    def read_header(self, _event=None):
        try:
            self.month = date(int(self.year.get()), self.month_input.current() + 1, 1)
        except ValueError:
            pass
        self.render()

    def show_selection(self, selected):
        self.selected = selected
        if selected is not None:
            self.month = selected.replace(day=1)
        self.render()

    def render(self):
        self.month_input.current(self.month.month - 1)
        self.year.set(str(self.month.year))
        self.previous.configure(state='disabled' if self.month == date.min else 'normal')
        self.next.configure(state='disabled' if self.month == date(9999, 12, 1) else 'normal')
        days = [day for week in Calendar().monthdayscalendar(self.month.year, self.month.month) for day in week]
        days.extend([0] * (len(self.days) - len(days)))
        for button, day in zip(self.days, days):
            chosen = self.month.replace(day=day) if day else None
            if chosen is None:
                button.grid_remove()
            else:
                button.configure(text=str(day), command=lambda value=chosen: self.choose(value))
                button.state(('pressed',) if chosen == self.selected else ('!pressed',))
                button.grid()


class DateRangeDialog(EquipmentFilterDialog):
    def __init__(self, parent, title, bounds, commit):
        super().__init__(parent, title, commit)
        self.bounds = list(bounds)
        self.boundary = tk.IntVar(self, value=0)
        self.date_labels = []
        for index, label in enumerate(('Od', 'Do')):
            ttk.Radiobutton(self.body, text=label, variable=self.boundary, value=index, style='Equipment.TRadiobutton',
                            command=self.update_selection).grid(row=index, column=0, sticky='w', pady=3)
            date_label = ttk.Button(self.body, width=14, command=lambda side=index: self.focus_boundary(side))
            date_label.grid(row=index, column=1, sticky='w', padx=8)
            self.date_labels.append(date_label)
            ttk.Button(self.body, text='Wyczyść', command=lambda side=index: self.set_bound(side, None)).grid(
                row=index, column=2, sticky='e')

        self.calendar = MonthPicker(self.body, bounds[0] or bounds[1] or date.today(), self.pick)
        self.calendar.grid(row=2, column=0, columnspan=3, pady=(10, 2))
        self.error = ttk.Label(self.body, foreground='#ff9a9c')
        self.error.grid(row=3, column=0, columnspan=3, sticky='w', pady=(6, 0))
        self.update_selection()
        self.open(self.date_labels[0], resizable=False)

    def focus_boundary(self, index):
        self.boundary.set(index)
        self.update_selection()
        self.calendar.month_input.focus_set()

    def update_selection(self):
        for button, value in zip(self.date_labels, self.bounds):
            button.configure(text=date_text(value) if value is not None else 'Wybierz datę…')
        self.calendar.show_selection(self.bounds[self.boundary.get()])

    def set_bound(self, index, value):
        self.bounds[index] = value
        self.error.configure(text='')
        self.update_selection()

    def pick(self, value):
        index = self.boundary.get()
        if index == 0:
            self.boundary.set(1)
        self.set_bound(index, value)
        if index == 0:
            self.date_labels[1].focus_set()

    def apply(self):
        start, end = self.bounds
        if start is not None and end is not None and start > end:
            self.error.configure(text='Data „Od” musi być wcześniejsza lub równa dacie „Do”.')
            return
        self.finish((start, end) if start is not None or end is not None else None)
