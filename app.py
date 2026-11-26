import streamlit as st
import shlex, re, json
from dataclasses import dataclass, asdict

st.set_page_config(page_title="LVM2 Lab", page_icon="🧪", layout="wide")

# Vanilla / pastel lavender theme
st.markdown("""<style>
:root { --vanilla:#fffbf4; --lav:#f4efff; --lav2:#e8defa; --purple:#9673c6; --plum:#3b2d4d; --body:#5b5269; }
.stApp {background:var(--vanilla); color:var(--body)}
[data-testid="stSidebar"] {background:var(--lav)}
.stButton>button {background:#eee5fb;border:1px solid #c9b4e7;color:#4b365e;border-radius:12px}
.stTextInput input, .stTextArea textarea {background:#fffdf9;border-color:#d9c9ed;border-radius:10px}
.lvm-card {background:#f4efff;border:1px solid #d9c9ed;padding:1rem;border-radius:16px}
</style>""", unsafe_allow_html=True)

COMMANDS={
'pvcreate':('Initialize device(s) as Physical Volumes','pvcreate [OPTIONS] device...','Initialize simulated PVs. No real disk is touched.'),
'pvremove':('Remove PV label','pvremove [OPTIONS] device...','Remove simulated PV labels.'),
'pvs':('Report PV information','pvs [OPTIONS] [device...]','Display PVs in compact report form.'),
'pvdisplay':('Display detailed PV information','pvdisplay [OPTIONS] [device...]','Display PV details.'),
'vgcreate':('Create a Volume Group','vgcreate [OPTIONS] VG PV...','Create a simulated VG from initialized PVs.'),
'vgextend':('Add PVs to a Volume Group','vgextend [OPTIONS] VG PV...','Add simulated PVs to a VG.'),
'vgremove':('Remove a Volume Group','vgremove [OPTIONS] VG','Remove a simulated VG (requires it to be empty in this lab).'),
'vgs':('Report VG information','vgs [OPTIONS] [VG...]','Display VGs in compact report form.'),
'vgdisplay':('Display detailed VG information','vgdisplay [OPTIONS] [VG...]','Display VG details.'),
'lvcreate':('Create a Logical Volume','lvcreate [OPTIONS] VG','Create a simulated LV from free VG capacity.'),
'lvextend':('Extend a Logical Volume','lvextend [OPTIONS] LV','Extend a simulated LV.'),
'lvresize':('Resize a Logical Volume','lvresize [OPTIONS] LV','Resize a simulated LV (growth only in this lab).'),
'lvremove':('Remove a Logical Volume','lvremove [OPTIONS] LV','Remove a simulated LV.'),
'lvs':('Report LV information','lvs [OPTIONS] [LV...]','Display LVs in compact report form.'),
'lvdisplay':('Display detailed LV information','lvdisplay [OPTIONS] [LV...]','Display LV details.'),
'lvrename':('Rename a Logical Volume','lvrename VG LV NEW_NAME','Rename a simulated LV.'),
'lvchange':('Change LV attributes / activation','lvchange [OPTIONS] LV','Toggle activation in the simulated model.'),
'lvconvert':('Convert LV type or layout','lvconvert [OPTIONS] LV','Conversion is explained but not simulated in this lab.'),
'lvm':('LVM command dispatcher','lvm [command] [options]','General entry point and global options.'),
}
COMMON_FLAGS={
'-h, --help':'Show help for a command.',
'--version':'Show version information.',
'-v, --verbose':'Increase output detail; repeat for more detail.',
'-d, --debug':'Increase debug logging; repeat for more detail.',
'-q, --quiet':'Reduce output.',
'-y, --yes':'Answer yes to prompts (use carefully on real systems).',
'-t, --test':'Test mode; avoids metadata writes on supported commands.',
'--config':'Override configuration for this invocation.',
'--profile':'Apply a configuration profile.',
'--commandprofile':'Apply command profile settings.',
'--devices':'Restrict devices considered by LVM.',
'--devicesfile':'Use a named device list file.',
'--nolocking':'Disable locking (context-dependent; risky in real systems).',
'--readonly':'Run/report in read-only mode where supported.',
'--reportformat':'Choose basic or JSON report output where supported.',
'--units':'Choose units for report output.',
'--nosuffix':'Omit size suffixes from report output.',
'-o, --options':'Select report fields.',
'-S, --select':'Filter report rows using selection syntax.',
'-A, --autobackup':'Control metadata backup behavior for applicable commands.',
'-f, --force':'Force an operation in supported contexts; can be destructive.',
'--noudevsync':'Skip udev synchronization where applicable.',
'--ignorelockingfailure':'Continue when locking is unavailable, if supported.',
'--longhelp':'Show extended command help.',
}
FLAG_GROUPS={
'Global / common':list(COMMON_FLAGS.items()),
'PV commands':[("-Z, --zero", "Control zeroing of device areas (pvcreate context)."),("-M, --metadatatype", "Select metadata format; commonly lvm2."),("--metadatasize", "Specify metadata area size."),("--dataalignment", "Specify data alignment."),("--pvmetadatacopies", "Control PV metadata copies."),("--metadataignore", "Mark metadata area ignored/not ignored.")],
'VG commands':[("-p, --maxphysicalvolumes", "Set maximum PV count for a VG."),("-l, --maxlogicalvolumes", "Set maximum LV count for a VG."),("--vgmetadatacopies", "Control VG metadata copies."),("--alloc", "Choose allocation policy."),("--addtag / --deltag", "Add/remove tags where supported.")],
'LV commands':[("-L, --size", "Specify LV size (e.g. 2G or +1G)."),("-l, --extents", "Specify extents or a percentage of capacity."),("-n, --name", "Set LV name (commonly lvcreate)."),("-r, --resizefs", "Resize filesystem along with LV where supported."),("-a, --activate", "Activate/deactivate LV, command-dependent."),("-s, --snapshot", "Create a snapshot in supported context."),("--type", "Select LV segment type (linear, raid, thin, etc.)."),("-i, --stripes", "Configure striping count for supported LVs."),("-I, --stripesize", "Configure stripe size.")],
'Reporting':[("-o, --options", "Choose columns."),("-O, --sort", "Sort report rows."),("--separator", "Set field separator."),("--noheadings", "Suppress report headings."),("--rows", "Display reports in row-oriented format."),("--units", "Set displayed units."),("--reportformat", "Select basic or JSON report format.")],
}

if 'state' not in st.session_state:
 st.session_state.state={'devices':{'/dev/sda':{'size':20,'pv':False},'/dev/sdb':{'size':10,'pv':False},'/dev/sdc':{'size':10,'pv':False}},'vgs':{},'lvs':{},'history':[]}
if 'output' not in st.session_state: st.session_state.output=[]
state=st.session_state.state

def parse_size(s):
 s=str(s).upper().strip(); m=re.fullmatch(r'([+-]?\d+(?:\.\d+)?)([KMGTP]?)',s)
 if not m: return None
 val=float(m.group(1)); unit=m.group(2)
 mult={'':1,'K':.001,'M':.001,'G':1,'T':1000,'P':1000000}[unit]
 # model uses GB; K/M approximate conversion
 return val*mult

def lvref(s):
 if '/' in s: return s.strip('/')
 return s

def helptext(cmd):
 if cmd in COMMANDS: return COMMANDS[cmd][1]+"\n\n"+COMMANDS[cmd][0]+"\n\nCommon options: --help --verbose --debug --quiet --yes --test --config --profile --devices --devicesfile --readonly --reportformat"
 return "LVM2 simulated help. Commands: "+", ".join(COMMANDS)

def simulate(raw):
 try: a=shlex.split(raw)
 except ValueError as e: return f"Parse error: {e}"
 if not a: return "Enter a command."
 if a[0]=='sudo': a=a[1:]
 if a and a[0]=='lvm': a=a[1:]
 if not a: return "LVM2 dispatcher: try a command such as pvs, vgcreate, or lvcreate."
 cmd=a.pop(0)
 if cmd not in COMMANDS: return f"Unknown command '{cmd}'. This lab implements a subset; use the command catalogue."
 if '--help' in a or '-h' in a or '--longhelp' in a: return helptext(cmd)
 test='--test' in a or '-t' in a; quiet='--quiet' in a or '-q' in a
 verbose=sum(x.count('v') for x in a if re.fullmatch(r'-v+',x)) + a.count('--verbose')
 a=[x for x in a if x not in ('--test','-t','--quiet','-q','--yes','-y','--verbose','-v','--force','-f') and not re.fullmatch(r'-v+',x)]
 def msg(x): return ("TEST MODE: " if test else "")+x
 if cmd in ('pvs','pvdisplay'):
  rows=[]
  for dev,d in state['devices'].items():
   if not d['pv']: continue
   vg=d.get('vg','-'); rows.append(f"{dev:12} PV  {d['size']:>6.1f}G  VG {vg}")
  return "\n".join(rows) if rows else "No initialized PVs in this simulation."
 if cmd in ('vgs','vgdisplay'):
  return "\n".join(f"{n:12} VG  {vg['total']:.1f}G total  {vg['free']:.1f}G free  {vg['pvs']} PV(s)" for n,vg in state['vgs'].items()) or "No VGs created."
 if cmd in ('lvs','lvdisplay'):
  return "\n".join(f"{n:20} LV  {l['size']:.1f}G  VG {l['vg']}  {l['active']}" for n,l in state['lvs'].items()) or "No LVs created."
 if cmd=='pvcreate':
  if not a: return helptext(cmd)
  out=[]
  for dev in a:
   if dev not in state['devices']: return f"Lab device {dev} not found. Choose from: {', '.join(state['devices'])}"
   if state['devices'][dev]['pv']: out.append(f"{dev}: already initialized")
   elif not test: state['devices'][dev]['pv']=True; out.append(f"Physical volume {dev} initialized ({state['devices'][dev]['size']}G).")
   else: out.append(f"Would initialize {dev}.")
  return msg("\n".join(out))
 if cmd=='pvremove':
  if not a:return helptext(cmd)
  out=[]
  for dev in a:
   d=state['devices'].get(dev)
   if not d or not d['pv']:out.append(f"{dev}: not an initialized PV")
   elif d.get('vg'):out.append(f"{dev}: belongs to {d['vg']}—remove it from VG first")
   elif not test:d['pv']=False;out.append(f"PV label removed from {dev}.")
   else:out.append(f"Would remove PV label from {dev}.")
  return msg('\n'.join(out))
 if cmd=='vgcreate':
  if len(a)<2:return helptext(cmd)
  name=a[0]; devs=a[1:]
  if name in state['vgs']:return f"VG {name} already exists."
  if any(d not in state['devices'] or not state['devices'][d]['pv'] or state['devices'][d].get('vg') for d in devs):return "Each device must be an initialized, unassigned PV. Run pvcreate first."
  total=sum(state['devices'][d]['size'] for d in devs)
  if not test:
   state['vgs'][name]={'total':total,'free':total,'pvs':len(devs),'devices':devs};
   for d in devs:state['devices'][d]['vg']=name
  return msg(f"Volume group {name} {'would be created' if test else 'created'} ({total:.1f}G, {len(devs)} PVs).")
 if cmd=='vgextend':
  if len(a)<2:return helptext(cmd)
  name,devs=a[0],a[1:]; vg=state['vgs'].get(name)
  if not vg:return f"VG {name} does not exist."
  if any(d not in state['devices'] or not state['devices'][d]['pv'] or state['devices'][d].get('vg') for d in devs):return "Each device must be an initialized, unassigned PV."
  size=sum(state['devices'][d]['size'] for d in devs)
  if not test:
   vg['total']+=size;vg['free']+=size;vg['pvs']+=len(devs);vg['devices']+=devs
   for d in devs:state['devices'][d]['vg']=name
  return msg(f"Added {len(devs)} PV(s), {size:.1f}G to {name}.")
 if cmd=='vgremove':
  if not a:return helptext(cmd)
  name=a[-1];vg=state['vgs'].get(name)
  if not vg:return f"VG {name} not found."
  if any(l['vg']==name for l in state['lvs'].values()):return "VG contains LVs. Remove simulated LVs first."
  if not test:
   for d in vg['devices']:state['devices'][d].pop('vg',None)
   del state['vgs'][name]
  return msg(f"VG {name} {'would be removed' if test else 'removed'}.")
 if cmd=='lvcreate':
  # parse size/name flags
  size=None; name=None; positional=[]; i=0
  while i<len(a):
   if a[i] in ('-L','--size') and i+1<len(a):size=parse_size(a[i+1]);i+=2
   elif a[i] in ('-n','--name') and i+1<len(a):name=a[i+1];i+=2
   elif a[i].startswith('-L') and len(a[i])>2:size=parse_size(a[i][2:]);i+=1
   elif a[i].startswith('-n') and len(a[i])>2:name=a[i][2:];i+=1
   elif a[i].startswith('-'):i+=1
   else:positional.append(a[i]);i+=1
  vgname=positional[-1] if positional else None
  if not vgname or not name or size is None:return helptext(cmd)+"\n\nLab syntax example: lvcreate -L 3G -n data vg_demo"
  vg=state['vgs'].get(vgname)
  if not vg:return f"VG {vgname} not found."
  full=f"{vgname}/{name}"
  if full in state['lvs']:return f"LV {full} already exists."
  if size<=0 or size>vg['free']:return f"Requested size exceeds available capacity ({vg['free']:.1f}G free)."
  if not test:state['lvs'][full]={'vg':vgname,'name':name,'size':size,'active':'active'};vg['free']-=size
  return msg(f"Logical volume {full} {'would be created' if test else 'created'} ({size:.1f}G).")
 if cmd in ('lvextend','lvresize'):
  size=None;target=None;resizefs=False;i=0
  while i<len(a):
   if a[i] in ('-L','--size') and i+1<len(a):size=parse_size(a[i+1]);i+=2
   elif a[i] in ('-l','--extents') and i+1<len(a):size=parse_size(a[i+1]);i+=2
   elif a[i]=='-r' or a[i]=='--resizefs':resizefs=True;i+=1
   elif a[i].startswith('-L') and len(a[i])>2:size=parse_size(a[i][2:]);i+=1
   elif a[i].startswith('-'):i+=1
   else:target=a[i];i+=1
  target=lvref(target or '')
  lv=state['lvs'].get(target)
  if not lv:return f"LV {target} not found."
  if size is None:return helptext(cmd)
  if size<0:return "Size must be positive."
  if size<=lv['size']:return "This lab's resize simulator supports growth only."
  vg=state['vgs'][lv['vg']];delta=size-lv['size']
  if delta>vg['free']:return f"Insufficient VG capacity: {vg['free']:.1f}G free."
  if not test:lv['size']=size;vg['free']-=delta
  return msg(f"{target} {'would grow' if test else 'grown'} to {size:.1f}G"+("; filesystem resize included in command model" if resizefs else "; filesystem resize is a separate step unless -r is used"))
 if cmd=='lvremove':
  target=lvref(a[-1] if a else '')
  lv=state['lvs'].get(target)
  if not lv:return f"LV {target} not found."
  if not test:state['vgs'][lv['vg']]['free']+=lv['size'];del state['lvs'][target]
  return msg(f"LV {target} {'would be removed' if test else 'removed'}.")
 if cmd=='lvrename':
  if len(a)<3:return helptext(cmd)
  vg,old,new=a[:3];key=f"{vg}/{old}";lv=state['lvs'].get(key)
  if not lv:return f"LV {key} not found."
  if not test:del state['lvs'][key];lv['name']=new;state['lvs'][f'{vg}/{new}']=lv
  return msg(f"{key} {'would be renamed' if test else 'renamed'} to {vg}/{new}.")
 if cmd=='lvchange':
  target=lvref(a[-1] if a else '')
  lv=state['lvs'].get(target)
  if not lv:return f"LV {target} not found."
  activation=next((x for x in a if x in ('-a','--activate')),None)
  if activation and len(a)>=2:
   val=a[a.index(activation)+1]
   if not test:lv['active']='active' if val in ('y','yes') else 'inactive'
   return msg(f"{target}: activation state set to {val} (simulated).")
  return "Lab hint: lvchange -a y|n VG/LV toggles activation in the simulator."
 if cmd=='lvconvert':return "Conversion modes (thin, raid, snapshot, cache, etc.) are documented in the Flag Explorer; this simulator does not model data layout conversions."
 if cmd=='lvm':return "LVM dispatcher. Try: lvm help, lvm version, or a command such as pvs."
 return helptext(cmd)

st.title("🧪 LVM2 LAB")
st.caption("Interactive LVM2 command learning, simulated storage and source-code exploration")
with st.sidebar:
 st.markdown("### Lab navigation")
 page=st.radio("",["Dashboard","Command Playground","Flag Explorer","Storage Visualizer","Source Explorer","Guided Labs","Reset Simulation"],label_visibility="collapsed")
 st.markdown("---")
 st.markdown("**Safety boundary**")
 st.caption("All command execution is simulated in memory. This app never invokes real LVM binaries, touches block devices, or changes your host storage.")

if page=="Dashboard":
 c1,c2,c3=st.columns(3)
 c1.metric("Simulated PVs",sum(1 for d in state['devices'].values() if d['pv']))
 c2.metric("Volume Groups",len(state['vgs']))
 c3.metric("Logical Volumes",len(state['lvs']))
 st.markdown("### Learning path")
 st.markdown("**1 ·** Initialize PVs → **2 ·** Create a VG → **3 ·** Create an LV → **4 ·** Report, resize and remove → **5 ·** Explore the implementation")
 st.markdown("### Quick start")
 st.code("pvcreate /dev/sda\nvgcreate vg_lab /dev/sda\nlvcreate -L 4G -n work vg_lab\nlvs -o lv_name,vg_name,lv_size")
 st.info("Use the Playground to run these commands against virtual lab devices. Start with the Guided Labs for a structured walkthrough.")
 st.markdown("### Simulated devices")
 st.dataframe([{'device':k,'size_GB':v['size'],'PV initialized':v['pv'],'VG':v.get('vg','—')} for k,v in state['devices'].items()],use_container_width=True)

elif page=="Command Playground":
 st.markdown("### Terminal simulation")
 st.caption("Commands run against the app's in-memory model only. No real storage changes.")
 command=st.text_input("Command",placeholder="pvcreate /dev/sda",key="command_input")
 b1,b2=st.columns([1,4])
 if b1.button("Run command",type="primary"):
  result=simulate(command);st.session_state.output.append((command,result));state['history'].append(command)
 if b2.button("Clear output"):st.session_state.output=[]
 st.code("\n\n$ "+"\n".join(f"{c}\n{o}" for c,o in st.session_state.output[-15:]),language="bash")
 st.markdown("**Supported simulation:** pvcreate, pvremove, pvs, pvdisplay, vgcreate, vgextend, vgremove, vgs, vgdisplay, lvcreate, lvextend/lvresize (growth), lvremove, lvrename, lvchange, lvs/lvdisplay.")
 st.markdown("### Try a command")
 examples=["pvcreate /dev/sda","vgcreate vg_lab /dev/sda","lvcreate -L 3G -n demo vg_lab","lvs","lvextend -L 5G vg_lab/demo","pvs --reportformat json","lvremove vg_lab/demo"]
 for ex in examples:
  if st.button(ex,key="ex_"+ex):st.session_state.output.append((ex,simulate(ex)))

elif page=="Flag Explorer":
 st.markdown("### Flag & option reference")
 st.caption("A curated learning catalogue of commonly used and command-specific options—not a guarantee that every flag applies to every LVM2 release or command.")
 for group,items in FLAG_GROUPS.items():
  with st.expander(group,expanded=(group=='Global / common')):
   for flag,desc in items:st.markdown(f"**`{flag}`** — {desc}")
 st.markdown("### Command catalogue")
 selected=st.selectbox("Choose a command",list(COMMANDS.keys()))
 info=COMMANDS[selected]
 st.markdown(f"**{info[0]}**")
 st.code(info[1])
 st.write(info[2])
 st.markdown("### Flag combination examples")
 st.code("lvs -o lv_name,vg_name,lv_size --units g\npvs --reportformat json\nlvextend -L +2G -r vg_demo/data\nlvm -v lvdisplay vg_demo/data\npvcreate --test /dev/sdb")
 st.warning("Flags are command-specific. Consult the installed version's man page or `lvm --longhelp`; exact options and syntax can vary across releases and builds.")

elif page=="Storage Visualizer":
 st.markdown("### PV → VG → LV map")
 st.markdown("<div class='lvm-card'>Physical device → Physical Volume (PV) → Volume Group (VG / pool) → Logical Volume (LV) → filesystem / applications</div>",unsafe_allow_html=True)
 st.markdown("#### Physical devices / PVs")
 for dev,d in state['devices'].items():st.write(f"**{dev}** · {d['size']} GB · {'PV initialized' if d['pv'] else 'raw device'} · VG: {d.get('vg','—')}")
 st.markdown("#### Volume Groups")
 for name,vg in state['vgs'].items():
  st.markdown(f"**{name}** — total {vg['total']:.1f} GB · free {vg['free']:.1f} GB · PVs {vg['pvs']}")
  used=vg['total']-vg['free'];st.progress(min(max(used/vg['total'],0),1) if vg['total'] else 0,text=f"Allocated: {used:.1f} / {vg['total']:.1f} GB")
  for lvname,lv in state['lvs'].items():
   if lv['vg']==name:st.markdown(f"↳ **{lvname}** · {lv['size']:.1f} GB · {lv['active']}")
 st.markdown("#### Logical volumes")
 st.dataframe([{'LV':k,'VG':v['vg'],'size_GB':v['size'],'state':v['active']} for k,v in state['lvs'].items()],use_container_width=True)

elif page=="Source Explorer":
 st.markdown("### Explore the open-source implementation")
 st.markdown("LVM2 is a multi-component C project. The mirror repository includes `tools/`, `lib/`, `libdm/`, `daemons/`, `include/`, `man/`, `test/` and build/integration files.")
 st.markdown("[Open the LVM2 repository](https://github.com/lvmteam/lvm2) · [Upstream repository](https://gitlab.com/lvmteam/lvm2)")
 st.markdown("#### Repository map")
 paths={"tools/":"Command front-ends, dispatch, command-specific implementation and reporting command entry points.","lib/":"Core LVM library: metadata, device handling, allocation, reporting and shared command logic.","libdm/":"Userspace Device Mapper library and APIs.","daemons/":"Background components such as event/monitoring-related services.","include/":"Header files and interfaces used by the project.","man/":"Command and configuration documentation.","test/":"Tests, test infrastructure and regression cases.","configure / make templates":"Build configuration and generated build rules."}
 for p,d in paths.items():st.markdown(f"**`{p}`** — {d}")
 st.markdown("#### Suggested source-tracing route")
 st.code("git clone https://github.com/lvmteam/lvm2.git\ncd lvm2\nrg 'lvcreate|_lvcreate' tools lib\nrg 'command_name' tools\nless tools/lvcreate.c   # path may vary by source revision\nless man/lvcreate.8")
 st.warning("Use search rather than assuming a filename: implementation and registration locations may shift between revisions. Verify the exact call path in the checkout you use.")
 st.markdown("#### Source snippets / notes workspace")
 uploaded=st.file_uploader("Optional: upload a source file from your clone",type=["c","h","txt","md"])
 if uploaded:
  content=uploaded.getvalue().decode("utf-8",errors="replace")
  st.code(content[:20000],language="c")
 st.text_area("Write your tracing notes here",placeholder="Command entry → argument parsing → validation → library operation → metadata / DM interaction",height=140)
 st.markdown("#### Conceptual call flow")
 st.code("CLI / tools layer\n  └─ parse command & options\n      └─ validate inputs / context\n          └─ shared LVM library routines\n              └─ metadata & allocation logic\n                  └─ Device Mapper userspace interface\n                      └─ kernel Device Mapper (for real systems)")

elif page=="Guided Labs":
 st.markdown("### Guided exercises")
 labs={
 "Lab 1 — PV initialization":("pvcreate /dev/sda","Initialize one virtual device; inspect pvs."),
 "Lab 2 — Build a VG":("vgcreate vg_intro /dev/sda","Create a pool from the initialized PV."),
 "Lab 3 — Create an LV":("lvcreate -L 2G -n first vg_intro","Create a 2 GB LV; inspect lvs and the storage map."),
 "Lab 4 — Reporting flags":("lvs -o lv_name,vg_name,lv_size --units g","Explore column selection and size units."),
 "Lab 5 — Extend capacity":("lvextend -L 3G vg_intro/first","Grow the LV if VG free capacity permits."),
 "Lab 6 — Test mode":("lvextend --test -L 4G vg_intro/first","Observe the simulator's non-mutating preview."),
 "Lab 7 — Cleanup":("lvremove vg_intro/first","Remove LV, then VG, then PV labels as a cleanup sequence."),
 }
 for name,(cmd,desc) in labs.items():
  with st.expander(name):st.write(desc);st.code(cmd);st.write("Run this in the Command Playground. Compare the command output with the Storage Visualizer.")

elif page=="Reset Simulation":
 st.markdown("### Reset the virtual storage state")
 st.warning("This resets only the app's simulated devices, VGs, LVs and command output.")
 if st.button("Reset lab state",type="primary"):
  st.session_state.state={'devices':{'/dev/sda':{'size':20,'pv':False},'/dev/sdb':{'size':10,'pv':False},'/dev/sdc':{'size':10,'pv':False}},'vgs':{},'lvs':{},'history':[]};st.session_state.output=[];st.success("Simulation reset.")
