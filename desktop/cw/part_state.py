"""Editor-only locking and unique ordinary part names."""
import copy,re

def next_label(shapes,kind):
    used=[]
    for shape in shapes:
        match=re.fullmatch(re.escape(kind)+r' (\d+)',shape.get('label',''))
        if match:used.append(int(match.group(1)))
    return f'{kind} {max(used,default=0)+1}'

def protect_locked(operation,shapes,*args,**kwargs):
    temporary=copy.deepcopy(shapes)
    for shape in temporary:
        if shape.get('locked'):
            shape['_lock_original_mode']=shape['mode'];shape['mode']='NoCollision'
    result,stats=operation(temporary,*args,**kwargs)
    for shape in result:
        if '_lock_original_mode' in shape:shape['mode']=shape.pop('_lock_original_mode')
    before=sum(s['mode']!='NoCollision' for s in shapes)
    if isinstance(stats,dict):stats.update(before=before,after=sum(s['mode']!='NoCollision' for s in result))
    else:stats=before
    return result,stats
