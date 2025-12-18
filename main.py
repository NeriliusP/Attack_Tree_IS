import sqlite3
import tkinter as tk

from tkinter import ttk
from new_tree import newTreeWindow
from vis_tree import visTreeWindow
from copy_tree import copyTreeWindow
from mod_tree import treeChoose
from report_tree import ReportWindow


conn = sqlite3.connect("trees.db")
conn.execute("PRAGMA foreign_keys = ON;")
cur = conn.cursor()


create_tree_table = """
CREATE TABLE IF NOT EXISTS tree (
    treeID TEXT PRIMARY KEY,
    tree_name TEXT UNIQUE NOT NULL,
    description TEXT,
    created_at TEXT DEFAULT (datetime('now')),
    last_modified TEXT
);
"""

create_branch_table = """
CREATE TABLE IF NOT EXISTS branch (
    branchID TEXT PRIMARY KEY,
    ownerID TEXT,
    parentID TEXT,
    branch_name TEXT,
    price REAL,
    possibility INTEGER,
    tools INTEGER,
    friend INTEGER,
    friendID TEXT,
    FOREIGN KEY(ownerID) REFERENCES tree(treeID),
    FOREIGN KEY(parentID) REFERENCES branch(branchID),
    FOREIGN KEY(friendID) REFERENCES branch(branchID)
);
"""

cur.execute(create_tree_table)
cur.execute(create_branch_table)
conn.commit()

def open_new_tree_window():
    modal = newTreeWindow(root)
    root.wait_window(modal.window)
    root.event_generate("<<TreesChanged>>")

def open_tree_visual_window():
    modal = visTreeWindow(root)
    root.wait_window(modal.window)
    root.event_generate("<<TreesChanged>>")

def open_copy_tree_window():
    modal = copyTreeWindow(root)
    root.wait_window(modal.window)
    root.event_generate("<<TreesChanged>>")

def open_mod_tree_window():
    modal = treeChoose(root)
    root.wait_window(modal.window)
    root.event_generate("<<TreesChanged>>")

def open_report_window():
    modal = ReportWindow(root)
    root.wait_window(modal.win)
    root.event_generate("<<TreesChanged>>")


if __name__ == "__main__":
    root = tk.Tk()
    root.title("Grėsmių medžių modeliavimo IS")
    root.geometry("500x300")
    root.state("zoomed")

    table_frame = ttk.Frame(root)
    table_frame.pack(fill="both", expand=True, padx=8, pady=8)

    columns = ("tree_name", "description", "created_at", "last_modified")
    treeview = ttk.Treeview(table_frame, columns=columns, show="headings")

    treeview.heading("tree_name", text="Medžio pavadinimas")
    treeview.heading("description", text="Aprašymas")
    treeview.heading("created_at", text="Sukurta")
    treeview.heading("last_modified", text="Paskutinį kartą mofifikuota")

    treeview.column("tree_name", width=240, anchor="w")
    treeview.column("description", width=320, anchor="w")
    treeview.column("created_at", width=160, anchor="center")
    treeview.column("last_modified", width=160, anchor="center")

    vsb = ttk.Scrollbar(table_frame, orient="vertical", command=treeview.yview)
    hsb = ttk.Scrollbar(table_frame, orient="horizontal", command=treeview.xview)
    treeview.configure(yscroll=vsb.set, xscroll=hsb.set)

    treeview.grid(row=0, column=0, sticky="nsew")
    vsb.grid(row=0, column=1, sticky="ns")
    hsb.grid(row=1, column=0, sticky="ew")
    table_frame.grid_rowconfigure(0, weight=1)
    table_frame.grid_columnconfigure(0, weight=1)

    def load_trees():
        for iid in treeview.get_children():
            treeview.delete(iid)
        c = conn.cursor()
        c.execute("""
            SELECT tree_name,
                   COALESCE(description, ''),
                   COALESCE(created_at, ''),
                   COALESCE(last_modified, '')
            FROM tree
            ORDER BY created_at DESC, tree_name;
        """)
        for row in c.fetchall():
            treeview.insert("", "end", values=row)
        c.close()

    load_trees()

    root.bind("<<TreesChanged>>", lambda e: load_trees(), add="+")

    btn_bar = tk.Frame(root)
    btn_bar.pack(side="top", pady=5)

    tk.Button(btn_bar, text="Naujo medžio pridėjimas", command=open_new_tree_window).pack(side="left", padx=20)
    tk.Button(btn_bar, text="Medžio vaizdavimas", command=open_tree_visual_window).pack(side="left", padx=20)
    tk.Button(btn_bar, text="Medžio Kopijavimas", command=open_copy_tree_window).pack(side="left", padx=20)
    tk.Button(btn_bar, text="Medžio Modifikavimas", command=open_mod_tree_window).pack(side="left", padx=20)
    tk.Button(btn_bar, text="Generuoti Medžio ataskaitą", command=open_report_window).pack(side="left", padx=20)

    root.mainloop()

cur.close()
conn.close()