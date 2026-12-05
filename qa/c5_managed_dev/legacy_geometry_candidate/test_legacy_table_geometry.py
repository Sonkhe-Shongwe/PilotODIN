import unittest
from types import SimpleNamespace as NS
from legacy_table_geometry import require_legacy_table_geometry

VALUES = [('West', 710.0), ('South', 405.0), ('North', 380.0), ('East', 310.0)]


def cell(text, x, y):
    return NS(text=text, bounds=(x, y, x + 40, y + 8))


def fixture():
    pages = [NS(text='body', width=595, height=842, regions=[]) for _ in range(3)]
    p = pages[2]
    p.text = 'Measure Verified value Saved chart visualization Label Value Methodology and limitations'
    p.regions = [cell('Measure', 55, 100), cell('Verified value', 310, 100),
                 cell('Label', 55, 400), cell('Value', 310, 400)]
    for i, (label, value) in enumerate(VALUES):
        p.regions.extend([cell(label, 55, 420 + i * 20), cell(str(value), 310, 420 + i * 20)])
    return pages


class LegacyGeometryControls(unittest.TestCase):
    def test_horizontal_header_without_newline(self):
        self.assertTrue(require_legacy_table_geometry(fixture(), VALUES))

    def test_original_newline_also_works(self):
        p = fixture()
        p[2].text = p[2].text.replace('Label Value', 'Label\nValue')
        self.assertTrue(require_legacy_table_geometry(p, VALUES))

    def test_wrong_page(self):
        p = fixture(); p[1].regions = p[2].regions[2:4]; del p[2].regions[2:4]
        with self.assertRaises(ValueError): require_legacy_table_geometry(p, VALUES)

    def test_missing_row(self):
        p = fixture(); p[2].regions.pop()
        with self.assertRaises(ValueError): require_legacy_table_geometry(p, VALUES)

    def test_wrong_value(self):
        p = fixture(); p[2].regions[-1].text = '311.0'
        with self.assertRaises(ValueError): require_legacy_table_geometry(p, VALUES)

    def test_duplicate_header(self):
        p = fixture(); p[1].regions = p[2].regions[2:4]
        with self.assertRaises(ValueError): require_legacy_table_geometry(p, VALUES)

    def test_reordered_rows(self):
        p = fixture(); p[2].regions[4].text, p[2].regions[6].text = 'South', 'West'
        p[2].regions[5].text, p[2].regions[7].text = '405.0', '710.0'
        with self.assertRaises(ValueError): require_legacy_table_geometry(p, VALUES)

    def test_misaligned_row(self):
        p = fixture(); p[2].regions[-1] = cell('310.0', 310, 500)
        with self.assertRaises(ValueError): require_legacy_table_geometry(p, VALUES)

    def test_clipped_cell(self):
        p = fixture(); p[2].regions[-1] = cell('310.0', 580, 480)
        with self.assertRaises(ValueError): require_legacy_table_geometry(p, VALUES)

    def test_missing_metric_header(self):
        p = fixture(); p[2].regions.pop(0)
        with self.assertRaises(ValueError): require_legacy_table_geometry(p, VALUES)

    def test_merged_header_refuses(self):
        p = fixture(); p[2].regions[2:4] = [cell('Label Value', 55, 400)]
        with self.assertRaises(ValueError): require_legacy_table_geometry(p, VALUES)

    def test_four_pages_refuse(self):
        p = fixture(); p.append(p[0])
        with self.assertRaises(ValueError): require_legacy_table_geometry(p, VALUES)
