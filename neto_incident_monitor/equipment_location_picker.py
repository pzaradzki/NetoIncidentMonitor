"""The equipment location dropdown with pinnable locations."""
from math import cos, sin, tau
import sys
import tkinter as tk
from tkinter import ttk
from tkinter.font import Font

from PIL import Image, ImageDraw, ImageTk

from neto_incident_monitor.equipment_controls import FIELD, LINE, POPUP_SELECTION, rounded_edges
from neto_incident_monitor.theme import TEXT
from neto_incident_monitor.widgets import update_grid_scrollbar
from neto_incident_monitor.window_style import move_popup


def pin_icon(master, size, pinned):
    scale = 4
    width = size + 12
    image = Image.new('RGBA', (width * scale, size * scale))
    center_x, center_y = width * scale / 2, size * scale / 2
    points = []
    for index in range(10):
        angle = (index / 10 - .25) * tau
        radius = size * scale * (.45 if index % 2 == 0 else .22)
        points.append((round(center_x + radius * cos(angle)), round(center_y + radius * sin(angle))))
    ImageDraw.Draw(image).polygon(points, fill='#ffd06a' if pinned else None,
                                  outline='#f5b64a' if pinned else '#a7b3c4', width=scale)
    return ImageTk.PhotoImage(image.resize((width, size), Image.Resampling.LANCZOS), master=master)


class EquipmentLocationPicker(ttk.Combobox):
    def __init__(self, parent, toggle_pin):
        super().__init__(parent, state='disabled', font=('Segoe UI', 10))
        self.owner = self.winfo_toplevel()
        self.toggle_pin = toggle_pin
        self.pinned_indices = frozenset()
        self.all_index = None
        self.saving_pin = False
        self.popup = None
        self.tree = None
        self.scroll_position = None
        self.focus_check = None
        self.popup_had_focus = False
        self.owner_bindings = ()
        icon_size = max(18, round(self.winfo_fpixels('12p')))
        self.star_images = {pinned: pin_icon(self, icon_size, pinned) for pinned in (False, True)}
        style = ttk.Style(self)
        self.list_font = Font(self, font=('Segoe UI', -12))
        style.configure('EquipmentLocation.Treeview', rowheight=max(30, icon_size + 8), background=FIELD,
                        fieldbackground=FIELD, foreground=TEXT, font=self.list_font, borderwidth=0,
                        lightcolor=FIELD, darkcolor=FIELD, bordercolor=FIELD, padding=0)
        style.map('EquipmentLocation.Treeview', background=[('selected', POPUP_SELECTION)],
                  foreground=[('selected', '#ffca82')])
        style.configure('EquipmentLocation.Vertical.TScrollbar', troughcolor=FIELD, bordercolor=FIELD,
                        background='#505a69', lightcolor='#505a69', darkcolor='#505a69', arrowsize=10)
        style.layout('EquipmentLocation.Vertical.TScrollbar', [
            ('Vertical.Scrollbar.trough', {'sticky': 'nswe', 'children': [
                ('Vertical.Scrollbar.thumb', {'expand': True, 'sticky': 'nswe'})]})])
        style.layout('EquipmentLocation.Treeview.Item', [
            ('Treeitem.padding', {'sticky': 'nswe', 'children': [
                ('Treeitem.image', {'side': 'right', 'sticky': ''}),
                ('Treeitem.indicator', {'side': 'left', 'sticky': ''}),
                ('Treeitem.text', {'sticky': 'nswe'}),
            ]}),
        ])
        for event in ('<Button-1>', '<Down>', '<Alt-Down>', '<space>', '<Return>', '<F4>'):
            self.bind(event, self.open_popup)
        self.bind('<Unmap>', lambda _: self.close_popup())

    def set_pins(self, indices, *, all_index, highlight=None):
        self.all_index = all_index
        self.pinned_indices = frozenset(indices)
        if self.popup is not None:
            position, _ = self.tree.yview()
            self.populate()
            self.position_view(position, highlight)

    def populate(self):
        tree = self.tree
        tree.delete(*tree.get_children())
        for index, label in enumerate(self.cget('values')):
            image = '' if index == self.all_index else self.star_images[index in self.pinned_indices]
            tree.insert('', 'end', iid=str(index), text=label, image=image)

    def position_view(self, position, highlight=None):
        tree = self.tree
        count = len(tree.get_children())
        if not count:
            return
        index = highlight if highlight is not None else max(self.current(), 0)
        if position is not None:
            tree.yview_moveto(position)
            first, last = tree.yview()
            top = round(first * count)
            if not top <= index < round(last * count):
                index = top
        item = str(index)
        tree.focus(item)
        tree.selection_set(item)
        if position is None:
            tree.see(item)

    def open_popup(self, _event=None):
        if self.instate(['disabled']) or self.saving_pin or not self.cget('values'):
            return 'break'
        if self.popup is not None:
            self.close_popup(restore_focus=True)
            return 'break'

        popup = self.popup = tk.Toplevel(self, bg=LINE, padx=1, pady=1)
        popup.withdraw()
        popup.overrideredirect(True)
        popup.transient(self.owner)
        body = tk.Frame(popup, bg=FIELD, padx=5, pady=5)
        body.pack(fill='both', expand=True)
        rounded_edges(popup, FIELD, FIELD, LINE)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        longest = max(map(self.list_font.measure, self.cget('values')))
        width = max(self.winfo_width(), 170, min(320, longest + 78))
        popup.minsize(width, 1)
        tree = self.tree = ttk.Treeview(body, show='tree', selectmode='browse',
                                        height=min(len(self.cget('values')), 10), style='EquipmentLocation.Treeview')
        tree.column('#0', width=width - 26, minwidth=70)
        tree.grid(row=0, column=0, sticky='nsew')
        bar = ttk.Scrollbar(body, orient='vertical', command=tree.yview, style='EquipmentLocation.Vertical.TScrollbar')
        bar.grid(row=0, column=1, sticky='ns', padx=(4, 0))
        tree.configure(yscrollcommand=lambda first, last: update_grid_scrollbar(bar, first, last))
        self.populate()

        def restore_view(event):
            # The popup can still be one pixel tall immediately after deiconify on Windows.
            if event.height > 1:
                tree.unbind('<Configure>', initial_view)
                self.position_view(self.scroll_position)

        initial_view = tree.bind('<Configure>', restore_view, add='+')
        tree.bind('<Button-1>', self.click_row)
        tree.bind('<Return>', lambda _: self.activate(tree.focus()))
        tree.bind('<space>', lambda _: self.activate(tree.focus(), pin=True))
        popup.bind('<Escape>', lambda _: self.close_popup(restore_focus=True))
        popup.bind('<ButtonPress>', self.dismiss_outside)
        popup.bind('<FocusIn>', self.note_popup_focus)
        popup.bind('<FocusOut>', self.schedule_focus_check)

        x, y = self.winfo_rootx(), self.winfo_rooty() + self.winfo_height() + 4
        popup.update_idletasks()
        if self.popup is not popup:
            return 'break'
        if sys.platform == 'win32':
            popup.deiconify()
            popup.update_idletasks()
            move_popup(popup, x, y)
        else:
            popup.geometry(f'+{max(0, x)}+{max(0, y)}')
            popup.deiconify()
        if self.popup is not popup:
            return 'break'
        popup.lift()
        popup.grab_set()
        owner_geometry = self.owner.winfo_geometry()
        self.owner_bindings = (
            ('<ButtonPress>', self.owner.bind('<ButtonPress>', self.dismiss_outside, add='+')),
            ('<Configure>', self.owner.bind('<Configure>', lambda event: self.owner_configured(event, owner_geometry),
                                           add='+')),
        )
        tree.focus_force()
        return 'break'

    def click_row(self, event):
        if self.dismiss_outside(event) == 'break':
            return 'break'
        item = self.tree.identify_row(event.y)
        if item and self.tree.identify_column(event.x) == '#0':
            return self.activate(item, pin=self.tree.identify_element(event.x, event.y) == 'image')

    def activate(self, item, *, pin=False):
        if item and not self.saving_pin:
            index = int(item)
            if pin:
                if index != self.all_index:
                    self.toggle_pin(index)
            else:
                self.close_popup(restore_focus=True)
                self.current(index)
                self.event_generate('<<ComboboxSelected>>')
        return 'break'

    def dismiss_outside(self, event):
        popup = self.popup
        if popup is not None and not (
            popup.winfo_rootx() <= event.x_root < popup.winfo_rootx() + popup.winfo_width()
            and popup.winfo_rooty() <= event.y_root < popup.winfo_rooty() + popup.winfo_height()
        ):
            return self.close_popup(restore_focus=True)

    def owner_configured(self, event, initial_geometry):
        # A toplevel binding also receives Configure events from its children.
        if event.widget is self.owner and self.owner.winfo_geometry() != initial_geometry:
            self.close_popup()

    def note_popup_focus(self, _event):
        focused = self.focus_displayof()
        if focused is not None and focused.winfo_toplevel() is self.popup:
            self.popup_had_focus = True

    def schedule_focus_check(self, _event):
        # Windows can send FocusOut while transferring focus to a newly mapped popup.
        if self.popup_had_focus and self.focus_check is None:
            self.focus_check = self.after_idle(self.check_focus)

    def check_focus(self):
        self.focus_check = None
        focused = self.focus_displayof()
        if self.popup is not None and (focused is None or focused.winfo_toplevel() is not self.popup):
            self.close_popup()

    def close_popup(self, *, restore_focus=False):
        if self.focus_check is not None:
            self.after_cancel(self.focus_check)
            self.focus_check = None
        if self.popup is not None:
            if self.tree.winfo_height() > 1:
                self.scroll_position, _ = self.tree.yview()
            popup, self.popup = self.popup, None
            self.tree = None
            self.popup_had_focus = False
            for sequence, binding in self.owner_bindings:
                self.owner.unbind(sequence, binding)
            self.owner_bindings = ()
            popup.destroy()
            if restore_focus:
                # The separate popup can leave its owner without focus on Windows.
                self.focus_force()
        return 'break'

    def destroy(self):
        self.close_popup()
        super().destroy()
