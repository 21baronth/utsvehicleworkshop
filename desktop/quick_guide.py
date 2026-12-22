"""Non-modal Windows help. Opening the guide never touches the project."""
import os
import tkinter as tk
from tkinter import messagebox, ttk
import webbrowser

from guide_books import SITE, book_folder, books, matches_revision
from workspace import ACCENT, PANEL


STEPS = (
    ('Import the body',
     'If prompted at startup, select UnderTheSandREDUX-WindowsNoEditor.pak in the game’s '
     'UnderTheSandREDUX/Content/Paks folder. Choose Vehicle base, select Body and click '
     '+ Import model or ZIP. Check Orientation in Parts.'),
    ('Fit the wheels and panels',
     'Use Frame → Fit wheel arches and check the side view. For a model with separate parts, '
     'use Object Manager to assign doors, glass and the hatch. In Auto Assemble, use Preserve '
     'positions for parts that already line up or Smart fit for loose panels.'),
    ('Cut and test moving parts',
     'Use Fit → Trace for panels joined to the body. With Whole panel on, right-drag to orbit '
     'and mark both sides of each fold. Check the teal faces before Apply cut. Test the sliders '
     'in Move, then use Check body clearance.'),
    ('Position the equipment',
     'Use Edit engine bay, Edit interior and Add trunk lining to fit the compartments. '
     'In Sockets, select a mount, enable Show item preview and click Frame item. '
     'Use Orbit point to check the fit from another angle.'),
    ('Fill gaps with Panel Builder',
     'Hide moving parts to see inside the trunk. Trace the rim or use Find openings and '
     'Fill selected. Attach stationary lining to Body and lid backing to Trunk. Check '
     'the swing in Move. Enable Collision only where you want a physical barrier.'),
    ('Review the finished vehicle',
     'Use Material Manager to check finishes and textures. Inspect the automatic boxes in '
     'Collision Workshop, especially around openings. In Tune, choose a handling profile, '
     'click Apply profile and check Live tire clearance. Check Full build before exporting. '
     'Click Save project and keep the source files in place. Windows .utsvehicle projects '
     'refer to those files.'),
    ('Vehicle Book registration',
     'Each export includes a Vehicle Book listing. In Build, set an optional display name, '
     'author, version and spawn distance. Clear Allow Add to Discovered for a spawn-only listing. '
     'Keep the vehicle ID when updating a mod. With a compatible Vehicle Book installed, '
     'restart the game and open the book on foot. The vehicle works without the book too.'),
    ('Export and test safely',
     'In Build, choose Clean game or Installed mods to match your installation. '
     'Click Export PAK and save outside the game folder. Back up your save and close the '
     'game before copying the new _P.pak into UnderTheSandREDUX/Content/Paks. '
     'Load a test save and use your shortcut on foot (Ctrl + F7 by default).'),
)


def open_book(parent, href):
    folder = book_folder()
    name, revision = href.split('?rev=')
    for local in (folder / 'docs' / name, folder / name):
        try:
            if local.is_file() and matches_revision(local, revision):
                if hasattr(os, 'startfile'):
                    os.startfile(local)
                    return
                if webbrowser.open(local.as_uri(), new=2):
                    return
        except (OSError, webbrowser.Error):
            continue
    try:
        if webbrowser.open(SITE + href, new=2):
            return
    except (OSError, webbrowser.Error):
        pass
    messagebox.showerror('Quick guide', 'Could not open the PDF. Open this link in a browser instead.\n\n'
                         + SITE + href, parent=parent)


def thumbnail(parent, path, height):
    try:
        from PIL import Image, ImageTk
    except ImportError:
        # Both cover originals are 800 px tall. Tk also supports PNG without Pillow.
        image = tk.PhotoImage(master=parent, file=str(path))
        return image.subsample(max(1, round(image.height() / height)))
    with Image.open(path) as image:
        image.thumbnail((2 * height, height), getattr(Image, 'Resampling', Image).LANCZOS)
        return ImageTk.PhotoImage(image, master=parent)


def show(root):
    existing = root.children.get('quick_guide')
    if existing is not None:
        existing.deiconify()
        existing.lift()
        existing.focus_set()
        return
    folder = book_folder()
    links = list(books(folder))
    window = tk.Toplevel(root, name='quick_guide', background=PANEL)
    window.withdraw()
    window.title("Quick guide | Baron's Vehicle Workshop")
    window.transient(root)
    window.bind('<Escape>', lambda event: window.destroy())
    width = min(760, root.winfo_screenwidth() - 48)
    height = min(730, root.winfo_screenheight() - 100)
    window.geometry(f'{width}x{height}')
    header = ttk.Frame(window, padding=(20, 12, 20, 10))
    header.pack(fill='x')
    ttk.Label(header, text='Quick guide', font=('Segoe UI', 16, 'bold')).pack(side='left')
    ttk.Button(header, text='Close', command=window.destroy).pack(side='right')
    covers = ttk.Frame(window, padding=(14, 0))
    covers.pack(fill='x')
    covers.columnconfigure((0, 1), weight=1)
    style = ttk.Style(window)
    style.configure('Book.TButton', foreground=ACCENT, font=('Segoe UI', 10, 'bold'), padding=9)
    style.map('Book.TButton', background=[('active', '#433326'), ('focus', '#433326')])
    for column, (title, cover, href) in enumerate(links):
        button = ttk.Button(covers, text=title + '  ·  PDF ↗', style='Book.TButton',
                            cursor='hand2', takefocus=True, command=lambda h=href: open_book(window, h))
        try:
            button.image = thumbnail(button, folder / cover, min(200, height // 3))
            button.configure(image=button.image, compound='top')
        except (OSError, tk.TclError):
            pass  # Keep the named PDF button usable if a cover is missing.
        button.grid(row=0, column=column, sticky='nsew', padx=6)
        button.bind('<Return>', lambda event: event.widget.invoke())
    ttk.Label(window, text='Build your first vehicle', font=('Segoe UI', 13, 'bold')).pack(
        anchor='w', padx=20, pady=(15, 6))
    body = ttk.Frame(window, padding=(20, 0, 14, 14))
    body.pack(fill='both', expand=True)
    text = tk.Text(body, wrap='word', background=PANEL, foreground='#e2e6eb', font=('Segoe UI', 10),
                   highlightthickness=0, borderwidth=0, padx=0, pady=0, spacing2=2, spacing3=8,
                   takefocus=True, cursor='arrow')
    scroll = ttk.Scrollbar(body, command=text.yview)
    scroll.pack(side='right', fill='y')
    text.configure(yscrollcommand=scroll.set)
    text.pack(fill='both', expand=True, padx=(0, 10))
    text.tag_configure('step', font=('Segoe UI', 10, 'bold'), foreground=ACCENT, spacing3=2)
    for i, (label, instructions) in enumerate(STEPS, 1):
        text.insert('end', f'{i}. {label}\n', 'step')
        text.insert('end', instructions + '\n')
    text.configure(state='disabled')
    window.update_idletasks()
    window.minsize(min(width, max(580, covers.winfo_reqwidth())),
                   min(height, max(480, header.winfo_reqheight() + covers.winfo_reqheight() + 150)))
    window.deiconify()
    covers.winfo_children()[0].focus_set()
