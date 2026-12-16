"""Drag and drop support shared by the monitored and equipment tables."""
import tkinter as tk

from neto_incident_monitor.theme import ACCENT, SURFACE


def column_at(table, x):
    identifier = table.identify_column(x)
    if not identifier or identifier == '#0':
        return None
    index = int(identifier[1:]) - 1
    columns = tuple(table['displaycolumns'])
    return columns[index] if 0 <= index < len(columns) else None


def move_visible_column(order, visible, source, target):
    if source == target or source not in visible or target not in visible:
        return tuple(order)
    reordered = list(visible)
    position = reordered.index(target)
    reordered.remove(source)
    reordered.insert(position, source)
    replacements = iter(reordered)
    return tuple(next(replacements) if key in visible else key for key in order)


class TreeColumnDrag:
    def __init__(self, table, on_click, on_drop, *, before_press=None, after_resize=None, accent=ACCENT):
        self.table = table
        self.on_click = on_click
        self.on_drop = on_drop
        self.before_press = before_press
        self.after_resize = after_resize
        self.accent = accent
        self.drag = None
        self.resizing = False
        table.bind('<ButtonPress-1>', self.press, add='+')
        table.bind('<Triple-ButtonPress-1>', self.press, add='+')
        table.bind('<B1-Motion>', self.motion, add='+')
        table.bind('<ButtonRelease-1>', self.release, add='+')
        table.bind('<Escape>', self.cancel, add='+')

    def press(self, event):
        table = self.table
        region = table.identify_region(event.x, event.y)
        if region in ('heading', 'separator') and self.before_press is not None:
            self.before_press()
        if region == 'separator':
            self.resizing = self.after_resize is not None
        elif region == 'heading':
            column = column_at(table, event.x)
            if column is not None:
                self.drag = {'column': column, 'x': event.x, 'moved': False}
                table.focus_set()
                return 'break'

    def motion(self, event):
        if self.drag is None:
            return
        if abs(event.x - self.drag['x']) >= 8:
            self.drag['moved'] = True
            self.table.configure(cursor='fleur')
        if self.drag['moved']:
            self.mark_drop(event.x, event.y)
        return 'break'

    def mark_drop(self, x, y):
        table = self.table
        target = self.target_at(x, y)
        if target is None or target == self.drag['column']:
            self.hide_marker()
            return
        visible = tuple(table['displaycolumns'])
        widths = [table.column(key, 'width') for key in visible]
        index = visible.index(target)
        # A move to the right inserts after the target, a move to the left before it.
        boundary = index + (visible.index(self.drag['column']) < index)
        position = sum(widths[:boundary]) - round(sum(widths) * table.xview()[0]) + 1
        position = max(4, min(table.winfo_width() - 5, position))
        marker = getattr(table, 'column_drop_marker', None)
        if marker is None:
            marker = table.column_drop_marker = tk.Canvas(table, width=9, background=SURFACE,
                                                         highlightthickness=0, borderwidth=0)
        height = max(24, table.winfo_height() - 2)
        marker.configure(height=height)
        marker.delete('all')
        marker.create_polygon(0, 0, 9, 0, 4, 7, fill=self.accent, outline='')
        marker.create_line(4, 7, 4, height, fill=self.accent, width=2)
        marker.place(x=position - 4, y=1)
        tk.Misc.lift(marker)

    def target_at(self, x, y):
        if self.table.identify_region(x, y) == 'heading':
            return column_at(self.table, x)
        return None

    def hide_marker(self):
        marker = getattr(self.table, 'column_drop_marker', None)
        if marker is not None:
            marker.place_forget()

    def reset(self):
        self.resizing = False
        if self.cancel() is None:
            self.table.configure(cursor='')

    def cancel(self, _event=None):
        if self.drag is not None:
            self.drag = None
            self.hide_marker()
            self.table.configure(cursor='')
            return 'break'

    def release(self, event):
        drag = self.drag
        if drag is None:
            if self.resizing:
                self.resizing = False
                self.after_resize()
            return
        self.cancel()
        target = self.target_at(event.x, event.y)
        if target is not None:
            if drag['moved'] and target != drag['column']:
                self.on_drop(drag['column'], target)
            elif not drag['moved'] and target == drag['column']:
                self.on_click(target)
        return 'break'
