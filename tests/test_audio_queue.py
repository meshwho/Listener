import unittest
from queue import Empty
from audio_queue import AudioQueue, AudioBlock, SPLIT, STOP, adaptive_preview_interval


class AudioQueueTests(unittest.TestCase):
    def test_fifo_and_commands(self):
        q = AudioQueue()
        q.put_audio(b"a", 0.1)
        q.put_control(SPLIT)
        q.put_audio(b"b", 0.1)
        q.put_control(STOP)
        self.assertEqual(q.get(0), AudioBlock(b"a", 0.1, 0))
        self.assertIs(q.get(0), SPLIT)
        self.assertEqual(q.get(0), AudioBlock(b"b", 0.1, 1))
        self.assertIs(q.get(0), STOP)
        self.assertEqual(q.stats(), (0.0, 0.0))
        with self.assertRaises(Empty):
            q.get(0)

    def test_overflow_preserves_commands(self):
        q = AudioQueue(max_seconds=0.3, max_blocks=3)
        q.put_audio(b"a", 0.1)
        q.put_control(SPLIT)
        for x in (b"b", b"c", b"d", b"e"):
            q.put_audio(x, 0.1)
        q.put_control(STOP)
        self.assertAlmostEqual(q.stats()[0], 0.3)
        self.assertAlmostEqual(q.stats()[1], 0.2)
        self.assertIs(q.get(0), SPLIT)
        self.assertEqual([q.get(0).sequence for _ in range(3)], [2, 3, 4])
        self.assertIs(q.get(0), STOP)

    def test_gap_and_cleanup(self):
        q = AudioQueue(max_blocks=1)
        q.put_audio(b"a", 0.1)
        self.assertEqual(q.get(0).sequence, 0)
        q.put_audio(b"b", 0.1)
        q.put_audio(b"c", 0.1)
        self.assertEqual(q.get(0).sequence, 2)
        q.clear_pending()
        self.assertAlmostEqual(q.stats()[1], 0.1)
        self.assertEqual(q.stats()[0], 0.0)

    def test_duration_limit(self):
        q = AudioQueue(max_seconds=0.3)
        q.put_audio(b"a", 0.2)
        q.put_audio(b"b", 0.2)
        self.assertEqual(q.get(0).data, b"b")
        self.assertAlmostEqual(q.stats()[1], 0.2)

    def test_control_coalescing(self):
        q = AudioQueue(max_blocks=2)
        for _ in range(1000):
            q.put_control(SPLIT)
            q.put_audio(b"x", 0.1)
        q.put_control(STOP)
        result = []
        while True:
            item = q.get(0)
            result.append(item)
            if item is STOP:
                break
        self.assertLessEqual(len(result), 6)
        self.assertEqual(sum(isinstance(x, AudioBlock) for x in result), 2)

    def test_adaptive_boundaries(self):
        for lag, expected in [(0, 0.8), (0.3, 0.8), (0.4, 1.6),
                              (0.5, 1.6), (0.6, 3.2), (1.9, 3.2),
                              (2.0, None), (30.0, None), (0.1, 0.8)]:
            self.assertEqual(adaptive_preview_interval(0.8, lag), expected)


if __name__ == "__main__":
    unittest.main()
