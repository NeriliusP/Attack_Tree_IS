import sqlite3
import tkinter as tk
from tkinter import ttk, Toplevel, messagebox, font, filedialog
import textwrap

from mod_tree import treeChoose

DB_PATH = "trees.db"

class visTreeWindow:
    def __init__(self, master):
        self.window = Toplevel(master)
        self.window.state("zoomed")
        self.window.title("Medžio vaizdavimo langas")
        self.window.geometry("800x600")
        self.window.grab_set()
        self.window.focus_force()
        self.display_mode = tk.StringVar(value="list")
        self.current_tree_id = None

        tk.Label(self.window, text="Pasirinkite medį:").pack(pady=10)
        self.tree_names = []
        self.tree_map = {}
        self.load_trees()

        self.combo = ttk.Combobox(self.window, values=self.tree_names, state="readonly", width=40)
        self.combo.pack()
        self.combo.bind("<<ComboboxSelected>>", lambda e: self.refresh_view())
        mode_frame = tk.Frame(self.window)
        mode_frame.pack(pady=5)
        tk.Label(mode_frame, text="Rodymas:").pack(side="left")
        tk.Radiobutton(mode_frame, text="Vaizdus", variable=self.display_mode, value="visual",
                       command=self.refresh_view).pack(side="left", padx=4)
        tk.Radiobutton(mode_frame, text="Sąrašas", variable=self.display_mode, value="list",
                       command=self.refresh_view).pack(side="left", padx=4)

        self.show_price = tk.BooleanVar(value=False)
        self.show_possibility = tk.BooleanVar(value=False)
        self.show_tools = tk.BooleanVar(value=False)
        self._drag_data = {"x": 0, "y": 0}

        check_frame = tk.Frame(self.window)
        check_frame.pack(pady=5)

        def update_display():
            self.refresh_view()

        tk.Checkbutton(check_frame, text="Kaina", variable=self.show_price, command=update_display).pack(anchor='w')
        tk.Checkbutton(check_frame, text="Galima/negalima", variable=self.show_possibility, command=update_display).pack(anchor='w')
        tk.Checkbutton(check_frame, text="Reikalingas įrankis", variable=self.show_tools, command=update_display).pack(anchor='w')

        button_frame = tk.Frame(self.window)
        button_frame.pack(pady=10)

        self.visualize_button = tk.Button(button_frame, text="Vaizduoti medi", command=self.refresh_view)
        self.visualize_button.pack(side=tk.LEFT, padx=5)

        self.export_button = tk.Button(button_frame, text="Eksportuoti medi", command=self.export_tree_as_ps, state="disabled")
        self.export_button.pack(side=tk.LEFT, padx=5)

        self.modify_button = tk.Button(button_frame, text="Modifikuoti šį medį", command=self.open_modify_selected, state="disabled")
        self.modify_button.pack(side=tk.LEFT, padx=5)

        self.combo.bind("<<ComboboxSelected>>", lambda e: self.modify_button.config(state="normal"))

        self.display_frame = tk.Frame(self.window)
        self.display_frame.pack(fill='both', expand=True)

        self.canvas = None
        self.img = None
        self.node_positions = {}

    def export_tree_as_ps(self):
        if not self.canvas:
            messagebox.showwarning("Eksportas", "Pirmiausia pavaizduokite medį.")
            return

        file_path = filedialog.asksaveasfilename(defaultextension=".ps", filetypes=[("PostScript files", "*.ps")])
        if not file_path:
            return

        try:
            bbox = self.canvas.bbox("all")
            if bbox is None:
                messagebox.showwarning("Eksportas", "Medis nerastas kanvase.")
                return

            x1, y1, x2, y2 = bbox
            width = x2 - x1
            height = y2 - y1

            self.canvas.postscript(file=file_path, colormode='color', x=x1, y=y1, width=width, height=height)
            messagebox.showinfo("Eksportas", f"Medis eksportuotas į {file_path}")
        except Exception as e:
            messagebox.showerror("Eksporto klaida", str(e))

    def load_trees(self):
        try:
            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()
            cur.execute("SELECT treeID, tree_name FROM tree ORDER BY tree_name")
            rows = cur.fetchall()
            self.tree_names = [row[1] for row in rows]
            self.tree_map = {row[1]: row[0] for row in rows}
            cur.close()
            conn.close()
        except Exception as e:
            messagebox.showerror("DB klaida", str(e))

    def setup_canvas_controls(self):
        self.canvas.bind("<MouseWheel>", self.on_zoom)
        self.canvas.bind("<ButtonPress-2>", self.start_pan)
        self.canvas.bind("<B2-Motion>", self.do_pan)
        self.canvas.bind("<ButtonRelease-2>", self.end_pan)

        self.canvas.bind("<Shift-ButtonPress-1>", self.start_pan)
        self.canvas.bind("<Shift-B1-Motion>", self.do_pan)
        self.canvas.bind("<Shift-ButtonRelease-1>", self.end_pan)

        self._drag_data = {"x": 0, "y": 0}
        self.scale = 1.0

    def start_pan(self, event):
        self._drag_data["x"] = self.canvas.canvasx(event.x)
        self._drag_data["y"] = self.canvas.canvasy(event.y)

    def do_pan(self, event):
        new_x = self.canvas.canvasx(event.x)
        new_y = self.canvas.canvasy(event.y)
        dx = new_x - self._drag_data["x"]
        dy = new_y - self._drag_data["y"]
        self._drag_data["x"] = new_x
        self._drag_data["y"] = new_y

        self.canvas.move("all", dx, dy)

        for node_id, data in self.node_positions.items():
            x1, y1, x2, y2, rect_id, text_id, fnt, base_size = data
            self.node_positions[node_id][:4] = [x1 + dx, y1 + dy, x2 + dx, y2 + dy]

    def end_pan(self, event):
        self._drag_data["x"] = 0
        self._drag_data["y"] = 0

    def on_zoom(self, event):
        if hasattr(event, 'delta'):
            factor = 1.1 if event.delta > 0 else 0.9
        elif event.num == 4:
            factor = 1.1
        elif event.num == 5:
            factor = 0.9
        else:
            return

        new_scale = self.scale * factor
        if new_scale < 0.2 or new_scale > 5.0:
            return
        self.scale = new_scale

        mouse_x = self.canvas.canvasx(event.x)
        mouse_y = self.canvas.canvasy(event.y)

        self.canvas.scale("all", mouse_x, mouse_y, factor, factor)

        for node_id, data in self.node_positions.items():
            x1, y1, x2, y2, rect_id, text_id, fnt, base_size = data
            x1 = mouse_x + (x1 - mouse_x) * factor
            y1 = mouse_y + (y1 - mouse_y) * factor
            x2 = mouse_x + (x2 - mouse_x) * factor
            y2 = mouse_y + (y2 - mouse_y) * factor
            new_size = max(1, int(base_size * self.scale))
            fnt.configure(size=new_size)
            self.canvas.itemconfig(text_id, font=fnt)
            self.node_positions[node_id][:4] = [x1, y1, x2, y2]

        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def open_modify_selected(self):
        selected_name = self.combo.get()
        if not selected_name:
            messagebox.showerror("Klaida", "Pirmiausia pasirinkite medį sąraše.")
            return
        tree_id = self.tree_map.get(selected_name)
        if not tree_id:
            messagebox.showerror("Klaida", "Pasirinktas medis nerastas.")
            return

        treeChoose(self.window, preselect_id=tree_id, auto_open=True)

    def refresh_view(self):
        selected_name = self.combo.get()
        if not selected_name:
            return
        tree_id = self.tree_map.get(selected_name)
        if not tree_id:
            return

        self.current_tree_id = tree_id

        branches = self.fetch_branches(tree_id)

        for w in self.display_frame.winfo_children():
            w.destroy()
        self.canvas = None
        self.node_positions.clear()

        if self.display_mode.get() == "visual":
            self.visualize_with_canvas(branches, selected_name)
            self.export_button.config(state="normal")
        else:
            self.show_treeview(branches, selected_name)
            self.export_button.config(state="disabled")

    def fetch_branches(self, tree_id):
        try:
            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()
            cur.execute("""
                SELECT branchID, parentID, branch_name, friend, friendID, price, possibility, tools
                FROM branch
                WHERE ownerID = ?
                ORDER BY branchID
            """, (tree_id,))
            rows = cur.fetchall()
            cur.close()
            conn.close()
            branches = []
            for row in rows:
                branches.append({
                    'branchID': row[0],
                    'parentID': row[1],
                    'branch_name': row[2],
                    'friend': row[3],
                    'friendID': row[4],
                    'price': row[5],
                    'possibility': row[6],
                    'needs_tools': row[7]
                })
            return branches
        except Exception as e:
            messagebox.showerror("DB klaida", str(e))
            return []

    def visualize_with_canvas(self, branches, tree_name):
        self.canvas = tk.Canvas(self.display_frame, width=800, height=600, scrollregion=(0, 0, 3000, 3000))
        hbar = tk.Scrollbar(self.display_frame, orient=tk.HORIZONTAL, command=self.canvas.xview)
        vbar = tk.Scrollbar(self.display_frame, orient=tk.VERTICAL, command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=hbar.set, yscrollcommand=vbar.set)
        self.canvas.grid(row=0, column=0, sticky='nsew')
        hbar.grid(row=1, column=0, sticky='ew')
        vbar.grid(row=0, column=1, sticky='ns')
        self.display_frame.grid_rowconfigure(0, weight=1)
        self.display_frame.grid_columnconfigure(0, weight=1)

        self.canvas.bind("<MouseWheel>", self.on_zoom)
        self.canvas.bind("<ButtonPress-2>", self.start_pan)
        self.canvas.bind("<B2-Motion>", self.do_pan)
        self.canvas.bind("<ButtonRelease-2>", self.end_pan)

        self.node_positions = {}
        self.selected_node_id = None
        self.scale = 1.0

        children_map = {}
        for b in branches:
            parent = b['parentID'] if b['parentID'] else "root"
            children_map.setdefault(parent, []).append(b)

        node_labels = {"root": tree_name}
        for b in branches:
            node_labels[b['branchID']] = self.get_label_for_branch(b)

        f = font.Font(family="Arial", size=10)
        max_width, max_height = 150, 40
        for text in node_labels.values():
            wrapped = textwrap.fill(text, width=25)
            lines = wrapped.split('\n')
            line_height = f.metrics("linespace")
            node_height = line_height * len(lines) + 10
            node_width = max(f.measure(line) for line in lines) + 20
            max_width = max(max_width, node_width)
            max_height = max(max_height, node_height)

        y_spacing = max_height + 30
        x_spacing_unit = max_width + 30
        level_y = 50
        root_x = 1500

        self.draw_node("root", node_labels["root"], root_x, level_y, width=max_width, height=max_height)

        def compute_subtree_width(node_id):
            if node_id not in children_map:
                return 1
            return sum(compute_subtree_width(c['branchID']) for c in children_map[node_id])

        def draw_children(node_id, x_start, y):
            if node_id not in children_map:
                return
            total_width = sum(compute_subtree_width(c['branchID']) for c in children_map[node_id])
            child_x = x_start
            for c in children_map[node_id]:
                cw = compute_subtree_width(c['branchID'])
                c_x = child_x + cw / 2 * x_spacing_unit
                c_y = y + y_spacing
                self.draw_node(c['branchID'], node_labels[c['branchID']], c_x, c_y, width=max_width, height=max_height)

                px1, py1, px2, py2, rect_id, text_id, fnt, base_size = self.node_positions[node_id]
                cx1, cy1, cx2, cy2, rect_id2, text_id2, fnt2, base_size2 = self.node_positions[c['branchID']]
                px_center, py_bottom = (px1 + px2) / 2, py2
                cx_center, cy_top = (cx1 + cx2) / 2, cy1
                self.canvas.create_line(px_center, py_bottom, cx_center, cy_top, arrow=tk.LAST)

                draw_children(c['branchID'], child_x, c_y)
                child_x += cw * x_spacing_unit

        draw_children("root", root_x - compute_subtree_width("root") / 2 * x_spacing_unit, level_y)

        for b in branches:
            if b['friendID'] and b['friendID'] in self.node_positions:
                x1, y1, x2, y2, rect_id, text_id, fnt, base_size = self.node_positions[b['branchID']]
                fx1, fy1, fx2, fy2, rect_id2, text_id2, fnt2, base_size2 = self.node_positions[b['friendID']]
                node_cx, node_bottom_y = (x1 + x2) / 2, y2
                friend_cx, friend_bottom_y = (fx1 + fx2) / 2, fy2
                mid_y = max(node_bottom_y, friend_bottom_y) + 40
                points = [node_cx, node_bottom_y, (node_cx + friend_cx) / 2, mid_y, friend_cx, friend_bottom_y]
                self.canvas.create_line(points, fill="red", width=2, smooth=True)
                mid_x = (node_cx + friend_cx) / 2
                self.canvas.create_text(mid_x, mid_y - 10, text="ir", fill="black", font=("Arial", 10, "italic"))

        self.canvas.bind("<Button-1>", self.on_canvas_click)
        self.export_button.config(state="normal")

    def show_treeview(self, branches, tree_name):
        tv_container = tk.Frame(self.display_frame)
        tv_container.grid(row=0, column=0, sticky="nsew")
        self.display_frame.grid_rowconfigure(0, weight=1)
        self.display_frame.grid_columnconfigure(0, weight=1)

        treeview = ttk.Treeview(tv_container)
        vsb = ttk.Scrollbar(tv_container, orient="vertical", command=treeview.yview)
        treeview.configure(yscrollcommand=vsb.set)

        treeview.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        tv_container.grid_rowconfigure(0, weight=1)
        tv_container.grid_columnconfigure(0, weight=1)

        root_item = treeview.insert("", "end", text=tree_name)
        treeview.item(root_item, open=True)

        children_map = {}
        for b in branches:
            parent = b['parentID'] if b['parentID'] else None
            children_map.setdefault(parent, []).append(b)

        def insert_children(parent_id, tree_parent):
            for b in children_map.get(parent_id, []):
                label = self.get_label_for_branch(b)
                item_id = treeview.insert(tree_parent, 'end', text=label)
                treeview.item(item_id, open=True)
                insert_children(b['branchID'], item_id)

        insert_children(None, root_item)

    def draw_node(self, node_id, text, x, y, width=150, height=40, fill="lightblue"):
        wrapped_text = textwrap.fill(text, width=25)
        x1, y1 = x - width / 2, y - height / 2
        x2, y2 = x + width / 2, y + height / 2
        rect = self.canvas.create_rectangle(x1, y1, x2, y2, fill=fill, tags=("node_rect", node_id))
        base_size = int(10 * self.scale)
        node_font = font.Font(family="Arial", size=base_size)
        text_id = self.canvas.create_text(x, y, text=wrapped_text, width=width - 10, font=node_font,
                                          tags=("node_text", node_id))
        self.node_positions[node_id] = [x1, y1, x2, y2, rect, text_id, node_font, base_size]

    def on_canvas_click(self, event):
        canvas_x = self.canvas.canvasx(event.x)
        canvas_y = self.canvas.canvasy(event.y)
        for node_id, (x1, y1, x2, y2, rect_id, text_id, fnt, base_size) in self.node_positions.items():
            if x1 <= canvas_x <= x2 and y1 <= canvas_y <= y2:
                if self.selected_node_id:
                    prev_rect = self.node_positions[self.selected_node_id][4]
                    self.canvas.itemconfig(prev_rect, fill="lightblue")
                self.canvas.itemconfig(rect_id, fill="orange")
                self.selected_node_id = node_id
                print(f"Selected node: {node_id}")
                break

    def get_label_for_branch(self, branch):
        lines = [branch['branch_name']]

        if self.show_price.get():
            lines.append(f"Kaina: {branch['price']}")

        if self.show_possibility.get():
            lines.append(f"Galimybė: {branch['possibility']}")

        if self.show_tools.get():
            lines.append("Reikia įrankio" if branch['needs_tools'] else "Nereikia įrankio")

        return " | ".join(lines)

    def show_treeview(self, branches, tree_name):
        tv_container = tk.Frame(self.display_frame)
        tv_container.grid(row=0, column=0, sticky="nsew")
        self.display_frame.grid_rowconfigure(0, weight=1)
        self.display_frame.grid_columnconfigure(0, weight=1)

        treeview = ttk.Treeview(tv_container)
        vsb = ttk.Scrollbar(tv_container, orient="vertical", command=treeview.yview)
        treeview.configure(yscrollcommand=vsb.set)

        treeview.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        tv_container.grid_rowconfigure(0, weight=1)
        tv_container.grid_columnconfigure(0, weight=1)

        root_item = treeview.insert("", "end", iid="root", text=tree_name)
        treeview.item(root_item, open=True)

        children_map = {}
        for b in branches:
            parent = b['parentID'] if b['parentID'] else None
            children_map.setdefault(parent, []).append(b)

        def insert_children(parent_id, tv_parent):
            for b in children_map.get(parent_id, []):
                label = self.get_label_for_branch(b)
                iid = b['branchID']
                item_id = treeview.insert(tv_parent, "end", iid=iid, text=label)
                treeview.item(item_id, open=True)
                insert_children(b['branchID'], item_id)

        insert_children(None, root_item)

    def on_submit(self):
        self.subwin.destroy()
        self.callback(self.option.get())