# report_tree.py
# Standalone module to generate and display a tree report.
# Attacks are first-level branches (children of root/None).
# For each attack, the cheapest path down its subtree is computed.
# If any node requires a friend, the friend's cheapest subpath is added.
# Feasibility requires the whole path (including friends) to be possible.
# Needs-tools is true if any node or friend path needs tools.
# The tree list section is numbered (1, 1.1, 1.2.1, …) and shows only names.
# For specific attacks (cheapest, etc.), paths are shown with dashes; for the cheapest attack, each step shows its individual price.

import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, Toplevel

DEFAULT_DB_PATH = "trees.db"


# ------------- Data access -------------

def fetch_tree_list(db_path=DEFAULT_DB_PATH):
    try:
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute("SELECT treeID, tree_name FROM tree ORDER BY tree_name")
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return rows  # [(treeID, tree_name), ...]
    except Exception as e:
        messagebox.showerror("Klaida", f"Nepavyko užkrauti medžių: {e}")
        return []


def fetch_tree_and_branches(tree_id, db_path=DEFAULT_DB_PATH):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT tree_name FROM tree WHERE treeID = ?", (tree_id,))
    row = cur.fetchone()
    tree_name = row[0] if row else f"Medis {tree_id}"

    cur.execute("""
        SELECT branchID, parentID, branch_name, price, possibility, tools, friend, friendID
        FROM branch
        WHERE ownerID = ?
        ORDER BY branchID
    """, (tree_id,))
    branches = []
    for r in cur.fetchall():
        parent_id = r[1] if r[1] not in ("", 0) else None
        branches.append({
            "branchID": r[0],
            "parentID": parent_id,
            "branch_name": r[2],
            "price": float(r[3] or 0),
            "possible": bool(r[4]),
            "tool": bool(r[5]),
            "requires_friend": bool(r[6]),
            "required_friend_id": r[7]
        })
    cur.close()
    conn.close()
    return tree_name, branches


# ------------- Computation core -------------

def build_indexes(branches):
    by_id = {b["branchID"]: b for b in branches}
    children_map = {}
    for b in branches:
        parent = b.get("parentID") or None
        children_map.setdefault(parent, []).append(b["branchID"])
    return by_id, children_map


def cheapest_subpath(node_id, by_id, children_map, memo, stack):
    """
    Returns a dict that summarizes the cheapest subpath starting at node_id:
      {
        'price': float,
        'possible': bool,
        'needs_tools': bool,
        'path_ids': [node_id, ...],           # main path IDs
        'friend_subpaths': [same dict, ...]   # friend paths included for nodes along the main path
      }
    Feasible only if the node and all chosen subpaths are possible.
    """
    if node_id in memo:
        return memo[node_id]
    if node_id in stack:
        # Cycle guard: mark as impossible
        res = {'price': 0.0, 'possible': False, 'needs_tools': False,
               'path_ids': [node_id], 'friend_subpaths': []}
        memo[node_id] = res
        return res

    stack.add(node_id)
    node = by_id.get(node_id)
    if not node:
        res = {'price': 0.0, 'possible': False, 'needs_tools': False,
               'path_ids': [node_id], 'friend_subpaths': []}
        memo[node_id] = res
        stack.remove(node_id)
        return res

    base_price = float(node.get("price") or 0.0)
    possible = bool(node.get("possible"))
    needs_tools = bool(node.get("tool"))
    path_ids = [node_id]
    friend_subpaths = []

    # Cheapest child continuation (if any)
    children = children_map.get(node_id, [])
    if children:
        best_child = None
        for cid in children:
            sub = cheapest_subpath(cid, by_id, children_map, memo, stack)
            if not sub["possible"]:
                continue
            if best_child is None or sub["price"] < best_child["price"]:
                best_child = sub
        if best_child is None:
            possible = False
        else:
            base_price += best_child["price"]
            possible = possible and best_child["possible"]
            needs_tools = needs_tools or best_child["needs_tools"]
            path_ids.extend(best_child["path_ids"])
            friend_subpaths.extend(best_child["friend_subpaths"])

    # Required friend for this node (add their cheapest subpath)
    if node.get("requires_friend"):
        fid = node.get("required_friend_id")
        if not fid or fid not in by_id:
            possible = False
        else:
            friend = cheapest_subpath(fid, by_id, children_map, memo, stack)
            base_price += friend["price"]
            possible = possible and friend["possible"]
            needs_tools = needs_tools or friend["needs_tools"]
            friend_subpaths.append(friend)

    res = {
        'price': base_price,
        'possible': possible,
        'needs_tools': needs_tools,
        'path_ids': path_ids,
        'friend_subpaths': friend_subpaths
    }
    memo[node_id] = res
    stack.remove(node_id)
    return res


def summarize_attack(root_child_id, by_id, children_map):
    memo = {}
    sub = cheapest_subpath(root_child_id, by_id, children_map, memo, set())
    return {
        'attack_id': root_child_id,
        'attack_name': by_id[root_child_id]["branch_name"],
        'price': sub['price'],
        'possible': sub['possible'],
        'needs_tools': sub['needs_tools'],
        'path_ids': sub['path_ids'],
        'friend_subpaths': sub['friend_subpaths']  # each has path_ids, etc.
    }


# ------------- Formatting -------------

def build_numbered_tree_list_text(tree_name, branches):
    """
    Build a numbered hierarchical list of the whole tree:
    1 Attack A
       1.1 Sub A1
       1.2 Sub A2
    2 Attack B
       2.1 ...
    Only shows names (no prices/properties).
    """
    by_id, children_map = build_indexes(branches)
    lines = []
    lines.append(f"Medis: {tree_name}")

    def walk(parent_id, prefix):
        children = children_map.get(parent_id, [])
        # Sort by name for stable order
        children = sorted(children, key=lambda bid: by_id[bid]["branch_name"].lower())
        for idx, bid in enumerate(children, 1):
            number_seq = prefix + [str(idx)]
            number_str = ".".join(number_seq)
            indent = "   " * (len(number_seq) - 1)  # 3 spaces per level like example
            name = by_id[bid]["branch_name"]
            lines.append(f"{indent}{number_str} {name}")
            walk(bid, number_seq)

    # Start from root (None) with empty prefix
    walk(None, [])
    return "\n".join(lines)


def format_path_dashed(path_ids, by_id, show_prices=False):
    """
    Dash-formatted path:
    - Attack A
       - Sub A1
       - Sub A2
    If show_prices=True, each line shows node price: "- Name (kaina: X.YY)".
    """
    lines = []
    for level, bid in enumerate(path_ids, 1):
        indent = "   " * (level - 1)
        node = by_id.get(bid, {})
        name = node.get("branch_name", "?")
        if show_prices:
            price = float(node.get("price") or 0.0)
            lines.append(f"{indent}- {name} (kaina: {price:.2f})")
        else:
            lines.append(f"{indent}- {name}")
    return "\n".join(lines)


def format_attack_paths_dashed(attack_summary, by_id, show_prices_for_main=False):
    """
    Build a clean, dashed display for an attack's main path and its friend subpaths.
    For the cheapest attack section, set show_prices_for_main=True to show per-node prices.
    """
    sections = []
    # Main path
    main = format_path_dashed(attack_summary['path_ids'], by_id, show_prices=show_prices_for_main)
    sections.append("Kelias:\n" + main)
    # Friend paths
    for i, fr in enumerate(attack_summary['friend_subpaths'], 1):
        fp = format_path_dashed(fr['path_ids'], by_id, show_prices=False)
        sections.append(f"Draugo kelias {i}:\n{fp}")
    return "\n".join(sections)


# ------------- Report text builder -------------

def build_attack_report_text(tree_name, branches, options):
    """
    options: dict of booleans for sections
      {
        'include_tree_list': bool,
        'include_cheapest_any': bool,
        'include_cheapest_no_tools': bool,
        'include_cheapest_with_tools': bool,
        'include_all_possible': bool,
        'include_top5': bool
      }
    """
    by_id, children_map = build_indexes(branches)
    first_level_ids = children_map.get(None, [])
    attacks = [summarize_attack(rid, by_id, children_map) for rid in first_level_ids]
    possible_attacks = [a for a in attacks if a['possible']]

    lines = []
    lines.append(f"Medžio ataskaita: {tree_name}")
    lines.append("")

    if options.get('include_tree_list'):
        lines.append("Medžio sąrašas:")
        lines.append(build_numbered_tree_list_text(tree_name, branches))
        lines.append("")

    if options.get('include_cheapest_any'):
        if possible_attacks:
            cheapest_any = min(possible_attacks, key=lambda a: a['price'])
            lines.append("Pigiausia ataka, kuria įmanoma padaryti:")
            lines.append(f"  {cheapest_any['attack_name']} | Bendra kaina: {cheapest_any['price']:.2f} | Įrankiai: {'Taip' if cheapest_any['needs_tools'] else 'Ne'}")
            # Show dashed path and per-node prices for the cheapest attack
            lines.append(format_attack_paths_dashed(cheapest_any, by_id, show_prices_for_main=True))
        else:
            lines.append("Pigiausia ataka, kuria įmanoma padaryti: nėra.")
        lines.append("")

    if options.get('include_cheapest_no_tools'):
        no_tools = [a for a in possible_attacks if not a['needs_tools']]
        if no_tools:
            cheapest_no = min(no_tools, key=lambda a: a['price'])
            lines.append("Pigiausia ataka be įrankių, kuria įmanoma padaryti:")
            lines.append(f"  {cheapest_no['attack_name']} | Bendra kaina: {cheapest_no['price']:.2f} | Įrankiai: Ne")
            lines.append(format_attack_paths_dashed(cheapest_no, by_id, show_prices_for_main=False))
        else:
            lines.append("Pigiausia ataka be įrankių, kuria įmanoma padaryti: nėra.")
        lines.append("")

    if options.get('include_cheapest_with_tools'):
        with_tools = [a for a in possible_attacks if a['needs_tools']]
        if with_tools:
            cheapest_with = min(with_tools, key=lambda a: a['price'])
            lines.append("Pigiausia ataka su įrankiais, kuria įmanoma padaryti:")
            lines.append(f"  {cheapest_with['attack_name']} | Bendra kaina: {cheapest_with['price']:.2f} | Įrankiai: Taip")
            lines.append(format_attack_paths_dashed(cheapest_with, by_id, show_prices_for_main=False))
        else:
            lines.append("Pigiausia ataka su įrankiais, kuria įmanoma padaryti: nėra.")
        lines.append("")

    if options.get('include_all_possible'):
        lines.append("Visos įmanomos atakos:")
        if possible_attacks:
            for a in sorted(possible_attacks, key=lambda x: x['attack_name'].lower()):
                lines.append(f"  {a['attack_name']} | Bendra kaina: {a['price']:.2f} | Įrankiai: {'Taip' if a['needs_tools'] else 'Ne'}")
                lines.append(format_attack_paths_dashed(a, by_id, show_prices_for_main=False))
                lines.append("")  # spacing between attacks
        else:
            lines.append("  Nėra įmanomų atakų.")
        lines.append("")

    return "\n".join(lines)


# ------------- Report window -------------

class ReportWindow:
    def __init__(self, master, db_path=DEFAULT_DB_PATH):
        self.db_path = db_path
        self.win = Toplevel(master)
        self.win.title("Medžio ataskaita")
        self.win.geometry("900x600")
        self.win.transient(master)
        self.win.grab_set()
        self.win.focus_force()

        # Tree chooser
        top = tk.Frame(self.win)
        top.pack(fill="x", padx=10, pady=10)
        tk.Label(top, text="Pasirinkite medį:").pack(side="left")
        self.tree_var = tk.StringVar()
        self.tree_combo = ttk.Combobox(top, textvariable=self.tree_var, state="readonly", width=40)
        self.tree_combo.pack(side="left", padx=8)
        self.tree_map = {}  # name -> treeID
        self.load_trees()

        # Options
        opts = tk.LabelFrame(self.win, text="Įtraukti sekcijas")
        opts.pack(fill="x", padx=10, pady=10)
        self.opt_tree_list = tk.BooleanVar(value=True)
        self.opt_cheapest_any = tk.BooleanVar(value=True)
        self.opt_cheapest_no_tools = tk.BooleanVar(value=True)
        self.opt_cheapest_with_tools = tk.BooleanVar(value=False)
        self.opt_all_possible = tk.BooleanVar(value=True)
        tk.Checkbutton(opts, text="Medžio sąrašas", variable=self.opt_tree_list).pack(anchor="w")
        tk.Checkbutton(opts, text="Pigiausia ataka", variable=self.opt_cheapest_any).pack(anchor="w")
        tk.Checkbutton(opts, text="Pigiausia be įrankių", variable=self.opt_cheapest_no_tools).pack(anchor="w")
        tk.Checkbutton(opts, text="Pigiausia su įrankiais", variable=self.opt_cheapest_with_tools).pack(anchor="w")
        tk.Checkbutton(opts, text="Visos įmanomos atakos", variable=self.opt_all_possible).pack(anchor="w")

        # Buttons
        btns = tk.Frame(self.win)
        btns.pack(fill="x", padx=10, pady=6)
        tk.Button(btns, text="Generuoti ataskaitą", command=self.generate_report).pack(side="left")
        tk.Button(btns, text="Išsaugoti kaip...", command=self.save_report).pack(side="left", padx=6)
        tk.Button(btns, text="Uždaryti", command=self.win.destroy).pack(side="right")

        # Report text area
        area = tk.Frame(self.win)
        area.pack(fill="both", expand=True, padx=10, pady=10)
        self.txt = tk.Text(area, wrap="word")
        self.txt.pack(side="left", fill="both", expand=True)
        sb = tk.Scrollbar(area, orient="vertical", command=self.txt.yview)
        sb.pack(side="right", fill="y")
        self.txt.configure(yscrollcommand=sb.set)

        self.current_report = ""
        self.win.bind("<Escape>", lambda e: self.win.destroy())

    def load_trees(self):
        rows = fetch_tree_list(self.db_path)
        names = [row[1] for row in rows]
        self.tree_map = {row[1]: row[0] for row in rows}
        self.tree_combo["values"] = names
        if names:
            self.tree_combo.set(names[0])

    def generate_report(self):
        name = self.tree_var.get()
        if not name or name not in self.tree_map:
            messagebox.showerror("Klaida", "Pasirinkite medį.", parent=self.win)
            return
        tree_id = self.tree_map[name]
        try:
            tree_name, branches = fetch_tree_and_branches(tree_id, db_path=self.db_path)
        except Exception as e:
            messagebox.showerror("Klaida", f"Nepavyko nuskaityti medžio:\n{e}", parent=self.win)
            return

        options = {
            'include_tree_list': self.opt_tree_list.get(),
            'include_cheapest_any': self.opt_cheapest_any.get(),
            'include_cheapest_no_tools': self.opt_cheapest_no_tools.get(),
            'include_cheapest_with_tools': self.opt_cheapest_with_tools.get(),
            'include_all_possible': self.opt_all_possible.get(),
        }
        try:
            report = build_attack_report_text(tree_name, branches, options)
        except Exception as e:
            messagebox.showerror("Klaida", f"Nepavyko sugeneruoti ataskaitos:\n{e}", parent=self.win)
            return

        self.current_report = report
        self.txt.config(state="normal")
        self.txt.delete("1.0", "end")
        self.txt.insert("1.0", report)
        self.txt.config(state="disabled")

    def save_report(self):
        if not self.current_report:
            messagebox.showerror("Klaida", "Pirma sugeneruokite ataskaitą.", parent=self.win)
            return
        path = filedialog.asksaveasfilename(
            parent=self.win, defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.current_report)
            messagebox.showinfo("Išsaugota", f"Ataskaita išsaugota:\n{path}", parent=self.win)
        except Exception as e:
            messagebox.showerror("Klaida", f"Nepavyko išsaugoti:\n{e}", parent=self.win)
