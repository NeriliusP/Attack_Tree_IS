import sqlite3
import tkinter as tk

from tkinter import ttk, Toplevel, messagebox

DB_PATH = "trees.db"

class treeChoose:
    def __init__(self, master, preselect_id=None, preselect_name=None, auto_open=False):
        self.master = master
        self.window = Toplevel(master)
        self.window.title("Medžio modifikavimas")
        self.window.geometry("300x200")
        self.window.grab_set()
        self.window.focus_force()

        ttk.Label(self.window, text="Pasirinkite medį, kurį norite modifikuoti:").pack(pady=10)
        self.tree_var = tk.StringVar()
        self.tree_dropdown = ttk.Combobox(self.window, textvariable=self.tree_var, state="readonly", width=40)
        self.tree_dropdown.pack(pady=5)

        self.load_trees()

        selected_name = None
        if preselect_id is not None:
            selected_name = next((name for name, tid in self.tree_map.items() if tid == preselect_id), None)
        if not selected_name and preselect_name:
            if preselect_name in self.tree_map:
                selected_name = preselect_name
        if selected_name:
            self.tree_dropdown.set(selected_name)
            self.tree_var.set(selected_name)

        tree_mod_btn = tk.Button(self.window, text="Modifikuoti", command=self.open_pass_check)
        tree_mod_btn.pack(pady=10)

        if auto_open:
            self.window.after(0, self.open_pass_check)

        self.window.protocol("WM_DELETE_WINDOW", self.on_close)


    def on_close(self):
        self.window.grab_release()
        self.window.destroy()

    def load_trees(self):
        try:
            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()
            cur.execute("SELECT treeID, tree_name FROM tree")
            rows = cur.fetchall()
            self.tree_map = {f"{name}": tree_id for tree_id, name in rows}
            self.tree_dropdown['values'] = list(self.tree_map.keys())
            cur.close()
            conn.close()
        except Exception as e:
            messagebox.showerror("Klaida", f"Nepavyko užkrauti medžių: {e}")

    def open_pass_check(self):
        selected = self.tree_var.get()
        if not selected:
            messagebox.showerror("Klaida", "Pasirinkite medį iš sąrašo")
            return
        tree_id = self.tree_map.get(selected)
        if not tree_id:
            messagebox.showerror("Klaida", "Pasirinktas medis nerastas")
            return
        modify_tree(self.window, tree_id, self)

class modify_tree:
    def __init__(self, master, tree_id, tree_choose_instance=None):
        self.deleted_branches = []
        self.tree_choose_instance = tree_choose_instance
        self.tree_id = tree_id
        self.master = master
        self.mod_win = Toplevel(master)
        self.mod_win.state("zoomed")
        self._drag_data = {"x": 0, "y": 0}
        self.mod_win.title("Medžio valdymas")
        self.mod_win.geometry("1000x800")
        self.set_modal_behavior(self.mod_win, master)
        self.mod_win.grab_set()
        self.mod_win.focus_force()
        self.result = None
        self.mod_win.protocol("WM_DELETE_WINDOW", self.on_close)

        self.temp_tree = self.load_tree_data(tree_id)

        self.tree_label = tk.Label(self.mod_win, text=f"Redaguojamas medis: {self.temp_tree.name}",
                                   font=("Arial", 12, "bold"))
        self.tree_label.pack(pady=5)

        tk.Label(self.mod_win, text="Naujas medžio pavadinimas:").pack(pady=5)
        self.new_name_entry = tk.Entry(self.mod_win)
        self.new_name_entry.pack(pady=5)

        tk.Button(self.mod_win, text="Pakeisti pavadinimą", command=self.rename_tree).pack(pady=5)
        tk.Button(self.mod_win, text="Ištrinti medį", command=self.confirm_delete_tree).pack(pady=5)

        mode_frame = tk.Frame(self.mod_win)
        mode_frame.pack(side="top", pady=5)
        tk.Label(mode_frame, text="Rodymas:").pack(side="left")
        self.display_mode = tk.StringVar(value="visual")
        tk.Radiobutton(mode_frame, text="Vaizdus", variable=self.display_mode, value="visual",
                       command=self.refresh_view).pack(side="left", padx=4)
        tk.Radiobutton(mode_frame, text="Sąrašas", variable=self.display_mode, value="list",
                       command=self.refresh_view).pack(side="left", padx=4)


        checkbox_frame = tk.Frame(self.mod_win)
        checkbox_frame.pack(side="top", fill="x", pady=5, padx=10)
        self.show_price = tk.BooleanVar(value=False)
        self.show_possibility = tk.BooleanVar(value=False)
        self.show_tools = tk.BooleanVar(value=False)
        tk.Checkbutton(checkbox_frame, text="Rodyti kainą", variable=self.show_price,
                       command=self.draw_tree).pack(side="left", padx=5)
        tk.Checkbutton(checkbox_frame, text="Galima/negalima", variable=self.show_possibility,
                       command=self.draw_tree).pack(side="left", padx=5)
        tk.Checkbutton(checkbox_frame, text="Reikalingas įrankis", variable=self.show_tools,
                       command=self.draw_tree).pack(side="left", padx=5)

        for cb in checkbox_frame.winfo_children():
            if isinstance(cb, tk.Checkbutton):
                cb.configure(command=self.refresh_view)

        button_frame = tk.Frame(self.mod_win)
        button_frame.pack(side="bottom", pady=5)
        self.branch_btn = tk.Button(button_frame, text="Pridėti šaką", command=lambda: self.add_branch())
        self.modify_btn = tk.Button(button_frame, text="Redaguoti šaką", command=self.right_click_modify_branch)
        self.delete_btn = tk.Button(button_frame, text="Pašalinti šaką", command=self.right_click_delete_branch)
        self.description_btn = tk.Button(button_frame, text="Keisti aprašymą", command=self.edit_description)
        self.save_btn = tk.Button(button_frame, text="Išsaugoti medį", command=self.open_pass)
        self.modify_btn.config(state="disabled")
        self.delete_btn.config(state="disabled")
        for b in [self.branch_btn, self.modify_btn, self.delete_btn, self.save_btn, self.description_btn]:
            b.pack(side="left", padx=10)

        self.display_frame = tk.Frame(self.mod_win, bg="white")
        self.display_frame.pack(side="top", fill="both", expand=True, pady=10)

        self.node_positions = {}
        self.selected_node_id = None
        self.scale = 1.0
        self.context_menu = tk.Menu(self.mod_win, tearoff=0)
        self.context_menu.add_command(label="Pridėti šaką", command=lambda: self.add_branch(self.selected_node_id))
        self.context_menu.add_command(label="Redaguoti šaką", command=self.right_click_modify_branch)
        self.context_menu.add_command(label="Pašalinti šaką", command=self.right_click_delete_branch)

        self.refresh_view()

    def load_tree_data(self, tree_id):
        try:
            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()

            cur.execute("SELECT tree_name, description FROM tree WHERE treeID = ?", (tree_id,))
            row = cur.fetchone()
            tree_name = row[0] if row else f"Medis {tree_id}"
            description = row[1] if row and row[1] is not None else ""

            cur.execute("""
                SELECT branchID, branch_name, price, possibility, tools, parentID,
                       friend, friendID
                FROM branch WHERE ownerID = ?
            """, (tree_id,))
            branches = []
            for r in cur.fetchall():
                branches.append({
                    "branchID": r[0],
                    "branch_name": r[1],
                    "price": r[2],
                    "possible": r[3],
                    "tool": r[4],
                    "parentID": r[5],
                    "requires_friend": r[6],
                    "required_friend_id": r[7]
                })

            cur.close()
            conn.close()

            return type("TempTree", (object,), {
                "tempID": f"tree_{tree_id}",
                "name": tree_name,
                "description": description,
                "branches": branches
            })()

        except Exception as e:
            messagebox.showerror("Klaida", f"Nepavyko užkrauti medžio: {e}")
            return type("TempTree", (object,), {"tempID": "error", "name": "?", "description": "", "branches": []})()

    def set_modal_behavior(self, window, parent):
        def on_close(self):
            self.mod_win.destroy()
            if self.tree_choose_instance:
                self.tree_choose_instance.window.deiconify()
                self.tree_choose_instance.window.lift()
                self.tree_choose_instance.window.focus_force()
                self.tree_choose_instance.window.grab_set()

        window.protocol("WM_DELETE_WINDOW", on_close)

    def refresh_view(self):
        self.canvas = None
        self.treeview = None
        for w in self.display_frame.winfo_children():
            w.destroy()
        self.node_positions.clear()
        self.selected_node_id = None

        if self.display_mode.get() == "visual":
            canvas_frame = tk.Frame(self.display_frame, bg="white")
            canvas_frame.pack(fill="both", expand=True)

            self.canvas = tk.Canvas(canvas_frame, bg="white", scrollregion=(0, 0, 3000, 3000))
            vbar = tk.Scrollbar(canvas_frame, orient=tk.VERTICAL, command=self.canvas.yview)
            hbar = tk.Scrollbar(canvas_frame, orient=tk.HORIZONTAL, command=self.canvas.xview)
            self.canvas.configure(yscrollcommand=vbar.set, xscrollcommand=hbar.set)

            self.canvas.grid(row=0, column=0, sticky="nsew")
            vbar.grid(row=0, column=1, sticky="ns")
            hbar.grid(row=1, column=0, sticky="ew")
            canvas_frame.grid_rowconfigure(0, weight=1)
            canvas_frame.grid_columnconfigure(0, weight=1)

            self.setup_canvas_controls()
            self.canvas.bind("<Button-1>", self.on_canvas_click)
            self.canvas.bind("<Button-3>", self.show_context_menu_canvas)

            self.draw_tree()
            self.mod_win.after(0, lambda: (self.mod_win.lift(), self.mod_win.focus_force(), self.mod_win.grab_set()))

        else:
            tv_container = tk.Frame(self.display_frame)
            tv_container.pack(fill="both", expand=True)

            self.treeview = ttk.Treeview(tv_container)
            vsb = ttk.Scrollbar(tv_container, orient="vertical", command=self.treeview.yview)
            self.treeview.configure(yscrollcommand=vsb.set)
            self.treeview.pack(side="left", fill="both", expand=True)
            vsb.pack(side="right", fill="y")

            children_map = {}
            for b in self.temp_tree.branches:
                parent = b.get('parentID') if b.get('parentID') is not None else None
                children_map.setdefault(parent, []).append(b)

            root_item = self.treeview.insert("", "end", iid="root", text=self.temp_tree.name)
            self.treeview.item(root_item, open=True)

            def label_for(b):
                parts = [b['branch_name']]
                if self.show_price.get():
                    parts.append(f"Kaina: {b.get('price')}")
                if self.show_possibility.get():
                    parts.append(f"Galimybė: {b.get('possible')}")
                if self.show_tools.get():
                    parts.append("Reikia įrankio" if b.get('tool') else "Nereikia įrankio")
                return " | ".join(parts)

            def insert_children(parent_id, tv_parent):
                for b in children_map.get(parent_id, []):
                    iid = b['branchID']
                    text = label_for(b)
                    item_id = self.treeview.insert(tv_parent, "end", iid=iid, text=text)
                    self.treeview.item(item_id, open=True)
                    insert_children(b['branchID'], item_id)

            insert_children(None, root_item)

            def on_tv_select(event=None):
                sel = self.treeview.selection()
                if not sel:
                    self.selected_node_id = None
                    self.modify_btn.config(state="disabled")
                    self.delete_btn.config(state="disabled")
                    return
                node = sel[0]
                self.selected_node_id = node
                if node != "root":
                    self.modify_btn.config(state="normal")
                    self.delete_btn.config(state="normal")
                else:
                    self.modify_btn.config(state="disabled")
                    self.delete_btn.config(state="disabled")

            self.treeview.bind("<<TreeviewSelect>>", on_tv_select)

            def on_tv_right_click(event):
                item = self.treeview.identify_row(event.y)
                if item:
                    self.treeview.selection_set(item)
                    on_tv_select()
                else:
                    self.treeview.selection_remove(self.treeview.selection())
                    self.selected_node_id = None
                    self.modify_btn.config(state="disabled")
                    self.delete_btn.config(state="disabled")

                if self.selected_node_id is None or self.selected_node_id == "root":
                    self.context_menu.entryconfig("Redaguoti šaką", state="disabled")
                    self.context_menu.entryconfig("Pašalinti šaką", state="disabled")
                else:
                    self.context_menu.entryconfig("Redaguoti šaką", state="normal")
                    self.context_menu.entryconfig("Pašalinti šaką", state="normal")

                self.context_menu.tk_popup(event.x_root, event.y_root)
                self.mod_win.after(10, lambda: (self.mod_win.focus_force(), self.mod_win.lift()))

            self.mod_win.after(0, lambda: (self.mod_win.lift(), self.mod_win.focus_force(), self.mod_win.grab_set()))
            self.treeview.bind("<Button-3>", on_tv_right_click)

    def setup_canvas_controls(self):
        if not hasattr(self, "canvas") or self.canvas is None:
            return

        self.canvas.bind("<MouseWheel>", self.on_zoom)
        self.canvas.bind("<Button-1>", self.on_canvas_click)

        self.canvas.bind("<Button-3>", self.show_context_menu_canvas)

        self.canvas.bind("<ButtonPress-2>", self.start_pan)
        self.canvas.bind("<B2-Motion>", self.do_pan)
        self.canvas.bind("<ButtonRelease-2>", self.end_pan)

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
            x1, y1, x2, y2, rect_id, text_id, font_obj, base_size = data
            self.node_positions[node_id][:4] = [x1 + dx, y1 + dy, x2 + dx, y2 + dy]

        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def edit_description(self):
        dlg = treeDescription(self.mod_win, self.temp_tree)
        self.mod_win.wait_window(dlg.subwin)

        if dlg.result == "saved":
            messagebox.showinfo("Sėkmingai", "Aprašymas atnaujintas.")

        self.mod_win.after(0, lambda: (self.mod_win.lift(), self.mod_win.focus_force(), self.mod_win.grab_set()))

    def show_context_menu_canvas(self, event):
        canvas_x = self.canvas.canvasx(event.x)
        canvas_y = self.canvas.canvasy(event.y)
        clicked_node_id = None
        for node_id, (x1, y1, x2, y2, rect_id, text_id, font_obj, base_size) in self.node_positions.items():
            if x1 <= canvas_x <= x2 and y1 <= canvas_y <= y2:
                clicked_node_id = node_id
                break

        if clicked_node_id:
            if self.selected_node_id and self.selected_node_id in self.node_positions:
                prev_rect = self.node_positions[self.selected_node_id][4]
                self.canvas.itemconfig(prev_rect, fill="lightblue")

            new_rect = self.node_positions[clicked_node_id][4]
            self.canvas.itemconfig(new_rect, fill="orange")
            self.selected_node_id = clicked_node_id

            if clicked_node_id != "root":
                self.modify_btn.config(state="normal")
                self.delete_btn.config(state="normal")
            else:
                self.modify_btn.config(state="disabled")
                self.delete_btn.config(state="disabled")
        else:
            self.selected_node_id = None
            self.modify_btn.config(state="disabled")
            self.delete_btn.config(state="disabled")

        if self.selected_node_id is None or self.selected_node_id == "root":
            self.context_menu.entryconfig("Redaguoti šaką", state="disabled")
            self.context_menu.entryconfig("Pašalinti šaką", state="disabled")
        else:
            self.context_menu.entryconfig("Redaguoti šaką", state="normal")
            self.context_menu.entryconfig("Pašalinti šaką", state="normal")

        self.context_menu.tk_popup(event.x_root, event.y_root)
        self.mod_win.after(10, lambda: (self.mod_win.focus_force(), self.mod_win.lift()))



    def right_click_modify_branch(self):
        if self.selected_node_id is None or self.selected_node_id == "root":
            return

        branch = next((b for b in self.temp_tree.branches if b['branchID'] == self.selected_node_id), None)
        if not branch:
            return

        branch_win = branchCreate(self.mod_win, self.temp_tree, self, edit_branch=branch)

        self.mod_win.wait_window(branch_win.mod_win)
        self.refresh_view()
        self.mod_win.grab_set()

    def right_click_delete_branch(self):
        if self.selected_node_id is None or self.selected_node_id == "root":
            return
        to_delete = [self.selected_node_id]

        def collect_children(branch_id):
            for b in self.temp_tree.branches:
                if b['parentID'] == branch_id:
                    to_delete.append(b['branchID'])
                    collect_children(b['branchID'])

        collect_children(self.selected_node_id)
        self.deleted_branches.extend(to_delete)

        self.temp_tree.branches = [b for b in self.temp_tree.branches if b['branchID'] not in to_delete]
        self.selected_node_id = None
        self.refresh_view()

    def end_pan(self, event):
        self._drag_data["x"] = 0
        self._drag_data["y"] = 0

    def on_zoom(self, event):
        factor = 1.0
        if hasattr(event, 'delta'):
            factor = 1.1 if event.delta > 0 else 0.9
        elif event.num == 4:
            factor = 1.1
        elif event.num == 5:
            factor = 0.9

        new_scale = self.scale * factor
        if new_scale < 0.2 or new_scale > 5.0:
            return
        self.scale = new_scale

        mouse_x = self.canvas.canvasx(event.x)
        mouse_y = self.canvas.canvasy(event.y)

        self.canvas.scale("all", mouse_x, mouse_y, factor, factor)

        for node_id, data in self.node_positions.items():
            x1, y1, x2, y2, rect_id, text_id, font_obj, base_size = data
            x1 = mouse_x + (x1 - mouse_x) * factor
            y1 = mouse_y + (y1 - mouse_y) * factor
            x2 = mouse_x + (x2 - mouse_x) * factor
            y2 = mouse_y + (y2 - mouse_y) * factor

            font_obj.configure(size=max(1, int(base_size * self.scale)))
            self.canvas.itemconfig(text_id, font=font_obj)
            self.node_positions[node_id][:4] = [x1, y1, x2, y2]

        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def on_canvas_click(self, event):
        canvas_x = self.canvas.canvasx(event.x)
        canvas_y = self.canvas.canvasy(event.y)
        for node_id, (x1, y1, x2, y2, rect_id, text_id, font_obj, base_size) in self.node_positions.items():
            if x1 <= canvas_x <= x2 and y1 <= canvas_y <= y2:
                if self.selected_node_id:
                    prev_rect = self.node_positions[self.selected_node_id][4]
                    self.canvas.itemconfig(prev_rect, fill="lightblue")
                self.canvas.itemconfig(rect_id, fill="orange")
                self.selected_node_id = node_id

                if node_id != "root":
                    self.modify_btn.config(state="normal")
                    self.delete_btn.config(state="normal")
                else:
                    self.modify_btn.config(state="disabled")
                    self.delete_btn.config(state="disabled")
                break

    def on_close(self):
        self.result = "closed"
        parent = self.mod_win.master
        if isinstance(parent, Toplevel):
            parent.deiconify()
            parent.lift()
            parent.focus_force()
            parent.grab_set()
        self.mod_win.destroy()

    def open_pass(self):
        try:
            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()

            cur.execute("""
                        UPDATE tree
                        SET description = ?, last_modified = datetime('now')
                        WHERE treeID = ?
                    """, (self.temp_tree.description or "", self.tree_id))

            if hasattr(self, 'deleted_branches') and self.deleted_branches:
                cur.execute(
                    f"DELETE FROM branch WHERE branchID IN ({','.join('?' for _ in self.deleted_branches)})",
                    self.deleted_branches
                )

            for b in self.temp_tree.branches:
                if isinstance(b['branchID'], str) and b['branchID'].startswith(f"{self.temp_tree.tempID}_b"):
                    cur.execute("""
                            INSERT INTO branch 
                                (branch_name, price, possibility, tools, parentID, friend, friendID, ownerID)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """, (
                        b['branch_name'], b['price'], b['possible'], b['tool'],
                        b['parentID'], b['requires_friend'], b['required_friend_id'], self.tree_id
                    ))
                else:
                    cur.execute("""
                            UPDATE branch SET
                                branch_name=?, price=?, possibility=?, tools=?,
                                parentID=?, friend=?, friendID=?
                            WHERE branchID=?
                        """, (
                        b['branch_name'], b['price'], b['possible'], b['tool'],
                        b['parentID'], b['requires_friend'], b['required_friend_id'], b['branchID']
                    ))

            conn.commit()
            cur.close()
            conn.close()
            messagebox.showinfo("Sėkmingai", "Medis išsaugotas.")
            self.mod_win.destroy()
            if self.tree_choose_instance:
                self.tree_choose_instance.window.deiconify()
                self.tree_choose_instance.window.lift()
                self.tree_choose_instance.window.focus_force()
                self.tree_choose_instance.window.grab_set()

        except Exception as e:
            messagebox.showerror("Klaida", f"Klaida išsaugant medį: {e}")

    def add_branch(self, parent_node_id=None):
        branch_win = branchCreate(self.mod_win, self.temp_tree, self)

        node_id_to_use = parent_node_id or self.selected_node_id
        if node_id_to_use and node_id_to_use != "root":
            selected_branch = next(
                (b for b in self.temp_tree.branches if b['branchID'] == node_id_to_use), None)
            if selected_branch:
                display_name = f"{selected_branch['branch_name']}"
                branch_win.parent_dropdown.set(display_name)

        self.mod_win.wait_window(branch_win.mod_win)
        self.refresh_view()
        self.mod_win.grab_set()

    def draw_node(self, node_id, text, x, y, min_width=100, min_height=30, fill="lightblue"):
        import textwrap, tkinter.font as font

        wrapped_text = textwrap.fill(text, width=25)
        base_size = 10
        node_font = font.Font(family="Arial", size=max(1, int(base_size * self.scale)))

        lines = wrapped_text.split("\n")
        line_height = node_font.metrics("linespace")
        text_width = max(node_font.measure(line) for line in lines) + 20
        text_height = line_height * len(lines) + 10

        width = max(min_width, text_width)
        height = max(min_height, text_height)

        x1, y1 = x - width / 2, y - height / 2
        x2, y2 = x + width / 2, y + height / 2

        rect = self.canvas.create_rectangle(x1, y1, x2, y2, fill=fill, tags=("node_rect", node_id))
        text_id = self.canvas.create_text(x, y, text=wrapped_text, width=width - 10, font=node_font,
                                          tags=("node_text", node_id))

        self.node_positions[node_id] = [x1, y1, x2, y2, rect, text_id, node_font, base_size]

    def draw_tree(self):
        if not hasattr(self, "canvas") or self.canvas is None or not self.canvas.winfo_exists():
            return
        self.canvas.delete("all")
        self.node_positions = {}

        children_map = {}
        for b in self.temp_tree.branches:
            parent = b['parentID'] or "root"
            children_map.setdefault(parent, []).append(b)

        node_labels = {"root": self.temp_tree.name}
        for b in self.temp_tree.branches:
            label_parts = [b['branch_name']]
            if self.show_price.get():
                label_parts.append(f"Kaina: {b['price']}")
            if self.show_possibility.get():
                label_parts.append(f"Galimybė: {b['possible']}")
            if self.show_tools.get():
                label_parts.append("Reikia įrankio" if b['tool'] else "Nereikia įrankio")
            node_labels[b['branchID']] = " | ".join(label_parts)

        def compute_subtree_width(node_id):
            if node_id not in children_map:
                return 1
            return sum(compute_subtree_width(c['branchID']) for c in children_map[node_id])

        def draw_children(node_id, x_start, y):
            if node_id not in children_map:
                return
            child_x = x_start
            for c in children_map[node_id]:
                cw = compute_subtree_width(c['branchID'])
                width, height = 150, 40
                if c['branchID'] in self.node_positions:
                    x1, y1, x2, y2, *_ = self.node_positions[c['branchID']]
                    width = x2 - x1
                    height = y2 - y1

                c_x = child_x + cw / 2 * (width + 40)
                c_y = y + height + 50

                self.draw_node(c['branchID'], node_labels[c['branchID']], c_x, c_y)


                px1, py1, px2, py2, *_ = self.node_positions[node_id][:4]
                cx1, cy1, cx2, cy2, *_ = self.node_positions[c['branchID']][:4]
                self.canvas.create_line((px1 + px2) / 2, py2, (cx1 + cx2) / 2, cy1, arrow=tk.LAST)

                draw_children(c['branchID'], child_x, c_y)
                child_x += cw * (width + 40)


        total_width = compute_subtree_width("root") * 190
        root_x = max(400, total_width / 2)
        root_y = 50

        self.draw_node("root", self.temp_tree.name, root_x, root_y)

        draw_children("root", root_x - total_width / 2, root_y)

        for b in self.temp_tree.branches:
            if b.get('required_friend_id') and b['required_friend_id'] in self.node_positions:
                x1, y1, x2, y2, rect_id, text_id, fnt, base_size = self.node_positions[b['branchID']]
                fx1, fy1, fx2, fy2, rect_id2, text_id2, fnt2, base_size2 = self.node_positions[b['required_friend_id']]

                node_cx, node_bottom_y = (x1 + x2) / 2, y2
                friend_cx, friend_bottom_y = (fx1 + fx2) / 2, fy2

                mid_y = max(node_bottom_y, friend_bottom_y) + 40
                points = [node_cx, node_bottom_y, (node_cx + friend_cx) / 2, mid_y, friend_cx, friend_bottom_y]

                self.canvas.create_line(points, fill="red", width=2, smooth=True)

                mid_x = (node_cx + friend_cx) / 2
                self.canvas.create_text(mid_x, mid_y - 10, text="ir", fill="black", font=("Arial", 10, "italic"))

    def rename_tree(self):
        new_name = self.new_name_entry.get().strip()
        if not new_name:
            messagebox.showerror("Klaida", "Pavadinimas negali būti tuščias arba tik tarpai.")
            return
        try:
            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()
            cur.execute("SELECT 1 FROM tree WHERE tree_name = ?", (new_name,))
            exists = cur.fetchone() is not None

            if exists:
                messagebox.showerror("Įvesties klaida", "Medis su tokiu pavadinimu jau yra")
                self.mod_win.lift()
                self.mod_win.focus_force()
                self.new_name_entry.delete(0, tk.END)
            else:
                cur.execute("UPDATE tree SET tree_name = ?, last_modified = datetime('now') WHERE treeID = ?", (new_name, self.tree_id))
                conn.commit()
                cur.close()
                conn.close()
                messagebox.showinfo("Sėkmingai", "Pavadinimas pakeistas.")
                self.tree_label.config(text=f"Redaguojamas medis: {new_name}")
                self.refresh_view()
                if self.tree_choose_instance:
                    self.tree_choose_instance.load_trees()
        except Exception as e:
            messagebox.showerror("Klaida", f"Klaida keičiant pavadinimą: {e}")

    def confirm_delete_tree(self):
        answer = messagebox.askyesno("Patvirtinimas", "Ar tikrai norite ištrinti šį medį? Tai pašalins ir jo šakas.")
        if answer:
            try:
                conn = sqlite3.connect(DB_PATH)
                cur = conn.cursor()
                cur.execute("DELETE FROM branch WHERE ownerID = ?", (self.tree_id,))
                cur.execute("DELETE FROM tree WHERE treeID = ?", (self.tree_id,))
                conn.commit()
                cur.close()
                conn.close()
                messagebox.showinfo("Sėkmingai", "Medis ir jo šakos buvo ištrintos.")
                self.mod_win.destroy()
            except Exception as e:
                messagebox.showerror("Klaida", f"Klaida trinant medį: {e}")

    def load_branches(self, tree_id):
        try:
            conn = sqlite3.connect("trees.db")
            cur = conn.cursor()
            cur.execute("SELECT branchID, branch_name FROM branch WHERE ownerID = ?", (tree_id,))
            rows = cur.fetchall()
            self.branch_map = {f"{name} ({branch_id})": branch_id for branch_id, name in rows}
            self.branch_dropdown['values'] = list(self.branch_map.keys())
            cur.close()
            conn.close()
        except Exception as e:
            messagebox.showerror("Klaida", f"Nepavyko užkrauti šakų: {e}")

    def modify_branch(self):
        selected = self.branch_var.get()
        if not selected:
            messagebox.showerror("Klaida", "Pasirinkite šaką")
            return
        branch_id = self.branch_map[selected]
        self.open_branch_modification(branch_id)

    def open_branch_modification(self, branch_id):
        self.mod_window = Toplevel(self.mod_win)
        self.mod_window.title("Šakos modifikavimas")
        self.mod_window.geometry("300x350")
        self.set_modal_behavior(self.mod_window, self.mod_win)
        self.mod_window.grab_set()
        self.mod_window.focus_force()
        try:
            conn = sqlite3.connect("your_database.db")
            cur = conn.cursor()
            cur.execute("SELECT branch_name, price, possibility, tools FROM branch WHERE branchID = ?", (branch_id,))
            result = cur.fetchone()
            (branch_name, price, possibility, tool) = result
            cur.close()
            conn.close()
        except Exception as e:
            messagebox.showerror("Klaida", f"Klaida nuskaitant šaką: {e}")
            return

        name_var = tk.StringVar(value=result[0])
        price_var = tk.StringVar(value=str(result[1]))

        tk.Label(self.mod_window, text="Šakos pavadinimas:").pack(pady=5)
        name_entry = tk.Entry(self.mod_window, textvariable=name_var)
        name_entry.pack(pady=5)

        tk.Label(self.mod_window, text="Kaina:").pack(pady=5)
        price_entry = tk.Entry(self.mod_window, textvariable=price_var)
        price_entry.pack(pady=5)

        tk.Label(self.mod_window, text="Ataka įmanoma/neįmanoma").pack(pady=5)
        possibility_var = tk.BooleanVar(value=bool(possibility))
        possibility_frame = tk.Frame(self.mod_window)
        tk.Radiobutton(possibility_frame, text="Įmanoma", variable=possibility_var, value=True).pack(side="left")
        tk.Radiobutton(possibility_frame, text="Neįmanoma", variable=possibility_var, value=False).pack(side="left")
        possibility_frame.pack()

        tk.Label(self.mod_window, text="Reikia spec. įrankiu").pack(pady=5)
        tool_var = tk.BooleanVar(value=bool(tool))
        tool_frame = tk.Frame(self.mod_window)
        tk.Radiobutton(tool_frame, text="Reikia", variable=tool_var, value=True).pack(side="left")
        tk.Radiobutton(tool_frame, text="Nereikia", variable=tool_var, value=False).pack(side="left")
        tool_frame.pack()

        def save_changes():
            new_name = name_var.get().strip()
            price_input = price_var.get().strip()
            if not new_name:
                messagebox.showerror("Klaida", "Šakos pavadinimas yra privalomas.")
                return

            try:
                new_price = float(price_input)
            except ValueError:
                messagebox.showerror("Klaida", "Atakos kaina turi būti skaičius.")
                return

            try:
                conn = sqlite3.connect("your_database.db")
                cur = conn.cursor()
                cur.execute("""
                    UPDATE branch SET 
                        branch_name = ?, 
                        price = ?,
                        possibility = ?,
                        tools = ?
                    WHERE branchID = ?
                """, (new_name, new_price, int(possibility_var.get()), int(tool_var.get()), branch_id))
                conn.commit()
                cur.close()
                conn.close()
                messagebox.showinfo("Sėkmingai", "Šaka atnaujinta")
                self.mod_window.destroy()
            except Exception as e:
                messagebox.showerror("Klaida", f"Klaida atnaujinant šaką: {e}")

        tk.Button(self.mod_window, text="Išsaugoti", command=save_changes).pack(pady=10)


class branchCreate:
    def __init__(self, master, temp_tree, tree_create_instance, edit_branch=None):
        self.temp_tree = temp_tree
        self.tree_create_instance = tree_create_instance
        self.edit_branch = edit_branch

        self.mod_win = Toplevel(master)
        self.mod_win.title("Šakų kūrimo/modifikavimo langas")
        self.mod_win.geometry("350x510")
        self.mod_win.grab_set()

        self.mod_win.bind("<ButtonPress-2>", lambda e: self.tree_create_instance.start_pan(e))
        self.mod_win.bind("<B2-Motion>", lambda e: self.tree_create_instance.do_pan(e))
        self.mod_win.bind("<ButtonRelease-2>", lambda e: self.tree_create_instance.end_pan(e))

        self.possible = tk.BooleanVar(value=True)
        self.tool = tk.BooleanVar(value=True)
        self.friend = tk.BooleanVar(value=False)

        tk.Label(self.mod_win, text="Pasirinkite tėvinę šaką").pack(pady=(10, 0))

        branches_by_id = {b['branchID']: b for b in self.temp_tree.branches}

        def get_level(branch):
            level = 0
            current = branch
            while current.get('parentID'):
                parent = branches_by_id.get(current['parentID'])
                if not parent:
                    break
                level += 1
                current = parent
            return level

        def get_descendant_ids(branch_id, branches):
            descendants = set()
            children = [b for b in branches if b.get('parentID') == branch_id]
            for child in children:
                descendants.add(child['branchID'])
                descendants.update(get_descendant_ids(child['branchID'], branches))
            return descendants

        invalid_parents = set()
        if self.edit_branch:
            invalid_parents.add(self.edit_branch['branchID'])
            invalid_parents.update(get_descendant_ids(self.edit_branch['branchID'], self.temp_tree.branches))

        from collections import defaultdict
        branches_by_level = defaultdict(list)
        for b in self.temp_tree.branches:
            lvl = get_level(b)
            branches_by_level[lvl].append(b)

        dropdown_values = ["Medžio šaknis"]
        headers = set()
        self.parent_branch_map = {"Medžio šaknis": None}

        for lvl in sorted(branches_by_level.keys()):
            valid_branches = [b for b in branches_by_level[lvl] if b['branchID'] not in invalid_parents]
            if not valid_branches:
                continue

            header = f"---Lygis {lvl}---"
            dropdown_values.append(header)
            headers.add(header)

            for b in valid_branches:
                dropdown_values.append(b['branch_name'])
                self.parent_branch_map[b['branch_name']] = b

        self.parent_dropdown = ttk.Combobox(
            self.mod_win,
            values=dropdown_values,
            state="readonly",
            width=40
        )
        self.parent_dropdown.pack()
        self.parent_dropdown.set("Medžio šaknis")
        self._previous_selection = "Medžio šaknis"

        def on_select(event):
            selection = self.parent_dropdown.get()
            if selection in headers:
                self.parent_dropdown.set(self._previous_selection)
            else:
                self._previous_selection = selection

        self.parent_dropdown.bind("<<ComboboxSelected>>", on_select)

        if self.edit_branch:
            parent_id = self.edit_branch.get('parentID')
            if parent_id:
                parent_branch = branches_by_id.get(parent_id)
                if parent_branch and parent_branch['branchID'] not in invalid_parents:
                    self.parent_dropdown.set(parent_branch['branch_name'])
                    self._previous_selection = parent_branch['branch_name']

        tk.Label(self.mod_win, text="Šakos pavadinimas").pack()
        self.branch_name_var = tk.StringVar()
        self.branch_name_entry = tk.Entry(self.mod_win, width=40, textvariable=self.branch_name_var)
        self.branch_name_entry.pack()

        tk.Label(self.mod_win, text="Atakos kaina").pack()
        self.branch_price_var = tk.StringVar()
        self.branch_price_entry = tk.Entry(self.mod_win, textvariable=self.branch_price_var)
        self.branch_price_entry.pack()

        tk.Label(self.mod_win, text="Ataka įmanoma/neįmanoma").pack(anchor="w", pady=(10, 0))
        tk.Radiobutton(self.mod_win, text="Įmanoma", variable=self.possible, value=True).pack()
        tk.Radiobutton(self.mod_win, text="Neįmanoma", variable=self.possible, value=False).pack()

        tk.Label(self.mod_win, text="Reikia spec. įrankiu").pack(anchor="w", pady=(10, 0))
        tk.Radiobutton(self.mod_win, text="Reikia", variable=self.tool, value=True).pack()
        tk.Radiobutton(self.mod_win, text="Nereikia", variable=self.tool, value=False).pack()

        tk.Label(self.mod_win, text="Ar reikia kito privalomo tikslo").pack(anchor="w", pady=(10, 0))
        tk.Radiobutton(self.mod_win, text="Taip", variable=self.friend, value=True,
                       command=self.toggle_sibling_dropdown).pack()
        tk.Radiobutton(self.mod_win, text="Ne", variable=self.friend, value=False,
                       command=self.toggle_sibling_dropdown).pack()

        self.sibling_label = tk.Label(self.mod_win, text="Pasirinkite privalomą šaką")
        self.sibling_dropdown = ttk.Combobox(self.mod_win, state="readonly", width=40)

        if self.edit_branch:
            self.branch_name_var.set(self.edit_branch['branch_name'])
            self.branch_price_var.set(str(self.edit_branch['price']))
            self.possible.set(bool(self.edit_branch.get('possible')))
            self.tool.set(bool(self.edit_branch.get('tool')))
            requires_friend = self.edit_branch.get('requires_friend') in [True, 't', 1]
            self.friend.set(requires_friend)
            if requires_friend:
                self.toggle_sibling_dropdown()
                friend_id = self.edit_branch.get('required_friend_id')
                if friend_id:
                    friend_branch = next(
                        (b for b in self.temp_tree.branches if b['branchID'] == friend_id),
                        None
                    )
                    if friend_branch:
                        self.sibling_dropdown.set(friend_branch['branch_name'])
        else:
            self.branch_name_var.set("")
            self.branch_price_var.set("0")

        save_btn = tk.Button(self.mod_win, text="Išsaugoti šaką", command=self.save_branch)
        save_btn.pack(pady=10)

    def toggle_sibling_dropdown(self):
        if self.friend.get():
            selected_parent = self.parent_dropdown.get()
            parent_branch = self.parent_branch_map.get(selected_parent)
            parent_id = None if parent_branch is None else parent_branch['branchID']

            sibling_branches = [
                b for b in self.temp_tree.branches
                if b.get('parentID') == parent_id
                   and (not self.edit_branch or b['branchID'] != self.edit_branch['branchID'])
            ]

            self.sibling_dropdown['values'] = [b['branch_name'] for b in sibling_branches]
            if sibling_branches:
                self.sibling_dropdown.set(sibling_branches[0]['branch_name'])
            else:
                self.sibling_dropdown.set("")

            self.sibling_label.pack()
            self.sibling_dropdown.pack()
        else:
            self.sibling_label.pack_forget()
            self.sibling_dropdown.pack_forget()

    def save_branch(self):
        name = self.branch_name_var.get().strip()
        price = self.branch_price_var.get().strip()
        parent_display = self.parent_dropdown.get()

        if not name:
            messagebox.showerror("Klaida", "Šakos pavadinimas yra privalomas.")
            return

        try:
            price = float(price)
        except ValueError:
            messagebox.showerror("Klaida", "Atakos kaina turi būti skaičius.")
            return

        parent_branch = self.parent_branch_map.get(parent_display)
        parent_id = None if parent_branch is None else parent_branch['branchID']

        required_friend_id = None
        if self.friend.get():
            friend_name = self.sibling_dropdown.get()
            friend_branch = next((b for b in self.temp_tree.branches if b['branch_name'] == friend_name), None)
            if friend_branch:
                required_friend_id = friend_branch['branchID']

        branch_data = {
            "branchID": self.edit_branch['branchID'] if self.edit_branch else f"{self.temp_tree.tempID}_b{len(self.temp_tree.branches) + 1}",
            "branch_name": name,
            "price": price,
            "possible": self.possible.get(),
            "tool": self.tool.get(),
            "requires_friend": self.friend.get(),
            "required_friend_id": required_friend_id,
            "parentID": parent_id,
        }

        if self.edit_branch:
            index = self.temp_tree.branches.index(self.edit_branch)
            self.temp_tree.branches[index] = branch_data
            messagebox.showinfo("Sėkmingai", f"Šaka '{name}' atnaujinta.")
        else:
            self.temp_tree.branches.append(branch_data)
            messagebox.showinfo("Sėkmingai", f"Šaka '{name}' pridėta laikinai.")

        if hasattr(self.tree_create_instance, "refresh_view"):
            self.tree_create_instance.mod_win.after(0, self.tree_create_instance.refresh_view)

        self.mod_win.destroy()

class treeDescription:
    def __init__(self, master, temp_tree):
        self.temp_tree = temp_tree
        self.result = None

        self.subwin = Toplevel(master)
        self.subwin.title("Medžio aprašymas")
        self.subwin.geometry("500x300")
        self.subwin.transient(master)
        self.subwin.grab_set()

        tk.Label(self.subwin, text="Aprašymas (neprivaloma):").pack(anchor="w", padx=10, pady=(10, 0))

        self.text = tk.Text(self.subwin, wrap="word", height=10)
        self.text.pack(fill="both", expand=True, padx=10, pady=10)

        if getattr(self.temp_tree, "description", ""):
            self.text.insert("1.0", self.temp_tree.description)

        btns = tk.Frame(self.subwin)
        btns.pack(fill="x", padx=10, pady=(0, 10))
        tk.Button(btns, text="Išsaugoti aprašymą", command=self.save).pack(side="left")
        tk.Button(btns, text="Atšaukti", command=self.subwin.destroy).pack(side="right")

    def save(self):
        desc = self.text.get("1.0", "end-1c").strip()
        self.temp_tree.description = desc
        self.result = "saved"
        self.subwin.destroy()
