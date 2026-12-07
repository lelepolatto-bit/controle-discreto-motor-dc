"""Plota o ensaio do motor: PWM, rotacao e corrente em funcao do tempo.

Exemplos, a partir da raiz do projeto:
    python dashboard/plot_csv.py dados/ensaio.csv
    python dashboard/plot_csv.py dados/ensaio.csv --salvar dados/ensaio.png
    python dashboard/plot_csv.py dados/ensaio.csv --salvar dados/ensaio.png --sem-janela

Sem caminho, abre uma janela para selecionar o CSV. Nao acessa a serial.
"""
import argparse
import csv
from collections import Counter
import math
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ExperimentData:
    time_s: list = field(default_factory=list)
    sent_pwm: list = field(default_factory=list)
    applied_pwm: list = field(default_factory=list)
    speed_rpm: list = field(default_factory=list)
    current_a: list = field(default_factory=list)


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


def read_csv(path):
    """Le o formato gravado pelo app. Corrente vazia significa dado ausente."""
    data = ExperimentData()
    with Path(path).open(newline='', encoding='utf-8-sig') as file:
        reader = csv.DictReader(file)
        missing = set(REQUIRED_COLUMNS) - set(reader.fieldnames or ())
        if missing:
            raise ValueError('Colunas ausentes: ' + ', '.join(sorted(missing)))

        for row in reader:
            line_number = reader.line_num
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
            if time_s < 0 or (data.time_s and time_s <= data.time_s[-1]):
                raise ValueError(f'Linha {line_number}: tempo deve ser crescente e nao negativo.')
            if not 0 <= sent_pwm <= 255 or not 0 <= applied_pwm <= 255:
                raise ValueError(f'Linha {line_number}: PWM fora de 0 a 255.')

            data.time_s.append(time_s)
            data.sent_pwm.append(sent_pwm)
            data.applied_pwm.append(applied_pwm)
            data.speed_rpm.append(speed_rpm)
            data.current_a.append(current_a)

    if not data.time_s:
        raise ValueError('O CSV nao contem amostras.')
    return data


def observed_sample_interval(time_s):
    """Intervalo mais frequente; empates usam o menor, sem confundir lacuna com taxa."""
    intervals = [round(b-a, 6) for a,b in zip(time_s, time_s[1:]) if b > a]
    if not intervals:
        return None
    counts = Counter(intervals)
    return min(counts, key=lambda interval: (-counts[interval], interval))


def break_at_missing_samples(time_s, values):
    """Interrompe a curva nas lacunas, adaptando-se a 10, 50 ou 100 ms."""
    interval = observed_sample_interval(time_s)
    plot_time = []
    plot_values = []
    for index, (timestamp, value) in enumerate(zip(time_s, values)):
        if index > 0 and interval and timestamp-time_s[index-1] > 1.5*interval + 1e-9:
            plot_time.append(time_s[index-1]+interval)
            plot_values.append(math.nan)
        plot_time.append(timestamp)
        plot_values.append(value)
    return plot_time, plot_values


def subset_data(data, indices, time_origin=0):
    return ExperimentData(
        [data.time_s[i]-time_origin for i in indices],
        [data.sent_pwm[i] for i in indices],
        [data.applied_pwm[i] for i in indices],
        [data.speed_rpm[i] for i in indices],
        [data.current_a[i] for i in indices],
    )


def crop_data(data, start, end):
    if not math.isfinite(start) or not math.isfinite(end) or start >= end:
        raise ValueError('Inicio/fim devem ser finitos e inicio deve ser menor que fim.')
    indices = [i for i,t in enumerate(data.time_s) if start <= t <= end]
    if not indices:
        raise ValueError('Nao ha amostras no intervalo solicitado.')
    return subset_data(data, indices)


def zoom_step(data, number=1, before=.2, after=.8):
    if number < 1 or not all(math.isfinite(v) and v > 0 for v in (before, after)):
        raise ValueError('Numero do degrau e janelas devem ser positivos.')
    changes = [i for i in range(1,len(data.time_s))
               if data.applied_pwm[i] != data.applied_pwm[i-1]]
    if number > len(changes):
        raise ValueError(f'O CSV possui {len(changes)} mudancas de PWM aplicado.')
    step_time = data.time_s[changes[number-1]]
    indices = [i for i,t in enumerate(data.time_s)
               if step_time-before-1e-9 <= t <= step_time+after+1e-9]
    return subset_data(data, indices, step_time), step_time


def create_figure(data, title, relative_step=False):
    """RPM e PWM sobrepostos, cada um com sua escala; corrente abaixo."""
    import matplotlib.pyplot as plt

    figure, (rpm_axis, current_axis) = plt.subplots(
        2, 1, sharex=True, figsize=(10, 7), constrained_layout=True)
    pwm_axis = rpm_axis.twinx()
    figure.suptitle(title, fontsize=13)

    time_s, sent_pwm = break_at_missing_samples(data.time_s, data.sent_pwm)
    _, applied_pwm = break_at_missing_samples(data.time_s, data.applied_pwm)
    sent_line, = pwm_axis.step(time_s, sent_pwm, where='post', label='PWM enviado',
                               color='#1f77b4', linewidth=1.5)
    applied_line, = pwm_axis.step(time_s, applied_pwm, where='post', label='PWM aplicado',
                                  color='#d97706', linestyle='--', linewidth=1.2)
    pwm_axis.set_ylabel('PWM (0–255)', color='#1f77b4')
    pwm_axis.tick_params(axis='y', colors='#1f77b4')
    pwm_axis.set_ylim(-8, 263)
    pwm_axis.spines['top'].set_visible(False)

    _, speed_rpm = break_at_missing_samples(data.time_s, data.speed_rpm)
    speed_line, = rpm_axis.plot(time_s, speed_rpm, label='Rotação', color='#26734d',
                                linewidth=1.3, marker='.', markersize=3)
    rpm_axis.set_title('Rotação e comando aplicado', loc='left', fontsize=10)
    rpm_axis.set_ylabel('Rotação (RPM)', color='#26734d')
    rpm_axis.tick_params(axis='y', colors='#26734d')
    rpm_axis.legend(handles=[sent_line, applied_line, speed_line], loc='upper left',
                    frameon=True, facecolor='white', edgecolor='none', framealpha=.95, fontsize=9, ncol=3)

    _, current_a = break_at_missing_samples(data.time_s, data.current_a)
    current_axis.plot(time_s, current_a, color='#b63636', linewidth=1.3, marker='.', markersize=3)
    current_axis.set_title('Resposta de corrente', loc='left', fontsize=10)
    current_axis.set_ylabel('Corrente (A)')
    current_axis.set_xlabel('Tempo em relação ao degrau (s)' if relative_step else 'Tempo (s)')
    if all(math.isnan(value) for value in data.current_a):
        current_axis.text(.5, .5, 'Sem corrente em ampères no CSV.\nCalibre o sensor antes de gravar.',
                          transform=current_axis.transAxes, ha='center', va='center', fontsize=10)

    for axis in (rpm_axis, current_axis):
        if relative_step:
            axis.axvline(0, color='#555555', linestyle=':', linewidth=.9)
        axis.grid(True, color='#dddddd', linewidth=.6)
        axis.set_axisbelow(True)
        axis.spines['top'].set_visible(False)
        axis.spines['right'].set_visible(False)
        axis.margins(x=.01)
    if len(data.time_s) == 1:
        current_axis.set_xlim(data.time_s[0] - .05, data.time_s[0] + .05)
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
    parser = argparse.ArgumentParser(description='Graficos de PWM, RPM e corrente, com zoom do transitorio.')
    parser.add_argument('arquivo', nargs='?', type=Path, help='CSV gerado pelo painel')
    parser.add_argument('--salvar', type=Path, help='Exportar figura para PNG, PDF ou SVG')
    parser.add_argument('--sem-janela', action='store_true', help='Somente exportar a figura')
    parser.add_argument('--degrau', type=int, help='Mostrar apenas a N-esima mudanca de PWM, contando a partir de 1')
    parser.add_argument('--antes', type=float, default=.2, help='Segundos antes do degrau (padrao: 0.2)')
    parser.add_argument('--depois', type=float, default=.8, help='Segundos apos o degrau (padrao: 0.8)')
    parser.add_argument('--inicio', type=float, help='Recortar o grafico a partir deste tempo absoluto em segundos')
    parser.add_argument('--fim', type=float, help='Recortar o grafico ate este tempo absoluto em segundos')
    arguments = parser.parse_args()
    if arguments.sem_janela and (arguments.salvar is None or arguments.arquivo is None):
        parser.error('--sem-janela exige o caminho do CSV e --salvar.')
    if arguments.degrau is not None and (arguments.inicio is not None or arguments.fim is not None):
        parser.error('Use --degrau ou --inicio/--fim, separadamente.')
    path = arguments.arquivo
    if path is None:
        selected = select_csv()
        if not selected:
            return
        path = Path(selected)
    if arguments.salvar and arguments.salvar.resolve() == path.resolve():
        parser.error('O destino da figura deve ser diferente do CSV de origem.')

    figures = []
    try:
        data = read_csv(path)
        if arguments.sem_janela:
            import matplotlib
            matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        title = f'Ensaio do motor DC — {path.name}'
        if arguments.degrau is not None:
            zoom, step_time = zoom_step(data, arguments.degrau, arguments.antes, arguments.depois)
            title += f'\nDegrau {arguments.degrau}, observado em t={step_time:.3f} s'
            figures.append((create_figure(zoom, title, relative_step=True), arguments.salvar))
        else:
            cropped = arguments.inicio is not None or arguments.fim is not None
            shown = crop_data(data,
                              data.time_s[0] if arguments.inicio is None else arguments.inicio,
                              data.time_s[-1] if arguments.fim is None else arguments.fim) if cropped else data
            figures.append((create_figure(shown, title), arguments.salvar))
            if not cropped and any(a != b for a,b in zip(data.applied_pwm, data.applied_pwm[1:])):
                zoom, step_time = zoom_step(data, 1, arguments.antes, arguments.depois)
                destination = None
                if arguments.salvar:
                    destination = arguments.salvar.with_name(
                        arguments.salvar.stem+'_transitorio'+arguments.salvar.suffix)
                figures.append((create_figure(zoom,
                    f'Transitório do primeiro degrau — {path.name}\nt={step_time:.3f} s no CSV',
                    relative_step=True), destination))
        for figure, destination in figures:
            if destination:
                figure.savefig(destination, dpi=200)
                print(f'Figura salva em: {destination.resolve()}')
        print(f'{len(data.time_s)} amostras · tempo: {data.time_s[0]:.3f} a {data.time_s[-1]:.3f} s')
        interval = observed_sample_interval(data.time_s)
        if interval:
            print(f'Intervalo observado: {interval*1000:g} ms ({1/interval:g} Hz).')
        if any(math.isnan(value) for value in data.current_a):
            print('Aviso: faltam valores de corrente em A; o grafico preserva essas lacunas.')
        if not arguments.sem_janela:
            plt.show()
    except (OSError, ValueError, ImportError) as error:
        parser.exit(1, f'Erro: {error}\n')
    finally:
        if figures:
            for figure, _ in figures:
                plt.close(figure)


if __name__ == '__main__':
    main()
