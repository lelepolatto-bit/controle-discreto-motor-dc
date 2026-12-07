"""Montagem da tela: apenas widgets Tkinter e suas posicoes.

As acoes dos botoes ficam na classe Dashboard, em app.py.
Cada funcao abaixo monta uma secao. Nenhuma delas abre a serial.
"""
import tkinter as tk
from tkinter import ttk



def build_interface(app):
    """Interface compacta com controles padrao e secoes bem delimitadas."""
    page = ttk.Frame(app, padding=16)
    page.pack(fill='both', expand=True)
    page.columnconfigure(0, weight=1)
    page.rowconfigure(5, weight=1)

    build_connection_section(app, page)
    build_measurement_section(app, page)
    build_control_section(app, page)
    build_calibration_section(app, page)
    build_recording_section(app, page)

    ttk.Separator(page).grid(row=6, column=0, sticky='ew', pady=(12, 8))
    app.status_label = ttk.Label(page, textvariable=app.status, wraplength=600)
    app.status_label.grid(row=7, column=0, sticky='w')
    page.bind('<Configure>', app.resize_status_text)


def build_connection_section(app, page):
    section = ttk.LabelFrame(page, text='Conexão', padding=10)
    section.grid(row=0, column=0, sticky='ew', pady=(0, 10))
    section.columnconfigure(1, weight=1)
    ttk.Label(section, text='Porta').grid(row=0, column=0, padx=(0, 8))
    app.port = ttk.Combobox(section, width=22)
    app.port.grid(row=0, column=1, sticky='ew', padx=(0, 8))
    ttk.Button(section, text='Atualizar', command=app.refresh_ports).grid(
        row=0, column=2, padx=(0, 8)
    )
    app.connect_button = ttk.Button(
        section, text='Conectar', command=app.toggle_connection
    )
    app.connect_button.grid(row=0, column=3)
    ttk.Label(section, textvariable=app.link_description).grid(
        row=1, column=0, sticky='w', pady=(8, 0)
    )
    ttk.Label(section, textvariable=app.connection_state).grid(
        row=1, column=2, columnspan=2, sticky='e', pady=(8, 0)
    )


def build_measurement_section(app, page):
    section = ttk.LabelFrame(page, text='Medições', padding=10)
    section.grid(row=1, column=0, sticky='ew', pady=(0, 10))
    section.columnconfigure(1, weight=1)
    measurements = (
        ('current', 'Corrente', 'A'),
        ('angle', 'Ângulo', '°'),
        ('rpm', 'Velocidade', 'RPM'),
        ('applied', 'PWM aplicado', ''),
        ('adc', 'Entrada do sensor', ''),
    )
    for row, (key, label, unit) in enumerate(measurements):
        ttk.Label(section, text=label, width=20).grid(
            row=row, column=0, sticky='w', pady=4
        )
        ttk.Label(section, textvariable=app.values[key], anchor='e').grid(
            row=row, column=1, sticky='ew', padx=(12, 10), pady=4
        )
        ttk.Label(section, text=unit, width=4).grid(
            row=row, column=2, sticky='w', pady=4
        )


def build_control_section(app, page):
    section = ttk.LabelFrame(page, text='Controle manual de PWM', padding=10)
    section.grid(row=2, column=0, sticky='ew', pady=(0, 10))
    section.columnconfigure(0, weight=1)
    ttk.Label(section, textvariable=app.control_description).grid(row=0, column=0, sticky='w')
    ttk.Label(section, textvariable=app.pwm_description).grid(
        row=0, column=1, sticky='e'
    )
    app.slider = tk.Scale(
        section, from_=0, to=255, orient='horizontal', variable=app.pwm,
        showvalue=False, resolution=1, tickinterval=51,
        highlightthickness=0, state='disabled',
    )
    app.slider.grid(row=1, column=0, columnspan=2, sticky='ew', pady=(4, 8))
    actions = ttk.Frame(section)
    actions.grid(row=2, column=0, columnspan=2, sticky='e')
    app.start_button = ttk.Button(
        actions, text='Iniciar', command=app.start, state='disabled'
    )
    app.start_button.pack(side='left', padx=(0, 8))
    ttk.Button(actions, text='PARAR', command=app.stop).pack(side='left')


def build_calibration_section(app, page):
    section = ttk.LabelFrame(page, text='Calibração da corrente', padding=10)
    section.grid(row=3, column=0, sticky='ew')
    app.calibration = {}
    app.calibration_entries = []
    fields = (
        ('vref', 'Referência ADC (V)', '5.0'),
        ('zero', 'Zero (V)', ''),
        ('sensitivity', 'Sensibilidade (V/A)', ''),
    )
    for column, (key, label, default) in enumerate(fields):
        section.columnconfigure(column, weight=1, uniform='calibration')
        field = ttk.Frame(section)
        field.grid(row=0, column=column, sticky='ew',
                   padx=(0 if column == 0 else 6, 0 if column == 2 else 6))
        ttk.Label(field, text=label).pack(anchor='w')
        field_value = tk.StringVar(value=default)
        entry = ttk.Entry(field, textvariable=field_value, width=12)
        entry.pack(fill='x', pady=(5, 0))
        app.calibration_entries.append(entry)
        app.calibration[key] = field_value
    ttk.Label(section, textvariable=app.current_note, wraplength=560).grid(
        row=1, column=0, columnspan=3, sticky='w', pady=(8, 0)
    )


def build_recording_section(app, page):
    section = ttk.Frame(page)
    section.grid(row=4, column=0, sticky='ew', pady=(12, 0))
    section.columnconfigure(1, weight=1)
    app.record_button = ttk.Button(
        section, text='Gravar CSV', command=app.toggle_recording
    )
    app.record_button.grid(row=0, column=0, sticky='w', padx=(0, 12))
    ttk.Label(section, textvariable=app.recording_status, wraplength=410).grid(
        row=0, column=1, sticky='w'
    )
    ttk.Button(section, text='Gráfico em tempo real', command=app.open_live_plot).grid(
        row=1, column=0, columnspan=2, sticky='w', pady=(8, 0)
    )
