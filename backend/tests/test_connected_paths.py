import sys
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services.database import Database


class ConnectedPathTests(unittest.TestCase):
    def setUp(self):
        self.db = Database()

    def test_find_connected_path_merges_shortest_route(self):
        sample_paths = [
            {
                '_id': 'ab',
                'from_location': 'A',
                'to_location': 'B',
                'path_name': 'A-B',
                'coordinates': [[1, 1], [2, 2]],
                'steps': [{'instruction': 'Walk to B'}],
                'path_type': 'paved_path',
                'total_distance': 100,
                'estimated_time': 2,
                'is_accessible': True,
                'is_shortcut': False
            },
            {
                '_id': 'bc',
                'from_location': 'B',
                'to_location': 'C',
                'path_name': 'B-C',
                'coordinates': [[2, 2], [3, 3]],
                'steps': [{'instruction': 'Walk to C'}],
                'path_type': 'paved_path',
                'total_distance': 120,
                'estimated_time': 3,
                'is_accessible': True,
                'is_shortcut': False
            },
            {
                '_id': 'cd',
                'from_location': 'C',
                'to_location': 'D',
                'path_name': 'C-D',
                'coordinates': [[3, 3], [4, 4]],
                'steps': [{'instruction': 'Walk to D'}],
                'path_type': 'paved_path',
                'total_distance': 80,
                'estimated_time': 2,
                'is_accessible': True,
                'is_shortcut': False
            },
            {
                '_id': 'ae',
                'from_location': 'A',
                'to_location': 'E',
                'path_name': 'A-E',
                'coordinates': [[1, 1], [5, 5]],
                'steps': [{'instruction': 'Walk to E'}],
                'path_type': 'paved_path',
                'total_distance': 300,
                'estimated_time': 5,
                'is_accessible': True,
                'is_shortcut': False
            },
            {
                '_id': 'ed',
                'from_location': 'E',
                'to_location': 'D',
                'path_name': 'E-D',
                'coordinates': [[5, 5], [4, 4]],
                'steps': [{'instruction': 'Walk to D from E'}],
                'path_type': 'paved_path',
                'total_distance': 200,
                'estimated_time': 4,
                'is_accessible': True,
                'is_shortcut': False
            }
        ]

        self.db.get_path_between = lambda from_location, to_location: None
        self.db.get_all_paths = lambda: sample_paths

        result = self.db.find_connected_path('A', 'D')

        self.assertIsNotNone(result)
        self.assertEqual(result['from_location'], 'A')
        self.assertEqual(result['to_location'], 'D')
        self.assertEqual(result['segment_count'], 3)
        self.assertEqual(result['total_distance'], 300)
        self.assertEqual(result['estimated_time'], 7)
        self.assertEqual(result['coordinates'], [[1, 1], [2, 2], [3, 3], [4, 4]])
        self.assertEqual(
            [segment['path_name'] for segment in result['segments']],
            ['A-B', 'B-C', 'C-D']
        )

    def test_find_connected_path_supports_reverse_segments(self):
        sample_paths = [
            {
                '_id': 'ab',
                'from_location': 'A',
                'to_location': 'B',
                'path_name': 'A-B',
                'coordinates': [[1, 1], [2, 2]],
                'steps': [{'instruction': 'Turn left at the corner'}],
                'path_type': 'paved_path',
                'total_distance': 100,
                'estimated_time': 2,
                'is_accessible': True,
                'is_shortcut': False
            },
            {
                '_id': 'bc',
                'from_location': 'B',
                'to_location': 'C',
                'path_name': 'B-C',
                'coordinates': [[2, 2], [3, 3]],
                'steps': [{'instruction': 'Continue to C'}],
                'path_type': 'paved_path',
                'total_distance': 100,
                'estimated_time': 2,
                'is_accessible': True,
                'is_shortcut': False
            }
        ]

        self.db.get_path_between = lambda from_location, to_location: None
        self.db.get_all_paths = lambda: sample_paths

        result = self.db.find_connected_path('C', 'A')

        self.assertIsNotNone(result)
        self.assertEqual(result['segment_count'], 2)
        self.assertEqual(result['coordinates'], [[3, 3], [2, 2], [1, 1]])
        self.assertEqual(result['segments'][0]['from_location'], 'C')
        self.assertEqual(result['segments'][0]['to_location'], 'B')
        self.assertEqual(result['segments'][1]['from_location'], 'B')
        self.assertEqual(result['segments'][1]['to_location'], 'A')


if __name__ == '__main__':
    unittest.main()
