"""Local presentation of the equipment toolbar and table."""
import tkinter as tk
from tkinter import ttk
from tkinter.font import Font

from PIL import Image, ImageDraw, ImageTk

from neto_incident_monitor.equipment_tile_art import TILE_ART
from neto_incident_monitor.theme import BG, EQUIPMENT_ACCENT, EQUIPMENT_BUTTON_PALETTE, MUTED, SURFACE, TEXT
from neto_incident_monitor.widgets import IncidentMenu, RoundedButton, rounded_surface


FIELD = '#262a32'
LINE = '#3d444f'
ICON = '#acbbd0'
ACTIVE = '#72dfb1'
SEARCH = '#171a1f'
SELECTED_ROW = '#39342b'
POPUP_SELECTION = '#3e362b'


def rounded_edges(panel, top, bottom, border):
    """Cover just the four 8 px corners, leaving table layout and scrolling native."""
    outside = BG
    if isinstance(panel, tk.Toplevel) and panel.tk.call('tk', 'windowingsystem') == 'win32':
        outside = '#1b1d21'
        panel.attributes('-transparentcolor', outside)
    for y, fill in ((0, top), (1, bottom)):
        picture = rounded_surface(24, 24, outside, fill, border).resize((24, 24), Image.Resampling.LANCZOS)
        for x in (0, 1):
            corner = picture.crop((16*x, 16*y, 16*x+8, 16*y+8))
            label = tk.Label(panel, bd=0, highlightthickness=0, padx=0, pady=0)
            label.photo = ImageTk.PhotoImage(corner, master=panel)
            label.configure(image=label.photo)
            label.place(relx=x, rely=y, x=-8*x, y=-8*y, bordermode='outside')


def equipment_menu(parent):
    menu = IncidentMenu(parent, selection_color=POPUP_SELECTION)
    menu.configure(bg=LINE)
    menu.body.configure(padx=3, pady=7)
    rounded_edges(menu, SURFACE, SURFACE, LINE)
    return menu


def glyph(draw, name, x, y, color):
    """Draw a 16 px toolbar symbol on the existing supersampled button surface."""
    def points(*coords):
        return [(round((x+a)*4), round((y+b)*4)) for a, b in coords]

    def stroke(*coords):
        draw.line(points(*coords), fill=color, width=6, joint='curve')

    def box(a, b, c, d):
        draw.rounded_rectangle(points((a, b), (c, d)), radius=7, outline=color, width=6)

    if name == 'copy':
        box(5, 5, 15, 15)
        stroke((3, 11), (1, 11), (1, 1), (11, 1), (11, 3))
    elif name == 'monitor':
        box(0, 1, 16, 12)
        stroke((8, 12), (8, 15))
        stroke((4, 15), (12, 15))
    elif name == 'phone':
        box(3, 0, 13, 16)
        stroke((7, 13), (9, 13))
    elif name == 'filter':
        for i in range(3):
            stroke((1+2*i, 4+4*i), (15-2*i, 4+4*i))
    elif name == 'download':
        stroke((8, 1), (8, 11))
        stroke((4, 7), (8, 11), (12, 7))
        stroke((1, 11), (1, 15), (15, 15), (15, 11))
    elif name == 'sheet':
        stroke((3, 15), (3, 1), (10, 1), (14, 5), (14, 15), (3, 15))
        stroke((10, 1), (10, 5), (14, 5))
        for top in (8, 11):
            stroke((5, top), (7, top))
            stroke((9, top), (12, top))
    elif name == 'pin':
        stroke((3, 8), (8, 15), (13, 8))
        draw.arc(points((2, 0), (14, 12)), 150, 390, fill=color, width=6)
        draw.ellipse(points((6, 4), (10, 8)), outline=color, width=5)
    elif name == 'search':
        draw.ellipse(points((1, 1), (12, 12)), outline=color, width=6)
        stroke((10, 10), (15, 15))
    elif name == 'database':
        draw.ellipse(points((2, 1), (14, 6)), outline=color, width=5)
        for side in (2, 14):
            stroke((side, 4), (side, 13))
        for top in (6, 10):
            draw.arc(points((2, top), (14, top+5)), 0, 180, fill=color, width=5)
    elif name == 'scanner':
        for i in (1, 4, 6, 10, 12, 15):
            stroke((i, 3), (i, 13))
    elif name == 'pc':
        box(2, 0, 14, 16)
        stroke((5, 4), (11, 4))
        stroke((5, 8), (11, 8))
        stroke((9, 12), (11, 12))
    else:
        box(1, 2, 15, 14)
        stroke((1, 6), (15, 6))


def small_icon(parent, name, color, size=16):
    image = Image.new('RGBA', (72, 72))
    glyph(ImageDraw.Draw(image), name, 1, 1, color)
    return ImageTk.PhotoImage(image.resize((size, size), Image.Resampling.LANCZOS), master=parent)


def toolbar_fields(parent):
    # Keep the native entry and combobox event targets, including their focus handling.
    root = parent._root()
    style = ttk.Style(parent)
    if 'SodSearch.field' in style.element_names():
        return
    images = root.equipment_field_images = []
    for kind, prefix, symbol, fill in (('TEntry', 'SodSearch', 'search', SEARCH),
                                       ('TCombobox', 'SodLocation', 'pin', FIELD)):
        location = symbol == 'pin'
        for focused in (False, True):
            picture = rounded_surface(78, 36, BG, fill, EQUIPMENT_ACCENT if focused else LINE)
            draw = ImageDraw.Draw(picture)
            glyph(draw, symbol, 10, 10, '#8abbff' if location else ICON)
            if location:
                draw.line([(232, 64), (248, 80), (264, 64)], fill=ICON, width=5)
            images.append(ImageTk.PhotoImage(picture.resize((78, 36), Image.Resampling.LANCZOS), master=root))
        element = prefix + '.field'
        border = (33, 9, 27 if location else 10, 9)
        style.element_create(element, 'image', images[-2], ('focus', images[-1]), border=border, padding=border)
        name = prefix + '.' + kind
        style.layout(name, [(element, {'sticky': 'nswe', 'children': [
            (kind[1:] + '.textarea', {'sticky': 'nswe'})]})])
        style.configure(name, foreground=TEXT, fieldbackground=fill, insertcolor=TEXT)
        style.map(name, foreground=[('disabled', MUTED), ('alternate', MUTED), ('!disabled', TEXT)],
                  fieldbackground=[('readonly', fill), ('!readonly', fill)])


class ToolbarButton(RoundedButton):
    def __init__(self, parent, text, command, icon):
        self.active = icon in ('monitor', 'phone')
        self.count = 0
        super().__init__(parent, text, command, background=BG, icon=icon)
        self.font = Font(self, font=('Segoe UI', -12, 'bold' if icon == 'sheet' else 'normal'))
        self.text_width = self.font.measure(text)
        self.configure(width=self.text_width + 43)

    def set_count(self, count):
        self.count = count
        self.configure(width=self.text_width + 43 + (self.font.measure(str(count)) + 18 if count else 0))
        self.redraw()

    def redraw(self, event=None):
        width, height = self.winfo_reqwidth(), self.button_height
        fill, border, ink, accent = FIELD, LINE, TEXT, ICON
        if not self.enabled:
            fill, ink, accent = '#22252b', '#8993a2', '#8993a2'
        elif self.icon == 'sheet':
            normal, hover, ink, border = EQUIPMENT_BUTTON_PALETTE
            fill = hover if self.hover else normal
            accent = ink
            border = fill
        elif self.active:
            fill, border, ink, accent = ('#314b40' if self.hover else '#243730'), '#477366', '#e1fbef', ACTIVE
        else:
            if self.icon == 'download':
                accent = '#76d6c6'
            if self.icon in ('phone', 'monitor'):
                fill, ink = '#20232a', MUTED
            if self.hover:
                fill, border = '#333a46', '#8594a9'
        if str(self.tk.call('focus')) == str(self):
            border = EQUIPMENT_BUTTON_PALETTE[3] if self.icon == 'sheet' else accent
        picture = rounded_surface(width, height, BG, fill, border)
        draw = ImageDraw.Draw(picture)
        if self.icon in ('monitor', 'phone'):
            edge = width*4-1 if self.icon == 'monitor' else 0
            draw.rectangle((max(0, edge-32), 0, min(width*4-1, edge+32), height*4-1), fill=fill)
            for y in (0, height*4-4):
                draw.rectangle((max(0, edge-32), y, min(width*4-1, edge+32), y+3), fill=border)
        if self.icon == 'columns':
            self.draw_icon(draw, 10, 10, accent)
        else:
            glyph(draw, self.icon, 10, 10, accent)
        if self.count:
            left = 40 + self.text_width
            draw.rounded_rectangle((left*4, 36, (width-8)*4, 108), radius=20, fill='#483929')
        self.picture = ImageTk.PhotoImage(picture.resize((width, height), Image.Resampling.LANCZOS), master=self)
        self.delete('all')
        self.create_image(0, 0, anchor='nw', image=self.picture)
        self.create_text(33, height/2, text=self.text, anchor='w', fill=ink, font=self.font)
        if self.count:
            self.create_text((left+width-8)/2, height/2, text=str(self.count), font=self.font, fill='#ffc372')


class EquipmentCellStyles:
    """Treeview 8.6 supports row tags only. Decorate the viewport, keeping native cell values."""

    def __init__(self, table, outline):
        self.table = table
        self.outline = outline
        self.font = Font(table, font=('Segoe UI', -12))
        self.row_font = Font(table, font=ttk.Style(table).lookup(table['style'], 'font') or 'TkDefaultFont')
        self.background = ttk.Style(table).lookup(table['style'], 'background')
        self.icons = {name: small_icon(table, name, ICON) for name in ('monitor', 'scanner', 'phone', 'pc', 'other')}
        self.badges = {}
        self.cells = []
        self.pending = None

    def refresh(self, _event=None):
        if self.pending is None:
            self.pending = self.table.after_idle(self.paint)

    def cancel(self):
        if self.pending is not None:
            self.table.after_cancel(self.pending)
            self.pending = None

    def paint(self):
        self.pending = None
        table = self.table
        selected = table.selection()
        columns = [key for key in ('status', 'category') if key in table['displaycolumns']]
        used = 0
        for item in table.get_children():
            for key in columns:
                bounds = table.bbox(item, key)
                if not bounds:
                    continue
                x, y, width, height = bounds
                if x + width <= 0 or x >= table.winfo_width() or y >= table.winfo_height():
                    continue
                if used == len(self.cells):
                    cell = tk.Canvas(table, bd=0, highlightthickness=0, takefocus=False)
                    self.outline.bind_overlay(cell)
                    cell.tk.call('lower', str(cell))
                    self.cells.append(cell)
                cell = self.cells[used]
                used += 1
                content = key, table.set(item, key), item in selected, height
                if getattr(cell, 'content', None) != content:
                    self.draw(cell, *content)
                    cell.content = content
                cell.place(x=x, y=y, width=width, height=height)
        for cell in self.cells[used:]:
            cell.place_forget()

    def draw(self, cell, key, value, selected, height):
        background = SELECTED_ROW if selected else self.background
        cell.configure(bg=background)
        cell.delete('all')
        if key == 'category':
            symbol = {'Monitor': 'monitor', 'Laptop': 'monitor', 'PC-System': 'pc',
                      'Smartphone': 'phone', 'Barcode scanner': 'scanner'}.get(value, 'other')
            cell.create_image(14, height/2, image=self.icons[symbol])
            cell.create_text(28, height/2, text=value, anchor='w', font=self.row_font, fill=TEXT)
            return
        status = 'Installed' if value == 'Released' else value
        if status not in TILE_ART:
            cell.create_text(6, height/2, text=value, anchor='w', font=self.row_font, fill=TEXT)
            return
        color = TILE_ART[status][1]
        if (value, background) not in self.badges:
            self.badges[value, background] = self.make_badge(value, color, background)
        cell.create_image(5, height/2, image=self.badges[value, background], anchor='w')
        cell.create_text(22, height/2, text=value, anchor='w', font=self.font, fill=color)

    def make_badge(self, value, color, background):
        width = self.font.measure(value) + 26
        picture = Image.new('RGB', (width*4, 88), background)
        pen = ImageDraw.Draw(picture, 'RGBA')
        pen.rounded_rectangle((0, 0, width*4-1, 87), radius=44, fill=color+'20')
        pen.ellipse((30, 34, 50, 54), fill=color)
        return ImageTk.PhotoImage(picture.resize((width, 22), Image.Resampling.LANCZOS), master=self.table)
