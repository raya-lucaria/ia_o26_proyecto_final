import unittest

from transport import BEGIN, END, parse_output, require_mutation_prerequisites


STATE = {"world": True, "map": True, "fort": True, "paused": True,
         "citizens": 7, "year": 5, "year_tick": 16807, "frame": 7, "orders": 0}


class TransportTests(unittest.TestCase):
    def test_multiline_json_and_noise(self):
        import json
        output = "noise\n" + BEGIN + "\n" + json.dumps(STATE, indent=2) + "\n" + END
        self.assertEqual(parse_output(output), STATE)

    def test_lua_traceback_even_on_zero_exit(self):
        with self.assertRaises(RuntimeError):
            parse_output("stack traceback:\n", returncode=0)

    def test_schema_and_trailing_data(self):
        with self.assertRaises(ValueError):
            parse_output(BEGIN + '\n{"world":true}\n' + END)
        with self.assertRaises(ValueError):
            parse_output(BEGIN + '\n{} {}\n' + END)

    def test_mutation_gate(self):
        with self.assertRaises(RuntimeError):
            require_mutation_prerequisites(STATE)
        with self.assertRaises(RuntimeError):
            require_mutation_prerequisites({**STATE, "paused": False}, True)
        require_mutation_prerequisites(STATE, True)


if __name__ == "__main__":
    unittest.main()
