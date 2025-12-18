import sqlite3
import tkinter as tk
from tkinter import ttk, Toplevel, messagebox

DB_PATH = "trees.db"

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


class copyTreeWindow:
    def __init__(self, master):
        self.window = Toplevel(master)
        self.window.title("Pasirinkite medį")
        self.window.geometry("400x200")
        self.window.grab_set()
        self.window.focus_force()
        ttk.Label(self.window, text="Pasirinkite medį, kurį norite kopijuoti:").pack(pady=10)

        self.tree_var = tk.StringVar()
        self.tree_dropdown = ttk.Combobox(self.window, textvariable=self.tree_var, state="readonly", width=45)
        self.tree_dropdown.pack(pady=5)

        self.load_trees()

        copy_button = ttk.Button(self.window, text="Kopijuoti pasirinktą medį", command=self.open_copy_window)
        copy_button.pack(pady=20)

    def load_trees(self):
        try:
            conn = get_conn()
            cur = conn.cursor()

            cur.execute("SELECT treeID, tree_name FROM tree")
            rows = cur.fetchall()

            self.tree_map = {row["tree_name"]: row["treeID"] for row in rows}
            self.tree_dropdown['values'] = list(self.tree_map.keys())

            conn.close()

        except Exception as e:
            messagebox.showerror("Klaida", f"Nepavyko užkrauti medžių: {e}")

    def open_copy_window(self):
        selected = self.tree_var.get()
        if not selected:
            messagebox.showerror("Klaida", "Pasirinkite medį iš sąrašo.")
            return

        self.window.grab_release()
        source_tree_id = self.tree_map[selected]
        renameCopyWindow(self.window, source_tree_id)



class renameCopyWindow:
    def __init__(self, master, source_tree):
        self.master = master
        self.subwin = Toplevel(master)
        self.source_tree_id = source_tree

        self.subwin.title("Medžio kopijavimas")
        self.subwin.geometry("300x200")
        self.subwin.grab_set()
        self.subwin.focus_force()
        self.subwin.protocol("WM_DELETE_WINDOW", self.on_close)

        tk.Label(self.subwin, text="Medžio kopijos pavadinimas: ").pack()
        self.name_entry = tk.Entry(self.subwin, width=45)
        self.name_entry.pack()

        save_button = ttk.Button(self.subwin, text="Išsaugoti kopija", command=self.treeCopy)
        save_button.pack(pady=20)

    def on_close(self):
        self.subwin.grab_release()
        self.master.grab_set()
        self.subwin.destroy()

    def treeCopy(self):
        tree_name = self.name_entry.get().strip()
        if not tree_name:
            messagebox.showerror("Įvesties klaida", "Prašome įvesti medžio pavadinimą.")
            self.subwin.lift()
            self.subwin.focus_force()
            return

        conn = get_conn()
        cur = conn.cursor()

        cur.execute("SELECT 1 FROM tree WHERE tree_name = ?;", (tree_name,))
        if cur.fetchone():
            messagebox.showerror("Įvesties klaida", "Medis su tokiu pavadinimu jau yra")
            self.subwin.lift()
            self.subwin.focus_force()
            self.name_entry.delete(0, tk.END)
            conn.close()
            return

        src = cur.execute("""
                SELECT description, created_at, last_modified
                FROM tree
                WHERE treeID = ?;
            """, (self.source_tree_id,)).fetchone()
        if src is None:
            messagebox.showerror("Klaida", "Šaltinio medis nerastas.")
            conn.close()
            return

        src_desc = src["description"]

        cur.execute("SELECT treeID FROM tree WHERE treeID LIKE 'tree%'")
        ids = [int(row["treeID"][4:]) for row in cur.fetchall() if row["treeID"][4:].isdigit()]
        next_num = max(ids) + 1 if ids else 1

        new_tree_id = f"tree{next_num}"

        cur.execute("""
               INSERT INTO tree (treeID, tree_name, description, created_at, last_modified)
               VALUES (?, ?, ?, datetime('now'), datetime('now'));
           """, (new_tree_id, tree_name, src_desc))

        cur.execute("""
            SELECT branchID, parentID, branch_name, friendID, price, possibility, tools
            FROM branch WHERE ownerID = ?;
        """, (self.source_tree_id,))
        branches = cur.fetchall()

        id_map = {row["branchID"]: f"{new_tree_id}_b{i}" for i, row in enumerate(branches)}

        for i, row in enumerate(branches):
            new_branch_id = id_map[row["branchID"]]
            new_parent_id = id_map.get(row["parentID"])
            new_friend_id = id_map.get(row["friendID"])

            cur.execute("""
                INSERT INTO branch (branchID, ownerID, parentID, branch_name, friendID, price, possibility, tools)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                new_branch_id,
                new_tree_id,
                new_parent_id,
                row["branch_name"],
                new_friend_id,
                row["price"],
                row["possibility"],
                row["tools"]
            ))

        conn.commit()
        conn.close()

        messagebox.showinfo("Sėkmė", f"Medis '{tree_name}' buvo sėkmingai nukopijuotas.")
        self.subwin.destroy()