"""Export a compact, spreadsheet-friendly selection sheet with Chinese column names."""
from pathlib import Path
import csv

ROOT = Path(__file__).resolve().parents[1]


def compact(r):
    def ratio(prefix, field):
        n = 'success' if 'alert' in field else 'fail'
        return r[prefix+'_'+field]+'/'+r[prefix+'_'+n]

    def rate(prefix, field):
        a,b = map(int, ratio(prefix, field).split('/'))
        return f'{100*a/b:.1f}%'

    cols = {
        '版本':r['version'],
        '组别':{'main':'主组','early':'提前报警补充组','control':'对照'}[r['panel']],
        '策略':r['method'],
        '预先首选':{'v105':'主组首选','v115':'补充组首选'}.get(r['version'],''),
        '七组均低于20%':'通过' if r['qualifies']=='True' else '超限',
        '最高成功报警率':f"{100*float(r['max_rate']):.1f}%",
        '最高报警组':r['worst_batch'], '未达标分组':r['failed_groups'],
        '距超限还能多报的最少条数（负值表示已超限）':r['min_spare']
    }
    for scope, title in [('E_combined','RxR E'),('E_asena','E ASENA'),
                         ('E_streamvln','E StreamVLN'),('replay_combined','OpenNav 重跑'),
                         ('replay_asena','重跑 ASENA'),('replay_streamvln','重跑 StreamVLN'),
                         ('cached_combined','OpenNav 缓存'),('D_combined','RxR D 回顾'),
                         ('D_asena','D ASENA'),('D_streamvln','D StreamVLN'),
                         ('A_asena','A ASENA'),('A_streamvln','A StreamVLN'),('B_streamvln','B StreamVLN')]:
        for key, field in (('hit','失败检出'),('alert','成功报警')):
            # Include units so that spreadsheet applications do not convert counts to dates.
            cols[title+' '+field+'数'] = ratio(scope,key)+' 条'
            cols[title+' '+field+'率'] = rate(scope,key)
    cols.update({'E 拟停前检出':ratio('E_combined','early_hit')+' 条',
                 'E 拟停前成功报警':ratio('E_combined','early_alert')+' 条',
                 'E 每条平均请求数':r['E_calls'],
                 'E 每条请求耗时均值（秒）':r['E_call_seconds'],
                 'E 至首报或结束的请求数均值':r['E_until_first'],
                 'OpenNav 两次报警判断一致数':r['OpenNav_agreed']+'/200 条',
                 'OpenNav 两次都检出':r['OpenNav_combined_hit_both_runs']+'/75 条',
                 'OpenNav 任一次成功报警':r['OpenNav_combined_alert_either_run']+'/125 条'})
    return cols


if __name__ == '__main__':
    with (ROOT/'version_comparison.csv').open() as f:
        raw = sorted(csv.DictReader(f), key=lambda r:(
            r['qualifies']!='True', r['panel']=='control', -int(r['E_combined_hit']),
            int(r['E_combined_alert']), -int(r['replay_combined_hit'])))
    out = list(map(compact, raw))
    with (ROOT/'selection_zh.csv').open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, list(out[0]))
        w.writeheader()
        w.writerows(out)
