"""Recheck exact current-job bodies using the already qualified per-wheel inspector.
The retained evidence is not wheel custody; current-body verification remains required.
"""
import wheel_archive_inspector_v2 as v2
import wheel_archive_inspector_v3 as v3
import wheel_archive_inspector_v4 as v4
import exact_windows_wheel_paths as exact

KEYS = ('filename','bytes','sha256','metadata_sha256')
def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def schema(row):
    identity=tuple(row[k] for k in KEYS)
    if identity==exact.SCIPY:
        return 3
    if identity==exact.SETUPTOOLS:
        return 4
    return 2

class RetainedInspection:
    def __init__(self, plan, evidence):
        rows=evidence['rows']
        self.by={r['filename']:r for r in rows}
        need(len(rows)==len(self.by)==len(plan['rows'])==42,'RETAINED_COUNT')
        need(set(self.by)=={r['filename'] for r in plan['rows']},'RETAINED_CLOSURE')
        self.inspectors={2:v2.InspectionBudget(),3:v3.InspectionBudget(),4:v4.InspectionBudget()}
        self.seen=set()
        self.expanded=self.notices=0
        for r in plan['rows']:
            e=self.by[r['filename']]
            need(all(r[k]==e[k] for k in KEYS) and schema(r)==e['inspector_schema'],'RETAINED_IDENTITY:'+r['filename'])
    def inspect(self,raw,row):
        e=self.by[row['filename']]
        need(row['filename'] not in self.seen,'RETAINED_DUPLICATE')
        selected=schema(row)
        need(all(row[k]==e[k] for k in KEYS) and selected==e['inspector_schema'],'RETAINED_DRIFT')
        try:
            result=self.inspectors[selected].inspect(raw,row)
        except ValueError as exc:
            raise ValueError('PUBLISHER_REFUSED:'+row['filename']+':'+str(exc)) from exc
        need(all(result[k]==e[k] for k in KEYS+('inspector_schema','members','directory_entries')),'RETAINED_RESULT_DRIFT')
        if selected>=3:
            need(result['exact_member_paths']==e['exact_member_paths'],'RETAINED_PATH_DRIFT')
        if selected==4:
            i=result['dist_info_inventory']
            need(i['complete'] and not i['missing_count'] and not i['foreign_count'] and
                 i['nested_count']==e['nested_count'] and i['inventory_sha256']==e['inventory_sha256'],'RETAINED_VENDOR_DRIFT')
        self.expanded+=result['expanded_bytes']
        self.notices+=result['notice_bytes']
        need(self.expanded<=v2.MAX_TOTAL and self.notices<=v2.MAX_NOTICES,'AGGREGATE_BUDGET')
        self.seen.add(row['filename'])
        return result
