import json
from pathlib import Path
from controller import save_json
from apps import saved_apps

class Preferences:
    def __init__(self,path):
        self.path=Path(path)
        self.data=saved_apps(json.loads(self.path.read_text(encoding='utf-8'))) if self.path.exists() else {}
    def enabled(self,key):return bool(self.data.get(key,{}).get('enabled',False))
    def selected(self):
        return {k:{'name':v['name'],'paths':list(v['paths'])} for k,v in self.data.items() if v.get('enabled')}

    def set(self,row,enabled):
        updated=dict(self.data)
        updated[row['key']]={'enabled':enabled,'name':row['name'],'paths':list(row['paths'])}
        self.replace(updated)

    def replace(self,data):
        data=saved_apps(data)
        save_json(self.path,data)
        self.data=data

    def with_selection(self,selection):
        data={k:dict(v,enabled=False) for k,v in self.data.items()}
        data.update({k:dict(v,enabled=True) for k,v in selection.items()})
        return data

    def proxy_paths(self,rows,data=None):
        # Keep learned paths when an app exits; rediscovery handles updates/new children.
        paths=set()
        live={r['key']:r for r in rows}
        for key,pref in list((self.data if data is None else data).items()):
            if pref.get('enabled'):paths.update(live.get(key,pref)['paths'])
        return sorted(paths)
