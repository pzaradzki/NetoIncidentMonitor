"""Draw a cell outline over a ttk.Treeview without changing its row style."""
import tkinter as tk


class TreeCellOutline:
    def __init__(self, table, color):
        self.table = table
        self.edges = tuple(tk.Frame(table, bg=color, borderwidth=0) for _ in range(4))
        for edge in self.edges:
            self.bind_overlay(edge)

    def bind_overlay(self, widget):
        for sequence in ('ButtonPress', 'ButtonRelease', 'MouseWheel', 'B1-Motion'):
            widget.bind(f'<{sequence}>', lambda event, name=sequence: self.forward(event, name))

    def forward(self, event, sequence):
        table = self.table
        options = {
            'x': event.x_root - table.winfo_rootx(), 'y': event.y_root - table.winfo_rooty(),
            'rootx': event.x_root, 'rooty': event.y_root, 'state': event.state, 'time': event.time,
        }
        if sequence == 'MouseWheel':
            options['delta'] = event.delta
        elif sequence != 'B1-Motion':
            sequence = f'{sequence}-{event.num}'
        table.event_generate(f'<{sequence}>', **options)
        return 'break'

    def show(self, item, column):
        table = self.table
        bounds = table.bbox(item, column) if item and column else ()
        if bounds:
            x, y, width, height = bounds
            left, right = max(0, x), min(table.winfo_width(), x + width)
            top, bottom = max(0, y), min(table.winfo_height(), y + height)
            if left < right and top < bottom:
                # The border frames sit above the table, leaving its contents exposed.
                for edge, (ex, ey, ew, eh) in zip(self.edges, (
                        (left, top, right - left, 1),
                        (left, bottom - 1, right - left, 1),
                        (left, top, 1, bottom - top),
                        (right - 1, top, 1, bottom - top),
                )):
                    edge.place(x=ex, y=ey, width=ew, height=eh)
                    edge.lift()
                return
        for edge in self.edges:
            edge.place_forget()
