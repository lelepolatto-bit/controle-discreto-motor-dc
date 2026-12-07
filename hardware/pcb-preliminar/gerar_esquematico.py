#!/usr/bin/env python3
"""Esquemático de conectividade revisável no KiCad, sem circuitos de proteção definidos."""
from pathlib import Path
import uuid, re

ROOT=Path(__file__).resolve().parent
OUTPUT=ROOT/'Controle_Discreto_Nano_L298N.kicad_sch'
def uid():return str(uuid.uuid4())
def q(s):return '"'+str(s).replace('\\','\\\\').replace('"','\\"')+'"'
def number(n):return f'{n:.3f}'.rstrip('0').rstrip('.')
def get_nano():
    src=Path('/usr/share/kicad/symbols/MCU_Module.kicad_sym').read_text()
    start=src.index('(symbol "Arduino_Nano_v2.x"')
    end=src.index('\n\t(symbol "',start+15)
    frag=src[start:end]
    return [(name,num) for name,num in re.findall(r'\(pin [^\n]+.*?\(name "([^\"]+)".*?\(number "([^\"]+)"',frag,re.S)]

net_by_nano={
 'D2':'ENC1_A','D3':'ENC1_B','D4':'ENC2_A','D5':'ENC2_B','D6':'STOP_REQUEST',
 'D7':'DIR_A1','D8':'DIR_A2','D9':'PWM_A','D10':'PWM_B','D11':'DIR_B1','D12':'DIR_B2',
 'A0':'CURR_SENSE','A1':'VOLT_SENSE','GND':'GND','+5V':'+5V_LOGIC','5V':'+5V_LOGIC'}
connectors=[
 ('J1',2,['+12V_INPUT','GND']),
 ('J2',3,['+12V_MOTOR_PROT','GND',None]),
 ('J3',7,['PWM_A','DIR_A1','DIR_A2','DIR_B1','DIR_B2','PWM_B','GND']),
 ('J4',2,['MOTOR1_OUT1','MOTOR1_OUT2']),
 ('J5',4,['+5V_LOGIC','GND','ENC1_A','ENC1_B']),
 ('J6',2,['MOTOR2_OUT3','MOTOR2_OUT4']),
 ('J7',4,['+5V_LOGIC','GND','ENC2_A','ENC2_B']),
 ('J8',2,['+5V_EXTERNAL','GND']),
 ('J9',3,['+5V_LOGIC','CURR_SENSE','GND']),
 ('J10',3,['+5V_LOGIC','VOLT_SENSE','GND']),
 ('J11',2,['STOP_REQUEST','GND']),
 ('J12',2,['MOTOR1_OUT1','MOTOR1_OUT2']),
 ('J13',2,['MOTOR2_OUT3','MOTOR2_OUT4'])]

def symbol_lib(n,name):
  # Todos os pinos à esquerda; as etiquetas de rede são inseridas nas extremidades.
  h=max(10,n*2.54+2.54)
  pins=[]
  for idx in range(n):
    y=(n-1)*1.27-idx*2.54
    pins.append(f'''(pin passive line (at -12.7 {number(y)} 0) (length 2.54)
        (name {q(name(idx))} (effects (font (size 1.0 1.0))))
        (number {q(idx+1)} (effects (font (size 1.0 1.0)))))''')
  return f'''(symbol "CD:Block{n}"
    (pin_numbers (hide yes)) (pin_names (offset 0.9)) (in_bom yes) (on_board yes)
    (property "Reference" "J" (at 0 {number(h/2+3)} 0) (effects (font (size 1.27 1.27))))
    (property "Value" "Block{n}" (at 0 {number(-h/2-3)} 0) (effects (font (size 1.27 1.27))))
    (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))
    (symbol "Block{n}_0_1" (rectangle (start -10.16 {number(h/2)}) (end 10.16 {number(-h/2)}) (stroke (width 0.254) (type default)) (fill (type background))))
    (symbol "Block{n}_1_1" {''.join(pins)}))'''

def nano_lib():
  ps=get_nano()
  h=len(ps)*2.54+2.54
  pins=[]
  for idx,(name,num) in enumerate(ps):
    y=(len(ps)-1)*1.27-idx*2.54
    pins.append(f'''(pin bidirectional line (at -12.7 {number(y)} 0) (length 2.54)
      (name {q(name)} (effects (font (size 1 1))))
      (number {q(num)} (effects (font (size 1 1)))))''')
  return f'''(symbol "CD:Nano" (pin_numbers (hide yes)) (pin_names (offset 1)) (in_bom yes) (on_board yes)
     (property "Reference" "U" (at 0 {number(h/2+3)} 0) (effects (font (size 1.27 1.27))))
     (property "Value" "Arduino Nano" (at 0 {number(-h/2-3)} 0) (effects (font (size 1.27 1.27))))
     (property "Footprint" "Module:Arduino_Nano" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))
     (symbol "Nano_0_1" (rectangle (start -10.16 {number(h/2)}) (end 10.16 {number(-h/2)}) (stroke (width 0.254) (type default)) (fill (type background))))
     (symbol "Nano_1_1" {''.join(pins)}))''',ps

sheet=uid()
project='Controle_Discreto_Nano_L298N'
symbols=[];labels=[]
def place(lib,ref,value,x,y,names,nets,footprint):
  suid=uid()
  symbols.append(f'''(symbol (lib_id {q('CD:'+lib)}) (at {number(x)} {number(y)} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no)
  (uuid {q(suid)})
  (property "Reference" {q(ref)} (at {number(x)} {number(y-((len(names)*2.54+2.54)/2)-4)} 0) (effects (font (size 1.27 1.27))))
  (property "Value" {q(value)} (at {number(x)} {number(y+((len(names)*2.54+2.54)/2)+4)} 0) (effects (font (size 1.27 1.27))))
  (property "Footprint" {q(footprint)} (at {number(x)} {number(y)} 0) (effects (font (size 1.27 1.27)) (hide yes)))
  (instances (project {q(project)} (path {q('/'+sheet)} (reference {q(ref)}) (unit 1)))))''')
  for idx,net in enumerate(nets):
    if not net: continue
    py=y-((len(names)-1)*1.27-idx*2.54)
    px=x-12.7
    labels.append(f'''(label {q(net)} (at {number(px)} {number(py)} 0)
      (effects (font (size 0.9 0.9)) (justify left bottom)) (uuid {q(uid())}))''')

nano,nano_pins=nano_lib()
footprints={2:'TerminalBlock_Phoenix:TerminalBlock_Phoenix_PT-1,5-2-5.0-H_1x02_P5.00mm_Horizontal',
3:'TerminalBlock_Phoenix:TerminalBlock_Phoenix_PT-1,5-3-5.0-H_1x03_P5.00mm_Horizontal',
4:'TerminalBlock_Phoenix:TerminalBlock_Phoenix_PT-1,5-4-5.0-H_1x04_P5.00mm_Horizontal',
7:'TerminalBlock_Phoenix:TerminalBlock_Phoenix_PT-1,5-7-5.0-H_1x07_P5.00mm_Horizontal'}
place('Nano','U1','Arduino Nano',65,115,[p[0] for p in nano_pins],[net_by_nano.get(p[0]) for p in nano_pins],'Module:Arduino_Nano')

positions=[(145,60),(205,60),(285,63),(145,98),(205,98),(285,98),(145,135),(205,135),(285,135),(145,173),(205,173),(285,173),(145,210)]
for (ref,n,nets),(x,y) in zip(connectors,positions):
  place('Block'+str(n),ref,'Borne '+str(n)+' vias',x,y,[str(i+1) for i in range(n)],nets,footprints[n])

library='\n'.join([nano]+[symbol_lib(n,lambda i:str(i+1)) for n in [2,3,4,7]])
OUTPUT.write_text(f'''(kicad_sch (version 20250114) (generator "eeschema")
 (uuid {q(sheet)}) (paper "A3")
 (lib_symbols {library})
 {''.join(symbols)}
 {''.join(labels)}
 (text "REV B - INTERFACES SOMENTE. 12V_INPUT e 12V_MOTOR_PROT nao ligados ate projeto de protecao. Sem power mux 5V." (at 50 260 0)
    (effects (font (size 1.5 1.5))) (uuid {q(uid())}))
)''')
print(OUTPUT)
