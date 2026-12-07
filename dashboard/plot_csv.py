"""Plota o ensaio do motor: PWM, rotacao e corrente em funcao do tempo.

Exemplos, a partir da raiz do projeto:
    python dashboard/plot_csv.py dados/ensaio.csv
    python dashboard/plot_csv.py dados/ensaio.csv --salvar dados/ensaio.png
    python dashboard/plot_csv.py dados/ensaio.csv --salvar dados/ensaio.png --sem-janela

Sem caminho, abre uma janela para selecionar o CSV. Nao acessa a serial.
"""
import argparse
import csv
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class ExperimentData:
    time_s: list = field(default_factory=list)
    sent_pwm: list = field(default_factory=list)
    applied_pwm: list = field(default_factory=list)
    speed_rpm: list = field(default_factory=list)
    current_a: list = field(default_factory=list)
    gaps: Optional[list] = None
    segments: set = field(default_factory=set)


REQUIRED_COLUMNS = (
    'tempo_s', 'pwm_enviado', 'pwm_aplicado', 'velocidade_rpm', 'corrente_a',
)


def read_number(row, column, line_number):
    try:
        value = float(row[column])
    except (ValueError, TypeError):
        raise ValueError(f'Linha {line_number}: valor invalido em {column}.') from None
    if not math.isfinite(value):
        raise ValueError(f'Linha {line_number}: valor nao finito em {column}.')
    return value


def read_csv(path, segment=0):
    """Le um segmento do relogio. Corrente vazia significa dado ausente."""
    data = ExperimentData()
    with Path(path).open(newline='', encoding='utf-8-sig') as file:
        reader = csv.DictReader(file)
        missing = set(REQUIRED_COLUMNS) - set(reader.fieldnames or ())
        if missing:
            raise ValueError('Colunas ausentes: ' + ', '.join(sorted(missing)))
        segmented = 'segmento' in reader.fieldnames
        if 'lacuna_ms' in reader.fieldnames:
            data.gaps = []

        for row in reader:
            line_number = reader.line_num
            try:
                row_segment = int(row['segmento']) if segmented else 0
            except (ValueError, TypeError):
                raise ValueError(f'Linha {line_number}: segmento inválido.') from None
            data.segments.add(row_segment)
            if row_segment != segment:
                continue
            time_s = read_number(row, 'tempo_s', line_number)
            sent_pwm = read_number(row, 'pwm_enviado', line_number)
            applied_pwm = read_number(row, 'pwm_aplicado', line_number)
            speed_rpm = read_number(row, 'velocidade_rpm', line_number)
            current_text = row.get('corrente_a')
            if current_text is None:
                raise ValueError(f'Linha {line_number}: linha incompleta.')
            current_a = (
                read_number(row, 'corrente_a', line_number)
                if current_text.strip() else math.nan
            )
            if time_s < 0 or (data.time_s and time_s < data.time_s[-1]):
                raise ValueError(f'Linha {line_number}: tempo retrocedeu no segmento.')
            if not segmented and data.time_s and time_s == data.time_s[-1]:
                raise ValueError(f'Linha {line_number}: tempo repetido no CSV antigo.')
            if not 0 <= sent_pwm <= 255 or not 0 <= applied_pwm <= 255:
                raise ValueError(f'Linha {line_number}: PWM fora de 0 a 255.')

            data.time_s.append(time_s)
            data.sent_pwm.append(sent_pwm)
            data.applied_pwm.append(applied_pwm)
            data.speed_rpm.append(speed_rpm)
            data.current_a.append(current_a)
            if data.gaps is not None:
                if row['lacuna_ms'] is None:
                    raise ValueError(f'Linha {line_number}: linha incompleta.')
                gap_ms = read_number(row, 'lacuna_ms', line_number) if row['lacuna_ms'] else 0
                data.gaps.append(gap_ms > 0)

    if not data.time_s:
        raise ValueError(f'O CSV não contém amostras no segmento {segment}.')
    return data


def break_at_missing_samples(time_s, values, gaps=None):
    """Usa as lacunas registradas; para o CSV legado, usa sua cadencia de 0,1 s."""
    plot_time = []
    plot_values = []
    for index, (timestamp, value) in enumerate(zip(time_s, values)):
        if index > 0:
            previous = time_s[index - 1]
            has_gap = gaps[index] if gaps is not None else timestamp - previous > 0.15
            if has_gap:
                plot_time.append((previous + timestamp) / 2 if gaps is not None else previous + 0.1)
                plot_values.append(math.nan)
        plot_time.append(timestamp)
        plot_values.append(value)
    return plot_time, plot_values


def create_figure(data, title):
    """Tres eixos compartilham o tempo para comparar entrada e respostas."""
    import matplotlib.pyplot as plt

    figure, axes = plt.subplots(3, 1, sharex=True, figsize=(10, 8), constrained_layout=True)
    figure.suptitle(title, fontsize=13)

    time_s, sent_pwm = break_at_missing_samples(data.time_s, data.sent_pwm, data.gaps)
    _, applied_pwm = break_at_missing_samples(data.time_s, data.applied_pwm, data.gaps)
    axes[0].step(time_s, sent_pwm, where='post', label='Enviado', color='#1f77b4', linewidth=1.5)
    axes[0].step(time_s, applied_pwm, where='post', label='Aplicado (telemetria)',
                 color='#d97706', linestyle='--', linewidth=1.2)
    axes[0].set_title('Entrada de controle', loc='left', fontsize=10)
    axes[0].set_ylabel('PWM (0–255)')
    axes[0].set_ylim(-8, 263)
    axes[0].legend(loc='best', frameon=False, fontsize=9)

    _, speed_rpm = break_at_missing_samples(data.time_s, data.speed_rpm, data.gaps)
    axes[1].plot(time_s, speed_rpm, color='#26734d', linewidth=1.3, marker='.', markersize=3)
    axes[1].set_title('Resposta de rotação', loc='left', fontsize=10)
    axes[1].set_ylabel('Rotação (RPM)')

    _, current_a = break_at_missing_samples(data.time_s, data.current_a, data.gaps)
    axes[2].plot(time_s, current_a, color='#b63636', linewidth=1.3, marker='.', markersize=3)
    axes[2].set_title('Resposta de corrente', loc='left', fontsize=10)
    axes[2].set_ylabel('Corrente (A)')
    axes[2].set_xlabel('Tempo (s)')
    if all(math.isnan(value) for value in data.current_a):
        axes[2].text(.5, .5, 'Sem corrente em ampères no CSV.\nCalibre o sensor antes de gravar.',
                     transform=axes[2].transAxes, ha='center', va='center', fontsize=10)

    for axis in axes:
        axis.grid(True, color='#dddddd', linewidth=.6)
        axis.set_axisbelow(True)
        axis.spines['top'].set_visible(False)
        axis.spines['right'].set_visible(False)
        axis.margins(x=.01)
    if len(data.time_s) == 1:
        axes[2].set_xlim(data.time_s[0] - .05, data.time_s[0] + .05)
    return figure


def select_csv():
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    try:
        return filedialog.askopenfilename(
            parent=root, title='Selecionar ensaio do motor',
            filetypes=[('Arquivo CSV', '*.csv')],
        )
    finally:
        root.destroy()


def main():
    parser = argparse.ArgumentParser(description='Graficos de PWM, RPM e corrente por tempo.')
    parser.add_argument('arquivo', nargs='?', type=Path, help='CSV gerado pelo painel')
    parser.add_argument('--salvar', type=Path, help='Exportar figura para PNG, PDF ou SVG')
    parser.add_argument('--sem-janela', action='store_true', help='Somente exportar a figura')
    parser.add_argument('--segmento', type=int, default=0, help='Segmento do relógio (padrão: 0)')
    arguments = parser.parse_args()
    if arguments.sem_janela and (arguments.salvar is None or arguments.arquivo is None):
        parser.error('--sem-janela exige o caminho do CSV e --salvar.')
    path = arguments.arquivo
    if path is None:
        selected = select_csv()
        if not selected:
            return
        path = Path(selected)
    if arguments.salvar and arguments.salvar.resolve() == path.resolve():
        parser.error('O destino da figura deve ser diferente do CSV de origem.')

    try:
        data = read_csv(path, arguments.segmento)
        if arguments.sem_janela:
            import matplotlib
            matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        title = f'Ensaio do motor DC — {path.name}'
        if len(data.segments) > 1:
            title += f' · segmento {arguments.segmento}'
        figure = create_figure(data, title)
        if arguments.salvar:
            figure.savefig(arguments.salvar, dpi=200)
            print(f'Figura salva em: {arguments.salvar.resolve()}')
        print(f'{len(data.time_s)} amostras · tempo: {data.time_s[0]:.3f} a {data.time_s[-1]:.3f} s')
        if len(data.segments) > 1:
            print(f'Segmento {arguments.segmento}. Segmentos disponíveis: {sorted(data.segments)}.')
        if any(math.isnan(value) for value in data.current_a):
            print('Aviso: faltam valores de corrente em A; o grafico preserva essas lacunas.')
        if not arguments.sem_janela:
            plt.show()
        plt.close(figure)
    except (OSError, ValueError, ImportError) as error:
        parser.exit(1, f'Erro: {error}\n')


if __name__ == '__main__':
    main()
