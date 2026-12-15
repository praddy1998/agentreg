import unittest

from textkit import chunks, dates, duration, intervals, roman, slug, stats, words


class Basics(unittest.TestCase):
    def test_duration(self):
        self.assertEqual(duration.parse_duration("2h"), 7200)

    def test_slug(self):
        self.assertEqual(slug.slugify("abc"), "abc")

    def test_chunk(self):
        self.assertEqual(chunks.chunk([1, 2, 3, 4], 2), [[1, 2], [3, 4]])

    def test_median(self):
        self.assertEqual(stats.median([3, 1, 2]), 2)

    def test_roman(self):
        self.assertEqual(roman.to_roman(3), "III")

    def test_leap(self):
        self.assertTrue(dates.is_leap(2024))

    def test_merge(self):
        self.assertEqual(intervals.merge([(1, 3), (2, 5)]), [(1, 5)])

    def test_words(self):
        self.assertEqual(words.word_count("a b a"), {"a": 2, "b": 1})
