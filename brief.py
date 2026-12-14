"""Optional local LLM selects an outline. Python renders verified facts only."""
import json
from pathlib import Path
import sys
import urllib.request

m=json.loads(Path(__file__).with_name('metrics.json').read_text())
facts={
 'gain':f"At 20 reviews per day the model identified {m['caught']} late orders versus {m['baseline']} by the distance rule.",
 'cost':f"Of {m['reviewed']} model flags, {m['reviewed']-m['caught']} were on time.",
 'coverage':f"The model missed {m['late']-m['caught']} of {m['late']} delays."}

def validate(plan):
    if type(plan)!=list or len(plan)!=2 or any(type(i)!=str or i not in facts for i in plan) or len(set(plan))<2:
        raise ValueError('Invalid outline')
    return plan

def outline(model):
    prompt='For a manager concerned about unnecessary reviews, select two distinct fact IDs in presentation order. Return only a JSON array of two IDs. '+json.dumps(facts)
    body=json.dumps(dict(model=model,prompt=prompt,stream=False,format={'type':'array','items':{'type':'string','enum':list(facts)},'minItems':2,'maxItems':2})).encode()
    request=urllib.request.Request('http://127.0.0.1:11434/api/generate',data=body,headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(request,timeout=30) as result:
        return validate(json.loads(json.load(result)['response']))

if __name__=='__main__':
    plan=['gain','cost']
    source='Fixed outline'
    if len(sys.argv)>1:
        try:
            plan=outline(sys.argv[1])
            source='Local model outline'
        except (OSError,ValueError,KeyError,TypeError):
            source='Fixed outline after local model failure'
    print(source,'| Synthetic backtest')
    for key in plan:
        print(facts[key])
    print('Test intervention impact in a controlled pilot before rollout.')
