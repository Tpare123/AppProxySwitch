"""Pure routing policy. No side effects."""
import copy
import ntpath

def normalize(path):
    return ntpath.normcase(ntpath.normpath(path)) if path else ''

def build_config(base, paths, group):
    cfg = copy.deepcopy(base)
    if not group or any(c in group for c in ',\r\n'):raise ValueError('请选择不含英文逗号或换行的代理组。')
    rules = []
    for path in sorted(set(paths), key=str.lower):
        if any(c in path for c in ',\r\n'):
            raise ValueError('程序路径包含规则不支持的字符：' + path)
        rules.append(f'PROCESS-PATH,{path},{group}')
    cfg['rules'] = rules + ['MATCH,DIRECT']
    cfg['mode'] = 'rule'
    cfg.setdefault('tun', {})['enable'] = True
    cfg['find-process-mode'] = 'always'
    return cfg

def restore_config(latest, baseline):
    cfg = copy.deepcopy(latest)
    cfg['mode'] = baseline['mode']
    cfg.setdefault('tun', {})['enable'] = baseline['tun_enabled']
    cfg['find-process-mode'] = baseline['find_process_mode']
    return cfg

def connection_matches(connection, paths):
    path = connection.get('metadata', {}).get('processPath', '')
    return bool(path) and normalize(path) in {normalize(p) for p in paths}
