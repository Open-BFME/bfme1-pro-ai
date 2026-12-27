import itertools
from pathlib import Path
import subprocess
import tempfile
import unittest

import adapter
from bindings import BOUNDS


class AdapterTest(unittest.TestCase):
    def test_canonical(self):
        defaults = {k: v[1] for k, v in BOUNDS.items()}
        self.assertEqual(adapter.canonical(defaults), '')
        key = next(iter(defaults))
        for value in (-1, 10000, True, 2.0, '4', None):
            with self.assertRaises(ValueError):
                adapter.canonical({key: value})
        with self.assertRaises(ValueError):
            adapter.canonical({'bonus': 1})

    def test_native_and_python_agree(self):
        with tempfile.TemporaryDirectory() as tmp:
            native = adapter.stage(Path(tmp))
            self.assertFalse((native/'payload.bin').exists())
            self.assertEqual((native/'brain.cpp').read_text().count('configure_tune();'), 1)
            source = native/'test.cpp'
            source.write_text('''#include <stdio.h>
#include <stdlib.h>
static const char *input;
#define c_getenv(name) input
#define c_fflush fflush
#define c_fprintf fprintf
#define s_log stdout
#define fatal(why) exit(2)
#include "tune.h"
int main(int argc, char **argv) {
    input = argv[1];
    configure_tune();
    for (unsigned i = 0; i < sizeof(s_tune)/sizeof(s_tune[0]); ++i)
        printf("%s=%d\\n", s_tune[i].name, *s_tune[i].value);
    return 0;
}
''')
            exe = native/'test'
            subprocess.run(['c++', '-std=c++98', source, '-o', exe], check=True, timeout=15)
            keys = sorted(BOUNDS)
            for values in itertools.product(*(set(BOUNDS[k]) for k in keys)):
                text = adapter.canonical(dict(zip(reversed(keys), reversed(values))))
                output = subprocess.check_output([exe] + ([text] if text else []), text=True, timeout=2)
                ack = ['{"ev":"tune","params":"' + text + '"}'] if text else []
                self.assertEqual(output.splitlines(), ack + [f'{k}={v}' for k, v in zip(keys, values)])
            pair = adapter.canonical({k: high if default == low else low
                                      for k, (low, default, high) in BOUNDS.items()})
            key = keys[0]
            for bad in ('', 'bonus=5', pair.upper(), pair + ',', pair + ',' + pair,
                        ','.join(reversed(pair.split(','))), ' ' + pair, pair + ' ',
                        f'{key}={BOUNDS[key][1]}', f'{key}=99999999999999999999',
                        f'{key}=01', f'{key}=+1', f'{key}=-1', f'{key}=', f'{key}=1.5'):
                self.assertEqual(subprocess.run([exe, bad], timeout=2).returncode, 2, bad)


if __name__ == '__main__':
    unittest.main()
