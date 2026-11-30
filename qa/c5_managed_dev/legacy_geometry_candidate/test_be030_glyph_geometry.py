"""Pure controls for the held BE-030 geometry proposal; no native imports."""
import unittest
from copy import deepcopy
from tools.pdf_legacy_table_geometry import require_legacy_table_geometry, _spans, _union

VALUES = [('West', 710.0), ('South', 405.0), ('North', 380.0), ('East', 310.0)]


def fixture():
    # Coordinates transcribed from the bounded receipt, page 3, run 46236260867.
    pages = [{'page': i, 'width': 595.276, 'height': 841.89, 'matches': []} for i in (1, 2, 3)]
    def add(token, bounds):
        pages[2]['matches'].append({'token': token, 'bounds': list(bounds)})
    for token, bounds in (
        ('Label', (55.548,426.13,72.82,431.582)), ('Value',(309.668,426.13,328.508,431.582)),
        ('Measure',(55.555,56.13,83.868,61.583)), ('Verified value',(309.668,56.04,354.765,61.583)),
        ('Verified observations',(49,395.536,180.586,405.143)),
        ('Saved chart visualization',(49.468,168.536,203.453,178.156)),
        ('Methodology and limitations',(49.923,689.692,224.617,701.717)),
        ('West',(150.395,333.988,166.208,339.077)), ('West',(55.108,448.556,75.439,455.099)),
        ('South',(260.023,333.904,277.523,339.077)), ('South',(55.405,467.448,77.905,474.099)),
        ('North',(371.397,333.988,387.504,339.077)), ('North',(55.684,486.556,76.393,493.099)),
        ('East',(483.541,333.988,496.946,339.077)), ('East',(55.711,505.556,72.946,512.099)),
        ('710.0',(310.061,448.529,331.724,455.099)), ('405.0',(309.755,467.529,331.724,474.099)),
        ('380.0',(310.016,486.529,331.724,493.108)), ('310.0',(310.016,505.529,331.724,512.108))):
        add(token, bounds)
    return pages


class Controls(unittest.TestCase):
    def test_observed_coordinates(self):
        self.assertTrue(require_legacy_table_geometry(fixture(), VALUES))

    def test_separator_variants(self):
        for sep in (' ', '\n', '\r\n', '\t'):
            self.assertEqual([x[0] for x in _spans('Label'+sep+'Value', ('Label','Value'))], ['Label','Value'])
            self.assertEqual([x[0] for x in _spans('Verified'+sep+'value', ('Verified value',))], ['Verified value'])

    def test_substrings_not_cells(self):
        self.assertEqual(_spans('Labels 1710.0 710.01 Northwest', ('Label','710.0','West')), [])

    def test_union(self):
        self.assertEqual(_union([(1,2,3,4),(4,1,6,5)]), (1,1,6,5))
        with self.assertRaises(ValueError): _union([(1,2,1,4)])

    def test_negative_controls(self):
        def refuse(edit):
            pages = fixture(); edit(pages)
            with self.assertRaises(ValueError): require_legacy_table_geometry(pages, VALUES)
        def reorder(p):
            cells = p[2]['matches']
            for i, j in ((8, 10), (15, 16)):
                cells[i]['bounds'], cells[j]['bounds'] = cells[j]['bounds'], cells[i]['bounds']
        edits = {
            'four_pages': lambda p: p.append(deepcopy(p[0])),
            'wrong_page': lambda p: p[1]['matches'].append(p[2]['matches'].pop(0)),
            'duplicate_header': lambda p: p[2]['matches'].append(deepcopy(p[2]['matches'][0])),
            'duplicate_other_page': lambda p: p[1]['matches'].append(deepcopy(p[2]['matches'][0])),
            'missing_metric': lambda p: p[2]['matches'].pop(2),
            'missing_row': lambda p: p[2]['matches'].pop(),
            'wrong_value': lambda p: p[2]['matches'][-1].update(token='311.0'),
            'duplicate_row': lambda p: p[2]['matches'].append(deepcopy(p[2]['matches'][-1])),
            'wrong_order': reorder,
            'misaligned_row': lambda p: p[2]['matches'][-1].update(bounds=[310,515,332,522]),
            'wrong_column': lambda p: p[2]['matches'][-1].update(bounds=[350,505.529,370,512.108]),
            'vertical_header': lambda p: p[2]['matches'][1].update(bounds=[309,437,329,443]),
            'clipped_cell': lambda p: p[2]['matches'][-1].update(bounds=[580,505,600,512]),
            'missing_chart': lambda p: p[2]['matches'].pop(5),
            'missing_methodology': lambda p: p[2]['matches'].pop(6),
            'nonfinite': lambda p: p[2]['matches'][0].update(bounds=[float('nan'),426,73,432]),
        }
        for name, edit in edits.items():
            with self.subTest(name=name): refuse(edit)
