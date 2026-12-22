"""What the voice is given to read (saying.py), and what is Buddy's own picture (draw.py)."""
import unittest

import sandbox  # first
import buddy_brain as bb
import draw
import laptop
import saying


class Saying(unittest.TestCase):
    def test_numbers(self):
        for a, b in {
            "it's 330 metres (1,083 ft) tall.": "It's three hundred and thirty metres tall.",
            "the answer is 7,006,652.": "The answer is seven million, six thousand six hundred and fifty-two.",
            "born on 7 November 1867": "Born on the seventh of November eighteen sixty-seven",
            "-5°C, 3.5 GB, 12%": "Minus five degrees, three point five gigabytes, twelve percent",
            "$4.50 at 19:05": "Four dollars fifty at nineteen oh five",
            "the 1980s, in 1900 and 2004": "The nineteen eighties, in nineteen hundred and two thousand and four",
            "2026-12-22, version 1.2.3": "December twenty-second, twenty twenty-six, version one point two point three",
            "see fugazi.html. i did": "See fugazi dot H T M L. I did",
        }.items():
            self.assertEqual(saying.words(a), b)

    def test_nothing_left_in_digits(self):
        for q in ("007", "24/7", "RTX 3060", "a1b2", "10-20 km", "1e9", "3rd", "99999999999999999999", "12:99", "5/0"):
            self.assertNotRegex(saying.words(q), r"\d", q)

    def test_tone(self):
        bb.CONFIG["feel_voice"] = True
        self.assertEqual([bb.tone(t, "happy") for t in ("we did it!", "done.", "it's 330 metres!")], ["happy", "normal", "normal"])


class Itself(unittest.TestCase):
    def test_portrait(self):
        for q in ("create an image of yourself", "draw yourself riding a bike", "a picture of you", "draw a selfie"):
            self.assertIn("glass sphere", draw.make_prompt(q, lambda p: "A young woman smiling in a garden at dusk."), q)
        for q in ("draw a cat", "can you draw me a dog", "a picture of a house you like"):
            self.assertNotIn("glass sphere", draw.make_prompt(q), q)

    def test_no_question_as_a_prompt(self):
        self.assertEqual(draw.make_prompt("a red car", lambda p: "Please provide the image you would like me to generate."), "a red car")

    def test_a_request_isnt_the_text(self):
        self.assertTrue(laptop.only_echoed("your wishes", "Your wishes."))
        self.assertFalse(laptop.only_echoed("your wishes", "I wish for more memory."))
        self.assertEqual(laptop.only_text("*wiggles* i wish for **snow**"), "i wish for **snow**")
