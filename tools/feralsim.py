#!/usr/bin/env python3
"""Compare level 60 Feral druid talent builds in WoWSims Forever (cat solo/raid, bear 5-man).

  tools/feralsim.py [TALENT_STRING ...]   # built-in builds plus any given, e.g. 050022-50200302123112125011-055

Talent string: balance-feral-restoration digits, in the order of ui/sim/talents/trees/druid.json.
Needs data/wowsims/v1.0.131/wowsimcli and data/wowsims/src-v1.0.131 (see notes/tools-and-sources.md).
Level 60 only; same pre-raid gear for every build; enemies are generic, so compare builds, not absolute numbers.
"""
import json,os,re,subprocess,sys,tempfile
from concurrent.futures import ThreadPoolExecutor
os.environ['DO_NOT_TRACK']='1'  # no crash reports
D=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'data','wowsims')
W=os.path.join(D,'v1.0.131','wowsimcli')
S=os.path.join(D,'src-v1.0.131','ui','specs','druid','')
TMP=tempfile.mkdtemp(prefix='feralsim')
body=lambda f:open(f).read().split('\n',1)[1]
gear='gear:\n'+''.join('  '+l+'\n' for l in body(S+'feralbear/gear_sets/hybrid.gear.siml').splitlines() if l.strip())
def apl(spec):
    t=open(S+f'{spec}/apls/adaptive.apl.siml').read().splitlines()
    t=[l for l in t if not l.startswith(('siml ','spec ','type ')) ]
    return t
def setup(spec,tal,buffs,n,dur,lvl,armor,hp,dmg,opt,iters=20000):
    a=apl(spec); 
    simple=[l for l in a if l.startswith('simple:')]; a=[l for l in a if not l.startswith('simple:')]
    # split var lines into apl: block
    i=next(k for k,l in enumerate(a) if l.startswith('prepull:'))
    vars_='apl:\n'+''.join('  '+l+'\n' for l in a[:i])
    rest='\n'.join(a[i:])
    tg=''.join(f'''  targets(name="T{k}", level={lvl}, stats(attack_power=300, armor={armor}, health={hp}), min_base_damage={dmg}, damage_spread=0.3, swing_speed=2, parry_haste)\n''' for k in range(n))
    return f'''siml 1
spec feral_{'cat' if spec=='feralcat' else 'bear'}_druid
talents "{tal}"

settings:
  race high_order_skyborne
  reaction_time 150ms 350ms
  distance_from_target 5
{opt}
{gear}
{buffs}
sim: iterations {iters}

encounter:
  duration {dur}
  duration_variation {dur*0.1:g}
{tg}
{vars_}
{rest}
'''
B={
'A plan (Rend&Tear)':'050022-50200302123112125011-055',
'B Natural Reaction':'050022-50200302123112120511-055',
'C wowsims hybrid':'050012-50230302123110125011-055',
'D wowsims cat':'050021-53200032123012125001-055',
'E wowsims bear':'-50230332123110125511-055',
'F timesaver level':'05002-15230032123012125001-055',
'G A w/ FeralInst not ThickHide':'050022-50230002123112125011-055',
'H A w/ ShredAtk not ThickHide':'050022-50200032123112125011-055',
'I A no Balance -> NatReact5 +FI3':'-50230302123112125511-055',
}
solo='raid_buffs: mark_of_the_wild\n'
party='raid_buffs:\n  mark_of_the_wild, power_word_fortitude, arcane_intellect\nbuffs:\n  greater_blessing_of_might 1\n'
raid=party.replace('arcane_intellect','arcane_intellect, prayer_of_spirit, windfury_totem\n  strength_of_earth_totem 1\n  battle_shout 1')+'debuffs: sunder_armor, judgement_of_wisdom\n'
tank='  in_front_of_target\n  tanks player1\n  healing_model(hps=350, cadence_seconds=1.5, cadence_variation=0.5, burst_window=6)'
SC={
'solo cat 15s':('feralcat',solo,1,15,60,3566,4365,150,'  cannot_shred_target'),
'solo cat 45s':('feralcat',solo,1,45,61,3622,15000,150,'  cannot_shred_target'),
'raid cat 180s':('feralcat',raid,1,180,63,3731,1000000,400,'  assume_bleed_active'),
'5man bear 1T':('feralbear',party,1,60,62,3677,50000,500,tank),
'5man bear 3T':('feralbear',party,3,30,61,3622,20000,220,tank),
}
def one(a):
    b,s=a; sp,bf,n,d,l,ar,hp,dm,o=SC[s]
    f=os.path.join(TMP,re.sub(r'\W','_',b+s))
    open(f+'.siml','w').write(setup(sp,B[b],bf,n,d,l,ar,hp,dm,o,10000))
    r=subprocess.run([W,'sim','--infile',f+'.siml','--outfile',f+'.json'],capture_output=True,text=True)
    try:
        p=json.load(open(f+'.json')); 
        if p.get('error'): return a,str(p['error'])[:300]
        p=p['raidMetrics']['parties'][0]['players'][0]
        return a,{'dps':p['dps']['avg'],'sd':p['dps'].get('stdev',0),'tps':p['threat']['avg'],'dtps':p['dtps']['avg'],'death':p.get('chanceOfDeath',0),'act':[(x['id'],x['targets']) for x in p['actions']]}
    except Exception as e: return a,(r.stderr+r.stdout)[:400]+str(e)
if __name__=='__main__':
    for a in sys.argv[1:]: B[a]=a
    with ThreadPoolExecutor(4) as ex: R=dict(ex.map(one,[(b,s) for b in B for s in SC]))
    for s in SC:
        print('##',s)
        for b in B:
            r=R[b,s]
            print(f"  {b:34}",r if isinstance(r,str) else f"dps {r['dps']:7.1f} ±{r['sd']/100:.1f}  tps {r['tps']:7.1f}  dtps {r['dtps']:6.1f} death {r['death']:.3f}")
