"""Rebuild the DispatchIQ retrospective review from scratch."""
from pathlib import Path
import os
for key in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:
    os.environ[key]='1'
import json
import duckdb
import numpy as np
import pandas as pd
from scipy.special import expit
from scipy.stats import bootstrap
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.inspection import permutation_importance

os.chdir(Path(__file__).resolve().parent)
data=Path('data')
data.mkdir(exist_ok=True)
features=['km','promise_days','units','load','pace','weekend','rain_forecast']
def simulate():
    rng=np.random.default_rng(42)
    days=pd.date_range('2025-01-01', periods=180)
    hubs=pd.MultiIndex.from_product([days,['Mumbai','Pune','Delhi','Bengaluru']],names=['booked','hub']).to_frame(index=False)
    hubs['staff']=rng.integers(12,26,len(hubs))
    hubs['backlog']=rng.integers(100,420,len(hubs))
    orders=hubs[['booked','hub']].loc[hubs.index.repeat(25)].reset_index(drop=True)
    n=len(orders)
    orders['order_id']=np.arange(10001,10001+n)
    orders['km']=rng.integers(20,901,n)
    orders['promise_days']=np.clip(np.ceil(orders.km/330)+rng.choice([-1,0,1,2],n,p=[.12,.43,.35,.1]),1,5).astype(int)
    orders['rain_forecast']=rng.beta(2,4,n).round(2)
    ids=np.repeat(orders.order_id.to_numpy(),rng.integers(1,5,n))
    items=pd.DataFrame(dict(order_id=ids,qty=rng.integers(1,4,len(ids)),price_inr=rng.integers(80,2001,len(ids))))
    for name,df in [('orders',orders),('items',items),('hubs',hubs)]:
        df.to_csv(data/(name+'.csv'),index=False)
    # The simulator knows the hidden risk process. The estimator sees only features.
    x=extract()
    z=(-3.4+0.009*(x.pace-170)+.10*(x.load-10)+1.6*x.rain_forecast+
       .08*x.units+.45*x.weekend+1.3*((x.load>17)&(x.pace>230)))
    late=rng.random(n)<expit(z)
    actual=x.promise_days+np.where(late,rng.integers(1,4,n),0)
    pd.DataFrame(dict(order_id=x.order_id,actual_days=actual)).to_csv(data/'outcomes.csv',index=False)

def extract():
    con=duckdb.connect()
    for name in ['orders','hubs','items']:
        con.execute(f"CREATE VIEW {name} AS SELECT * FROM read_csv_auto('data/{name}.csv')")
    frame=con.sql(Path('features.sql').read_text()).df()
    assert len(frame)==18000 and frame.order_id.is_unique and not frame.isna().any().any()
    assert frame.value_inr.sum()==con.sql('select sum(qty*price_inr) from items').fetchall()[0][0]
    assert frame.staff.min()>0 and frame.promise_days.min()>0
    return frame

def daily(frame,score,k=20):
    ordered=frame.assign(score=score).sort_values(['booked','score','order_id'],ascending=[True,False,True])
    return ordered.groupby('booked').head(k).groupby('booked').late.sum()

def run():
    simulate()
    x=extract().merge(pd.read_csv(data/'outcomes.csv'),on='order_id',validate='one_to_one')
    assert len(x)==18000 and x.actual_days.between(1,8).all()
    x['late']=(x.actual_days>x.promise_days).astype(int)
    # Eight-day gaps allow the longest possible delivery to finish.
    train=x.iloc[:10000]
    valid=x.iloc[10800:13800]
    test=x.iloc[14600:].copy()
    assert set(features).isdisjoint(['late','actual_days','order_id'])
    def fit(rows,leaves,steps):
        return HistGradientBoostingClassifier(max_leaf_nodes=leaves,max_iter=steps,
                learning_rate=.08,early_stopping=False,random_state=42).fit(rows[features],rows.late)
    trials=[]
    for leaves in [5,12,24]:
        for steps in [50,100]:
            p=fit(train,leaves,steps).predict_proba(valid[features])[:,1]
            trials.append([int(daily(valid,p).sum()),leaves,steps])
    best,leaves,steps=max(trials,key=lambda t:t[0])
    model=fit(x.iloc[:13800],leaves,steps)
    p=model.predict_proba(test[features])[:,1]
    test['risk']=p
    test['rule']=test.pace
    diff=daily(test,p)-daily(test,test.rule)
    ci=bootstrap((diff.to_numpy(),),np.mean,method='percentile',rng=np.random.default_rng(42)).confidence_interval
    imp=permutation_importance(model,test[features],test.late,scoring='average_precision',n_repeats=5,random_state=42)
    report=dict(train_end=str(train.booked.max().date()),validation_start=str(valid.booked.min().date()),
        validation_end=str(valid.booked.max().date()),test_start=str(test.booked.min().date()),
        test_end=str(test.booked.max().date()),trials=trials,leaves=leaves,steps=steps,
        late=int(test.late.sum()),reviewed=20*len(diff),caught=int(daily(test,p).sum()),
        baseline=int(daily(test,test.rule).sum()),interval=list(ci),auc=roc_auc_score(test.late,p),
        ap=average_precision_score(test.late,p),importance=dict(zip(features,imp.importances_mean)))
    print(json.dumps(report,indent=2))
    Path('metrics.json').write_text(json.dumps(report,indent=2))
    test['booked']=test.booked.dt.strftime('%Y-%m-%d')
    test.to_csv('predictions.csv',index=False)
    rows=test[['booked','order_id','hub','km','promise_days','units','load','rain_forecast','risk','late']].to_json(orient='values',double_precision=14)
    template=Path('template.html').read_text(encoding='utf8')
    Path('DispatchIQ.html').write_text(template.replace('__ROWS__',rows).replace('__REPORT__',json.dumps(report)),encoding='utf8')
if __name__=='__main__':
    run()
