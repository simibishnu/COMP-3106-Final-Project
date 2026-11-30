import unittest

from PIL import Image

from visualize_solver import create_agent_view


class AgentViewTests(unittest.TestCase):
    def test_only_observed_cells_retain_the_puzzle_image(self):
        source = Image.new("RGB", (4, 4))
        source.putpixel((0, 0), (255, 0, 0))
        source.putpixel((2, 0), (0, 255, 0))
        source.putpixel((0, 2), (0, 0, 255))
        source.putpixel((2, 2), (255, 255, 0))
        bounds = [
            [(0, 0, 1, 1), (2, 0, 3, 1)],
            [(0, 2, 1, 3), (2, 2, 3, 3)],
        ]

        view = create_agent_view(
            source,
            [[-1, 1], [1, -1]],
            bounds,
        )

        self.assertEqual(view.getpixel((0, 0)), (184, 184, 184))
        self.assertEqual(view.getpixel((2, 2)), (184, 184, 184))
        self.assertEqual(view.getpixel((2, 0)), (0, 255, 0))
        self.assertEqual(view.getpixel((0, 2)), (0, 0, 255))
