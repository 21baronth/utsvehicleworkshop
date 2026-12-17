"""Handling presets shared with the web Tune tab."""
import json
from pathlib import Path
from tkinter import ttk

FIELDS = ('SpringStrength', 'ShockAbsorption', 'WheelTravel', 'BrakePressure',
          'MaxSteeringAngle', 'Torque', 'GearSpeed')


def load_profiles():
    path = Path(__file__).with_name('tune-profiles.json')
    if not path.is_file():
        path = path.parent.parent / 'dist' / path.name
    return json.loads(path.read_text(encoding='utf-8'))


class HandlingProfiles(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.profiles = load_profiles()
        ttk.Label(self, text='Handling profile', foreground='#ffad58').pack(anchor='w')
        self.choice = ttk.Combobox(self, state='readonly', values=list(self.profiles))
        self.choice.pack(fill='x', pady=4)
        self.choice.bind('<<ComboboxSelected>>', lambda event: self.preview())
        self.note = ttk.Label(self, wraplength=274, justify='left')
        self.note.pack(fill='x')
        self.button = ttk.Button(self, text='Apply profile', style='Build.TButton',
                                 command=lambda: app.guard(self.apply))
        self.button.pack(fill='x', pady=5)
        ttk.Label(self, text='Keeps wheel fit, mass and drivetrain. Check Live tire clearance after applying.',
                  wraplength=274, foreground='#adb5be').pack(fill='x')
        for entry in [*(app.tune[k] for k in FIELDS), app.rear_damping]:
            entry.bind('<FocusOut>', lambda event: self.sync(), add='+')

    def sync(self):
        app = self.app
        try:
            current = {key: float(app.tune[key].get()) for key in FIELDS}
            if not app.link_damping.get():
                current['rearDamping'] = float(app.rear_damping.get())
        except ValueError:
            current = {}
        self.active = next((name for name, profile in self.profiles.items()
                            if profile['values'] == current), 'Custom')
        self.choice.set(self.active)
        self.preview()

    def preview(self):
        name = self.choice.get()
        profile = self.profiles.get(name)
        note = 'Choose a profile to preview changes to your custom settings.'
        if profile:
            v = profile['values']
            rear = v.get('rearDamping', v['ShockAbsorption'])
            note = (profile['description'] + '\n'
                    f"Springs {v['SpringStrength']}% · Travel {v['WheelTravel']}%\n"
                    f"Damping F/R {v['ShockAbsorption']}/{rear}% · Brakes {v['BrakePressure']}%\n"
                    f"Steering {v['MaxSteeringAngle']}% · Torque {v['Torque']}% · Shift {v['GearSpeed']}%")
        self.note.configure(text=note)
        self.button.configure(state='normal' if profile and name != self.active else 'disabled')

    def apply(self):
        app = self.app
        values = self.profiles[self.choice.get()]['values']
        app.checkpoint()
        for key in FIELDS:
            app.set(app.tune[key], values[key])
        app.rear_value(values.get('rearDamping'))
        app.update()
