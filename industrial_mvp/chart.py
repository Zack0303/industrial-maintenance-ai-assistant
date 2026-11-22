"""Minimal SVG trend for synthetic historical measurements, with gap breaks."""
from industrial_mvp.contracts import parse_time

def temperature_svg(records):
    points=sorted([(parse_time(r['source_timestamp']).timestamp(),float(r['value'])) for r in records if r['metric']=='bearing_temp'])
    if not points:return None
    times=[p[0] for p in points];values=[p[1] for p in points]
    t0,t1=min(times),max(times);low,high=min(values),max(values)
    span=max(high-low,1.0);width=max(t1-t0,1.0)
    segments=[];current=[];dots=[];previous=None
    for t,v in points:
        if previous is not None and t-previous>1.5:
            segments.append(current);current=[]
        x=45+700*(t-t0)/width;y=185-150*(v-low)/span
        current.append((x,y));dots.append((x,y));previous=t
    if current:segments.append(current)
    lines=''.join('<polyline points="{}" fill="none" stroke="#1b6ca8" stroke-width="3"/>'.format(' '.join('{:.1f},{:.1f}'.format(x,y) for x,y in segment)) for segment in segments if len(segment)>1)
    circles=''.join('<circle cx="{:.1f}" cy="{:.1f}" r="3" fill="#1b6ca8"/>'.format(x,y) for x,y in dots)
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="780" height="220" viewBox="0 0 780 220">'
            '<rect width="780" height="220" fill="white"/><path d="M45 20 V185 H745" fill="none" stroke="#666"/>'
            '{}{}<text x="5" y="36" font-size="12">{:.1f}</text><text x="5" y="185" font-size="12">{:.1f}</text>'
            '<text x="45" y="210" font-size="12">Historical event time (UTC); bearing temperature degC</text></svg>').format(lines,circles,high,low)
