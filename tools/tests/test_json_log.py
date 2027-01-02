"""The JSON log lines are those that the package jsonformatter wrote before it was replaced."""
import json
import logging
import logging.config
import sys
from collections import OrderedDict
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2] / 'web')]
from json_log import JsonFormatter  # noqa: E402

FORMAT = OrderedDict([('time', 'asctime'), ('message', 'message'), ('level', 'levelname')])


def record(message, args=(), error=None):
    made = logging.LogRecord('studio', logging.ERROR, 'file.py', 1, message, args, error)
    made.created, made.msecs = 0, 5
    return made


def test_a_line_is_one_json_object_with_the_keys_in_order():
    line = JsonFormatter(FORMAT).format(record('a %s', ('b"ü\nc',)))
    assert '\n' not in line and line.endswith(', "message": "a b\\"\\u00fc\\nc", "level": "ERROR"}')
    assert list(json.loads(line)) == ['time', 'message', 'level'] and json.loads(line)['time'].endswith(',005')


def test_the_trace_of_an_error_is_in_the_message():
    try:
        1 / 0
    except ZeroDivisionError:
        message = json.loads(JsonFormatter(FORMAT).format(record('boom', error=sys.exc_info())))['message']
    assert message.startswith('boom\nTraceback (most recent call last):\n') and message.endswith('ZeroDivisionError: division by zero')


def test_it_works_from_a_settings_dictionary_as_in_the_docker_image():
    made = logging.config.DictConfigurator({'version': 1}).configure_formatter({'class': 'json_log.JsonFormatter', 'format': FORMAT})
    assert json.loads(made.format(record('x')))['message'] == 'x'
