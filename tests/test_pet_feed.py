"""Treat toss: the manual-feed command goes straight to the camera."""

from __future__ import annotations

import base64
import importlib
import json
import unittest
from unittest.mock import Mock

from debug_tools.bootstrap import _bootstrap_integration_modules

MODULES = _bootstrap_integration_modules()
COORDINATOR = MODULES["coordinator"].CloudEdgeMeariCoordinator
API = importlib.import_module("custom_components.cloudplus.api")
CONST = importlib.import_module("custom_components.cloudplus.const")
COMMANDS = importlib.import_module("custom_components.cloudplus.meari_commands")


def make_client() -> object:
    client = object.__new__(API.MeariApiClient)
    client._openapi_get = Mock(return_value={"action": "set"})
    return client


def decoded_params(client) -> dict:
    params = client._openapi_get.call_args.args[1]
    return json.loads(base64.b64decode(params["params"]))


class SendDeviceCommandTests(unittest.TestCase):
    def test_command_is_sent_directly_not_via_the_server(self):
        client = make_client()
        self.assertTrue(client.send_device_command("ppscc1234", 845, "{}"))
        path, params = client._openapi_get.call_args.args
        self.assertEqual(path, "/openapi/device/config")
        self.assertNotIn("target", params)
        self.assertEqual(params["action"], "set")
        self.assertEqual(decoded_params(client)["iot"], {"845": "{}"})

    def test_whole_numbers_are_sent_as_json_numbers(self):
        # The official app sends {"845": 1}, not {"845": "1"}.
        for value in (1, "1"):
            client = make_client()
            client.send_device_command("ppscc1234", 845, value)
            self.assertEqual(decoded_params(client)["iot"], {"845": 1})

    def test_error_reply_is_a_failure(self):
        client = make_client()
        client._openapi_get.return_value = {"errid": 7}
        self.assertFalse(client.send_device_command("ppscc1234", 845, "{}"))


class CoordinatorFeedTests(unittest.TestCase):
    def make(self, iot=None):
        coord = COORDINATOR.__new__(COORDINATOR)
        coord._iot_data = iot or {}
        coord._sn_num = "ppscc1234"
        coord._api = Mock()
        coord._api.send_device_command.return_value = True
        return coord

    def test_pet_feed_sends_the_manual_feed_code(self):
        coord = self.make()
        self.assertTrue(coord.pet_feed())
        coord._api.send_device_command.assert_called_once_with(
            "ppscc1234", COMMANDS.PET_FEED, CONST.PET_FEED_VALUE
        )
        self.assertEqual(COMMANDS.PET_FEED, 845)

    def test_pet_feed_without_a_session_fails_quietly(self):
        coord = self.make()
        coord._api = None
        self.assertFalse(coord.pet_feed())

    def test_feeder_detected_from_reported_pet_codes(self):
        self.assertFalse(self.make({}).has_pet_feeder)
        self.assertTrue(self.make({COMMANDS.PET_THROW_WARNING: 1}).has_pet_feeder)
        self.assertTrue(self.make({COMMANDS.PET_FEED_2: 1}).has_pet_feeder)


if __name__ == "__main__":
    unittest.main()
