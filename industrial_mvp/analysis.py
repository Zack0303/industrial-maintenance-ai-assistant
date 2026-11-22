"""Bounded, deterministic synthetic window analysis for read-only data tools."""
from industrial_mvp.contracts import validate_window
from industrial_mvp.investigation import RULE_VERSION, _analyze_series, _validate_series

# These fields can be checked against the same rules run over already fetched
# records. They are candidate evidence, never verified maintenance conclusions.
ANALYSIS_FIELDS=('observations','hypotheses','data_quality','quality_findings','evidence_records')


def analyze_window(store,scenario,equipment,start,end,limit=1000):
    a,b=validate_window(equipment,'bearing_temp',start,end,limit)
    if not isinstance(scenario,str) or not scenario or len(scenario)>128:
        raise ValueError('scenario required')
    series={}
    for metric in ('bearing_temp','run_state'):
        result=store.query(scenario,equipment,metric,start,end,limit)
        _validate_series(result,scenario,equipment,metric,a,b)
        if not isinstance(result.get('records'),list) or len(result['records'])>limit or not isinstance(result.get('truncated'),bool):
            raise ValueError('invalid or unbounded result')
        for row in result['records']:
            if (not isinstance(row.get('delivery_id'),int) or isinstance(row.get('delivery_id'),bool) or row['delivery_id']<1
                or not isinstance(row.get('source'),str) or not row['source']
                or not isinstance(row.get('source_point'),str) or not row['source_point']):
                raise ValueError('record provenance required')
        series[metric]=result
    report={'observations':[],'hypotheses':[],'data_quality':[],'quality_findings':[],
            'evidence_records':[],'gaps':[],'recommendations':[]}
    _analyze_series(report,series,a,b)
    return {'synthetic':True,'scenario_id':scenario,'equipment_id':equipment,
            'window_start':a.isoformat(),'window_end_exclusive':b.isoformat(),
            'rule_version':RULE_VERSION,
            'status':'ok' if any(series[m]['records'] for m in series) else 'no_records',
            **{key:report[key] for key in ANALYSIS_FIELDS}}
