import sqlite3
import tkinter as tk
from tkinter import ttk, Toplevel, messagebox

DB_PATH = "trees.db"


class newTreeWindow:
    def __init__(self, master):
        self.master = master
        self.window = Toplevel(master)
        self.window.title("Naujo medžio pavadinimo įvedimas")
        self.window.geometry("320x180")
        self.window.grab_set()
        self.window.focus_force()
        self.window.protocol("WM_DELETE_WINDOW", self.on_close)

        tk.Label(self.window, text="Medžio pavadinimas:").pack(pady=(10, 4))
        self.name_entry = tk.Entry(self.window, width=40)
        self.name_entry.pack(pady=(0, 10))

        button_bar = tk.Frame(self.window)
        button_bar.pack(pady=6)
        tk.Button(button_bar, text="Kurti medį", command=self.open_tree_create).pack(side="left", padx=10)
        tk.Button(button_bar, text="Atgal", command=self.window.destroy).pack(side="left", padx=10)

    def on_close(self):
        self.window.grab_release()
        self.window.destroy()

    def open_tree_create(self):
        tree_name = self.name_entry.get().strip()
        if not tree_name:
            messagebox.showerror("Įvesties klaida", "Prašome įvesti medžio pavadinimą.", parent=self.window)
            self.window.lift()
            self.window.focus_force()
            return

        try:
            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()
            cur.execute("SELECT 1 FROM tree WHERE tree_name = ?;", (tree_name,))
            exists = cur.fetchone() is not None
            cur.close()
            conn.close()
        except Exception as e:
            messagebox.showerror("DB klaida", f"Nepavyko patikrinti medžio pavadinimo:\n{e}", parent=self.window)
            return

        if exists:
            messagebox.showerror("Įvesties klaida", "Toks medžio pavadinimas egzistuoja.", parent=self.window)
            self.window.lift()
            self.window.focus_force()
            self.name_entry.delete(0, tk.END)
        else:
            temp = tempTree(tree_name)
            # Release the grab before withdrawing so the child can set a new grab
            self.window.grab_release()
            self.window.withdraw()

            creator = treeCreate(self.window, temp)
            # Wait until creator closes
            self.window.wait_window(creator.subwin)

            # Return to name entry window and reassert grab (modal)
            self.window.deiconify()
            self.window.lift()
            self.window.focus_force()
            self.window.grab_set()


class tempTree:
    def __init__(self, name):
        self.name = name
        self.tempID = "tempID"
        self.description = ""
        self.branches = []


class treeDescription:
    def __init__(self, master, temp_tree):
        self.temp_tree = temp_tree
        self.result = None

        self.subwin = Toplevel(master)
        self.subwin.title("Medžio aprašymas")
        self.subwin.geometry("500x300")
        self.subwin.grab_set()
        self.subwin.lift()
        self.subwin.focus_force()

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


class treeCreate:
    def __init__(self, master, temp_tree):
        self.temp_tree = temp_tree

        self.subwin = Toplevel(master)
        self.subwin.state("zoomed")
        self.subwin.title("Medžio kūrimas")
        self.subwin.geometry("1000x800")
        self.subwin.grab_set()
        self.subwin.lift()
        self.subwin.focus_force()
        self.result = None
        self.subwin.protocol("WM_DELETE_WINDOW", self.on_close)

        tk.Label(self.subwin, text=f"Kuriamas medis: {self.temp_tree.name}",
                 font=("Arial", 12, "bold")).pack(pady=10)

        # Display mode
        mode_frame = tk.Frame(self.subwin)
        mode_frame.pack(side="top", pady=5)
        tk.Label(mode_frame, text="Rodymas:").pack(side="left")
        self.display_mode = tk.StringVar(value="visual")
        tk.Radiobutton(mode_frame, text="Vaizdus", variable=self.display_mode, value="visual",
                       command=self.refresh_view).pack(side="left", padx=4)
        tk.Radiobutton(mode_frame, text="Sąrašas", variable=self.display_mode, value="list",
                       command=self.refresh_view).pack(side="left", padx=4)

        # Label checkboxes
        checkbox_frame = tk.Frame(self.subwin)
        checkbox_frame.pack(side="top", fill="x", pady=5, padx=10)
        self.show_price = tk.BooleanVar(value=False)
        self.show_possibility = tk.BooleanVar(value=False)
        self.show_tools = tk.BooleanVar(value=False)

        def update_tree_display():
            self.refresh_view()

        tk.Checkbutton(checkbox_frame, text="Rodyti kainą", variable=self.show_price,
                       command=update_tree_display).pack(side="left", padx=5)
        tk.Checkbutton(checkbox_frame, text="Galima/negalima", variable=self.show_possibility,
                       command=update_tree_display).pack(side="left", padx=5)
        tk.Checkbutton(checkbox_frame, text="Reikalingas įrankis", variable=self.show_tools,
                       command=update_tree_display).pack(side="left", padx=5)

        # Display area
        self.display_frame = tk.Frame(self.subwin, bg="white")
        self.display_frame.pack(side="top", fill="both", expand=True, pady=10)

        # Context menu
        self.context_menu = tk.Menu(self.subwin, tearoff=0)
        self.context_menu.add_command(label="Pridėti šaką", command=lambda: self.add_branch(self.selected_node_id))
        self.context_menu.add_command(label="Redaguoti šaką", command=self.right_click_modify_branch)
        self.context_menu.add_command(label="Pašalinti šaką", command=self.right_click_delete_branch)

        # State
        self.node_positions = {}
        self.scale = 1.0
        self._drag_data = {"x": 0, "y": 0}
        self.selected_node_id = None

        # Buttons
        button_frame = tk.Frame(self.subwin)
        button_frame.pack(side="bottom", pady=5)
        self.branch_btn = tk.Button(button_frame, text="Pridėti šaką", command=lambda: self.add_branch())
        self.modify_btn = tk.Button(button_frame, text="Redaguoti šaką", command=self.right_click_modify_branch)
        self.delete_btn = tk.Button(button_frame, text="Pašalinti šaką", command=self.right_click_delete_branch)
        self.desc_btn = tk.Button(button_frame, text="Pridėti aprašymą", command=self.add_description)
        self.save_btn = tk.Button(button_frame, text="Išsaugoti medį", command=self.insert_tree)

        self.modify_btn.config(state="disabled")
        self.delete_btn.config(state="disabled")

        for b in [self.branch_btn, self.modify_btn, self.delete_btn, self.desc_btn, self.save_btn]:
            b.pack(side="left", padx=10)

        # Build initial view
        self.refresh_view()

    # --------------- Utility ---------------
    def reassert_modal(self):
        # Ensure this window stays modal/focused after closing child dialogs
        try:
            self.subwin.grab_set()
            self.subwin.lift()
            self.subwin.focus_force()
        except Exception:
            pass

    # --------------- View management ---------------
    def refresh_view(self):
        # Clear view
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

        else:
            # List view (Treeview)
            tv_container = tk.Frame(self.display_frame)
            tv_container.pack(fill="both", expand=True)

            self.treeview = ttk.Treeview(tv_container)
            vsb = ttk.Scrollbar(tv_container, orient="vertical", command=self.treeview.yview)
            self.treeview.configure(yscrollcommand=vsb.set)
            self.treeview.pack(side="left", fill="both", expand=True)
            vsb.pack(side="right", fill="y")

            # Build children mapping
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
                # Sort by name for stable ordering
                for b in sorted(children_map.get(parent_id, []), key=lambda x: x['branch_name'].lower()):
                    iid = b['branchID']
                    text = label_for(b)
                    item_id = self.treeview.insert(tv_parent, "end", iid=iid, text=text)
                    self.treeview.item(item_id, open=True)
                    insert_children(b['branchID'], item_id)

            insert_children(None, root_item)

            # Selection enables modify/delete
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

            # Right-click context menu on list view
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
                self.reassert_modal()

            self.treeview.bind("<Button-3>", on_tv_right_click)

    # --------------- Canvas controls ---------------
    def setup_canvas_controls(self):
        if not hasattr(self, "canvas") or self.canvas is None:
            return
        # Pan (middle mouse)
        self.canvas.bind("<ButtonPress-2>", self.start_pan)
        self.canvas.bind("<B2-Motion>", self.do_pan)
        self.canvas.bind("<ButtonRelease-2>", self.end_pan)
        # Zoom (mouse wheel)
        self.canvas.bind("<MouseWheel>", self.on_zoom)      # Windows/macOS
        self.canvas.bind("<Button-4>", self.on_zoom)        # Linux scroll up
        self.canvas.bind("<Button-5>", self.on_zoom)        # Linux scroll down
        self._drag_data = {"x": 0, "y": 0}
        self.scale = 1.0

    def start_pan(self, event):
        self._drag_data["x"] = event.x
        self._drag_data["y"] = event.y

    def do_pan(self, event):
        dx = event.x - self._drag_data["x"]
        dy = event.y - self._drag_data["y"]
        self._drag_data["x"] = event.x
        self._drag_data["y"] = event.y
        self.canvas.move("all", dx, dy)
        # Update cached positions
        for node_id, data in self.node_positions.items():
            x1, y1, x2, y2, _, _, _, _ = data
            self.node_positions[node_id][:4] = [x1 + dx, y1 + dy, x2 + dx, y2 + dy]
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def end_pan(self, event):
        self._drag_data["x"] = 0
        self._drag_data["y"] = 0

    def on_zoom(self, event):
        # Determine factor
        factor = 1.0
        if hasattr(event, 'delta') and event.delta != 0:
            factor = 1.1 if event.delta > 0 else 0.9
        elif getattr(event, "num", None) == 4:
            factor = 1.1
        elif getattr(event, "num", None) == 5:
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
        # Update cached positions and font sizes
        for node_id, data in self.node_positions.items():
            x1, y1, x2, y2, _, text_id, font_obj, base_size = data
            x1 = mouse_x + (x1 - mouse_x) * factor
            y1 = mouse_y + (y1 - mouse_y) * factor
            x2 = mouse_x + (x2 - mouse_x) * factor
            y2 = mouse_y + (y2 - mouse_y) * factor
            font_obj.configure(size=max(1, int(base_size * self.scale)))
            self.canvas.itemconfig(text_id, font=font_obj)
            self.node_positions[node_id][:4] = [x1, y1, x2, y2]
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    # --------------- Canvas interactions ---------------
    def show_context_menu_canvas(self, event):
        canvas_x = self.canvas.canvasx(event.x)
        canvas_y = self.canvas.canvasy(event.y)
        clicked_node_id = None
        for node_id, (x1, y1, x2, y2, rect_id, _, _, _) in self.node_positions.items():
            if x1 <= canvas_x <= x2 and y1 <= canvas_y <= y2:
                clicked_node_id = node_id
                break
        if clicked_node_id:
            if self.selected_node_id:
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
        self.reassert_modal()

    def on_canvas_click(self, event):
        canvas_x = self.canvas.canvasx(event.x)
        canvas_y = self.canvas.canvasy(event.y)
        for node_id, (x1, y1, x2, y2, rect_id, _, _, _) in self.node_positions.items():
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

    # --------------- Save/close ---------------
    def on_close(self):
        self.result = "closed"
        # Return modality to parent
        parent = self.subwin.master
        try:
            self.subwin.grab_release()
        except Exception:
            pass
        if isinstance(parent, Toplevel):
            parent.deiconify()
            parent.lift()
            parent.focus_force()
            parent.grab_set()
        self.subwin.destroy()

    def insert_tree(self):
        try:
            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()
            cur.execute("SELECT MAX(CAST(SUBSTR(treeID, 5) AS INTEGER)) FROM tree")
            result = cur.fetchone()
            max_id = result[0] if result and result[0] is not None else 0
            next_id = max_id + 1
            tree_id = f"tree{next_id}"
            cur.execute("""
                INSERT INTO tree (treeID, tree_name, description, created_at, last_modified)
                VALUES (?, ?, ?, datetime('now'), datetime('now'))
            """, (tree_id, self.temp_tree.name, self.temp_tree.description))

            # Map temp IDs to permanent IDs
            branch_id_map = {}
            for i, b in enumerate(self.temp_tree.branches, 1):
                permanent_id = f"{tree_id}_b{i}"
                branch_id_map[b['branchID']] = permanent_id

            # Remap IDs in branches
            for b in self.temp_tree.branches:
                b['branchID'] = branch_id_map[b['branchID']]
                if b['parentID'] is not None:
                    b['parentID'] = branch_id_map.get(b['parentID'])
                if b.get('required_friend_id') is not None:
                    b['required_friend_id'] = branch_id_map.get(b['required_friend_id'])

            # Insert branches
            for b in self.temp_tree.branches:
                cur.execute("""
                    INSERT INTO branch (branchID, ownerID, parentID, branch_name, price, possibility, tools, friend, friendID)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    b['branchID'],
                    tree_id,
                    b['parentID'],
                    b['branch_name'],
                    float(b['price'] or 0),
                    int(bool(b['possible'])),
                    int(bool(b['tool'])),
                    int(bool(b['requires_friend'])),
                    b.get('required_friend_id')
                ))

            conn.commit()
            cur.close()
            conn.close()

            messagebox.showinfo("Sėkmingai", "Medis ir jo šakos išsaugoti sėkmingai", parent=self.subwin)
            self.result = "saved"
            self.on_close()

        except Exception as e:
            messagebox.showerror("Duomenų bazės klaida", str(e), parent=self.subwin)

    # --------------- Branch operations ---------------
    def add_description(self):
        dlg = treeDescription(self.subwin, self.temp_tree)
        self.subwin.wait_window(dlg.subwin)
        self.reassert_modal()

    def right_click_modify_branch(self):
        if self.selected_node_id is None or self.selected_node_id == "root":
            return
        branch = next((b for b in self.temp_tree.branches if b['branchID'] == self.selected_node_id), None)
        if not branch:
            return
        branch_win = branchCreate(self.subwin, self.temp_tree, self, edit_branch=branch)
        self.subwin.wait_window(branch_win.mod_win)
        self.refresh_view()
        self.reassert_modal()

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
        self.temp_tree.branches = [b for b in self.temp_tree.branches if b['branchID'] not in to_delete]
        self.selected_node_id = None
        self.refresh_view()
        self.reassert_modal()

    def add_branch(self, parent_node_id=None):
        branch_win = branchCreate(self.subwin, self.temp_tree, self)
        # Preselect parent if clicked
        node_id_to_use = parent_node_id or self.selected_node_id
        if node_id_to_use and node_id_to_use != "root":
            selected_branch = next((b for b in self.temp_tree.branches if b['branchID'] == node_id_to_use), None)
            if selected_branch:
                branch_win.parent_dropdown.set(selected_branch['branch_name'])
        self.subwin.wait_window(branch_win.mod_win)
        self.refresh_view()
        self.reassert_modal()

    # --------------- Drawing ---------------
    def draw_node(self, node_id, text, x, y, min_width=100, min_height=30, fill="lightblue"):
        import textwrap
        import tkinter.font as tkfont

        wrapped_text = textwrap.fill(text, width=25)
        base_size = 10
        node_font = tkfont.Font(family="Arial", size=int(base_size * self.scale))

        lines = wrapped_text.split("\n")
        line_height = node_font.metrics("linespace")
        text_width = max(node_font.measure(line) for line in lines) + 20
        text_height = line_height * len(lines) + 10

        width = max(min_width, text_width)
        height = max(min_height, text_height)

        x1, y1 = x - width / 2, y - height / 2
        x2, y2 = x + width / 2, y + height / 2

        rect_id = self.canvas.create_rectangle(x1, y1, x2, y2, fill=fill, tags=("node_rect", node_id))
        text_id = self.canvas.create_text(x, y, text=wrapped_text, width=width - 10, font=node_font,
                                          tags=("node_text", node_id))

        self.node_positions[node_id] = [x1, y1, x2, y2, rect_id, text_id, node_font, base_size]

    def draw_tree(self):
        if not hasattr(self, "canvas") or self.canvas is None or not self.canvas.winfo_exists():
            return
        self.canvas.delete("all")
        self.node_positions = {}

        # Build children mapping
        children_map = {}
        for b in self.temp_tree.branches:
            parent = b['parentID'] or "root"
            children_map.setdefault(parent, []).append(b)

        # Labels
        def label_for(b):
            parts = [b['branch_name']]
            if self.show_price.get():
                parts.append(f"Kaina: {b['price']}")
            if self.show_possibility.get():
                parts.append(f"Galimybė: {b['possible']}")
            if self.show_tools.get():
                parts.append("Reikia įrankio" if b['tool'] else "Nereikia įrankio")
            return " | ".join(parts)

        node_labels = {"root": self.temp_tree.name}
        for b in self.temp_tree.branches:
            node_labels[b['branchID']] = label_for(b)

        # Subtree width (slots)
        def compute_subtree_width(node_id):
            if node_id not in children_map:
                return 1
            return sum(compute_subtree_width(c['branchID']) for c in children_map[node_id])

        # Draw children recursively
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

                # Edge
                px1, py1, px2, py2, *_ = self.node_positions[node_id][:4]
                cx1, cy1, cx2, cy2, *_ = self.node_positions[c['branchID']][:4]
                self.canvas.create_line((px1 + px2) / 2, py2, (cx1 + cx2) / 2, cy1, arrow=tk.LAST)

                draw_children(c['branchID'], child_x, c_y)
                child_x += cw * (width + 40)

        total_slots = compute_subtree_width("root")
        total_width = total_slots * 190
        root_x = max(400, total_width / 2)
        root_y = 50

        self.draw_node("root", self.temp_tree.name, root_x, root_y)
        draw_children("root", root_x - total_width / 2, root_y)

        # Friend connections
        for b in self.temp_tree.branches:
            rid = b.get('required_friend_id')
            if rid and rid in self.node_positions and b['branchID'] in self.node_positions:
                x1, y1, x2, y2, *_ = self.node_positions[b['branchID']]
                fx1, fy1, fx2, fy2, *_ = self.node_positions[rid]
                node_cx, node_bottom_y = (x1 + x2) / 2, y2
                friend_cx, friend_bottom_y = (fx1 + fx2) / 2, fy2
                mid_y = max(node_bottom_y, friend_bottom_y) + 40
                points = [node_cx, node_bottom_y, (node_cx + friend_cx) / 2, mid_y, friend_cx, friend_bottom_y]
                self.canvas.create_line(points, fill="red", width=2, smooth=True)
                mid_x = (node_cx + friend_cx) / 2
                self.canvas.create_text(mid_x, mid_y - 10, text="ir", fill="black", font=("Arial", 10, "italic"))


class branchCreate:
    def __init__(self, master, temp_tree, tree_create_instance, edit_branch=None):
        self.temp_tree = temp_tree
        self.tree_create_instance = tree_create_instance
        self.edit_branch = edit_branch

        self.mod_win = Toplevel(master)
        self.mod_win.title("Šakos kūrimas / redagavimas")
        self.mod_win.geometry("380x520")
        self.mod_win.grab_set()
        self.mod_win.lift()
        self.mod_win.focus_force()

        # Middle-mouse panning proxies to main canvas (optional)
        self.mod_win.bind("<ButtonPress-2>", lambda e: self.tree_create_instance.start_pan(e))
        self.mod_win.bind("<B2-Motion>", lambda e: self.tree_create_instance.do_pan(e))
        self.mod_win.bind("<ButtonRelease-2>", lambda e: self.tree_create_instance.end_pan(e))

        self.possible = tk.BooleanVar(value=True)
        self.tool = tk.BooleanVar(value=True)
        self.friend = tk.BooleanVar(value=False)

        tk.Label(self.mod_win, text="Pasirinkite tėvinę šaką").pack(pady=(10, 0))

        # Build parent dropdown
        branches_by_id = {b['branchID']: b for b in self.temp_tree.branches}

        # Group by level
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

        from collections import defaultdict
        branches_by_level = defaultdict(list)
        for b in self.temp_tree.branches:
            branches_by_level[get_level(b)].append(b)

        dropdown_values = ["Medžio šaknis"]
        headers = set()
        self.parent_branch_map = {"Medžio šaknis": None}
        for lvl in sorted(branches_by_level.keys()):
            header = f"---Lygis {lvl}---"
            dropdown_values.append(header)
            headers.add(header)
            for b in branches_by_level[lvl]:
                dropdown_values.append(b['branch_name'])
                self.parent_branch_map[b['branch_name']] = b

        self.parent_dropdown = ttk.Combobox(self.mod_win, values=dropdown_values, state="readonly", width=40)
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
                if parent_branch:
                    self.parent_dropdown.set(parent_branch['branch_name'])
                    self._previous_selection = parent_branch['branch_name']

        # Fields
        tk.Label(self.mod_win, text="Šakos pavadinimas").pack()
        self.branch_name_var = tk.StringVar()
        self.branch_name_entry = tk.Entry(self.mod_win, width=40, textvariable=self.branch_name_var)
        self.branch_name_entry.pack()

        tk.Label(self.mod_win, text="Atakos kaina").pack()
        self.branch_price_var = tk.StringVar(value="0")
        self.branch_price_entry = tk.Entry(self.mod_win, textvariable=self.branch_price_var)
        self.branch_price_entry.pack()

        tk.Label(self.mod_win, text="Ataka įmanoma/neįmanoma").pack(anchor="w", pady=(10, 0))
        tk.Radiobutton(self.mod_win, text="Įmanoma", variable=self.possible, value=True).pack(anchor="w")
        tk.Radiobutton(self.mod_win, text="Neįmanoma", variable=self.possible, value=False).pack(anchor="w")

        tk.Label(self.mod_win, text="Reikia spec. įrankių").pack(anchor="w", pady=(10, 0))
        tk.Radiobutton(self.mod_win, text="Reikia", variable=self.tool, value=True).pack(anchor="w")
        tk.Radiobutton(self.mod_win, text="Nereikia", variable=self.tool, value=False).pack(anchor="w")

        tk.Label(self.mod_win, text="Ar reikia draugo tikslo").pack(anchor="w", pady=(10, 0))
        tk.Radiobutton(self.mod_win, text="Taip", variable=self.friend, value=True,
                       command=self.toggle_sibling_dropdown).pack(anchor="w")
        tk.Radiobutton(self.mod_win, text="Ne", variable=self.friend, value=False,
                       command=self.toggle_sibling_dropdown).pack(anchor="w")

        self.sibling_label = tk.Label(self.mod_win, text="Pasirinkite privalomą šaką")
        self.sibling_dropdown = ttk.Combobox(self.mod_win, state="readonly", width=40)

        if self.edit_branch:
            self.branch_name_var.set(self.edit_branch['branch_name'])
            self.branch_price_var.set(str(self.edit_branch['price']))
            self.possible.set(bool(self.edit_branch.get('possible')))
            self.tool.set(bool(self.edit_branch.get('tool')))
            requires_friend = bool(self.edit_branch.get('requires_friend'))
            self.friend.set(requires_friend)
            if requires_friend:
                self.toggle_sibling_dropdown()
                friend_id = self.edit_branch.get('required_friend_id')
                if friend_id:
                    friend_branch = next((b for b in self.temp_tree.branches if b['branchID'] == friend_id), None)
                    if friend_branch:
                        self.sibling_dropdown.set(friend_branch['branch_name'])

        tk.Button(self.mod_win, text="Išsaugoti šaką", command=self.save_branch).pack(pady=10)

    def toggle_sibling_dropdown(self):
        if self.friend.get():
            selected_parent = self.parent_dropdown.get()
            parent_branch = self.parent_branch_map.get(selected_parent)
            parent_id = None if parent_branch is None else parent_branch['branchID']
            sibling_names = [b['branch_name'] for b in self.temp_tree.branches if (b.get('parentID') == parent_id)]
            self.sibling_dropdown['values'] = sibling_names
            if sibling_names:
                self.sibling_dropdown.set(sibling_names[0])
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
            messagebox.showerror("Klaida", "Šakos pavadinimas yra privalomas.", parent=self.mod_win)
            return

        try:
            price = float(price)
        except ValueError:
            messagebox.showerror("Klaida", "Atakos kaina turi būti skaičius.", parent=self.mod_win)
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
            messagebox.showinfo("Sėkmingai", f"Šaka '{name}' atnaujinta.", parent=self.mod_win)
        else:
            self.temp_tree.branches.append(branch_data)
            messagebox.showinfo("Sėkmingai", f"Šaka '{name}' pridėta laikinai.", parent=self.mod_win)

        # Close dialog; parent (treeCreate) will reassert modal after wait_window returns
        self.mod_win.destroy()
