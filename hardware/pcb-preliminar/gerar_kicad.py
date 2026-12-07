#!/usr/bin/env python3
"""Gera layout inicial de footprints, sem trilhas nem liberação para fabricação.

Execute com /usr/bin/python3 gerar_kicad.py (KiCad 9 pcbnew instalado).
"""
from pathlib import Path
import re
import pcbnew as p

ROOT = Path(__file__).resolve().parent
BOARD = ROOT / 'Controle_Discreto_Nano_L298N.kicad_pcb'
board = p.BOARD()

def mm(v): return p.FromMM(v)
def xy(x,y): return p.VECTOR2I(mm(x),mm(y))
def net(name):
    n = board.FindNet(name)
    if n: return n
    n=p.NETINFO_ITEM(board,name)
    board.Add(n)
    return n

def footprint(library, name, ref, val, x, y, nets):
    fp=p.FootprintLoad('/usr/share/kicad/footprints/'+library+'.pretty',name)
    if not fp: raise RuntimeError(name)
    fp.SetReference(ref)
    fp.SetValue(val)
    fp.SetPosition(xy(x,y))
    board.Add(fp)
    for pad in fp.Pads():
        n=nets.get(pad.GetNumber())
        if n and n!='NC': pad.SetNet(net(n))
    return fp

def conn(n,ref,x,y,names):
    name=f'TerminalBlock_Phoenix_PT-1,5-{n}-5.0-H_1x{n:02d}_P5.00mm_Horizontal'
    return footprint('TerminalBlock_Phoenix',name,ref,'BORNE '+str(n)+' VIAS',x,y,{str(i+1):v for i,v in enumerate(names)})

def nano_pad_map():
    src=Path('/usr/share/kicad/symbols/MCU_Module.kicad_sym').read_text()
    start=src.index('(symbol "Arduino_Nano_v2.x"')
    end=src.index('\n\t(symbol "',start+15)
    fragment=src[start:end]
    return {num:name for name,num in re.findall(r'\(pin [^\n]+.*?\(name "([^\"]+)".*?\(number "([^\"]+)"',fragment,re.S)}

logical={
    'D2':'ENC1_A','D3':'ENC1_B','D4':'ENC2_A','D5':'ENC2_B',
    'D6':'STOP_REQUEST','D7':'DIR_A1','D8':'DIR_A2','D9':'PWM_A',
    'D10':'PWM_B','D11':'DIR_B1','D12':'DIR_B2',
    'A0':'CURR_SENSE','A1':'VOLT_SENSE',
    'GND':'GND','+5V':'+5V_LOGIC','5V':'+5V_LOGIC'
}
pinmap=nano_pad_map()
nano_nets={num:logical.get(name) for num,name in pinmap.items() if name in logical}
footprint('Module','Arduino_Nano','U1','Arduino Nano clássico 5V',85,62,nano_nets)

# Fonte, alimentação L298, comandos de controle
conn(2,'J1',22,22,['+12V_INPUT','GND'])
conn(3,'J2',55,22,['+12V_MOTOR_PROT','GND','NC'])
conn(7,'J3',100,22,['PWM_A','DIR_A1','DIR_A2','DIR_B1','DIR_B2','PWM_B','GND'])

# Passagem dos terminais de potência do driver aos motores
conn(2,'J12',22,65,['MOTOR1_OUT1','MOTOR1_OUT2'])
conn(2,'J4',22,87,['MOTOR1_OUT1','MOTOR1_OUT2'])
conn(2,'J13',22,109,['MOTOR2_OUT3','MOTOR2_OUT4'])
conn(2,'J6',22,131,['MOTOR2_OUT3','MOTOR2_OUT4'])

# Sensores e comandos auxiliares
conn(4,'J5',136,65,['+5V_LOGIC','GND','ENC1_A','ENC1_B'])
conn(4,'J7',136,92,['+5V_LOGIC','GND','ENC2_A','ENC2_B'])
conn(2,'J8',136,119,['+5V_EXTERNAL','GND'])
conn(3,'J9',104,119,['+5V_LOGIC','CURR_SENSE','GND'])
conn(3,'J10',73,119,['+5V_LOGIC','VOLT_SENSE','GND'])
conn(2,'J11',52,140,['STOP_REQUEST','GND'])

# Moldura indicativa, com folga para footprint e sem furos definidos.
edges=[((9,8),(177,8)),((177,8),(177,160)),((177,160),(9,160)),((9,160),(9,8))]
for (a,b) in edges:
    segment=p.PCB_SHAPE(board)
    segment.SetShape(p.SHAPE_T_SEGMENT)
    segment.SetStart(xy(*a));segment.SetEnd(xy(*b))
    segment.SetLayer(p.Edge_Cuts)
    segment.SetWidth(mm(.05))
    board.Add(segment)

label=p.PCB_TEXT(board)
label.SetText('PROTOTIPO REV B - NAO FABRICAR - SEM PROTECAO/ROTEAMENTO')
label.SetPosition(xy(90,153))
label.SetTextSize(xy(1.2,1.2))
label.SetTextThickness(mm(.22))
label.SetLayer(p.F_SilkS)
board.Add(label)

p.SaveBoard(str(BOARD),board)
print(BOARD)
print('Nano pads mapeados:', {k:v for k,v in nano_nets.items() if v})
