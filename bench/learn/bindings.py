"""Reviewed test-only bindings: name -> (low, default, high), all integral."""

BOUNDS = {'idle': (15, 40, 80), 'trip': (150, 300, 450)}


def bind(behaviours, replace_once):
    cavalry = behaviours/'cavalry.cpp'
    replace_once(cavalry, 'enum { IDLE_FOR = 40, TRIP = 300 };',
                 'const int IDLE_FOR = tune_idle, TRIP = tune_trip;')
