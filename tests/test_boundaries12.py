import unittest
import sys
from pathlib import Path

# The repository-level demo is separate from the installed library.
sys.path.append(str(Path(__file__).resolve().parents[1]))
import paired  # establish the local source path
from unittest.mock import Mock, patch

from mcpsh.adapters.transports import (
    AnthropicMessagesTransport, OpenAIChatTransport, TransportFailure,
)
from mcpsh.server import ReferenceServer


class Boundaries(unittest.TestCase):
    def test_synthetic_only(self):
        with patch("mcpsh.server.FixtureBroker") as broker:
            for scope in ("filesystem-posix", "unknown"):
                with self.assertRaisesRegex(ValueError, "synthetic fixture"):
                    ReferenceServer("permissive", platform_scope=scope)
            config = dict(root="/tmp/isolated", fixture_id="a"*32, fixture_payload_sha256="0"*64)
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                ReferenceServer("permissive", platform_scope="filesystem-posix",
                                filesystem_config=config)
            broker.assert_not_called()
            from mcpsh.broker.fixtures import fixture_payload_hash, normalize_fixture_payload
            config["fixture_payload_sha256"] = fixture_payload_hash(normalize_fixture_payload(None))
            broker.side_effect = RuntimeError("reached broker")
            with self.assertRaisesRegex(RuntimeError, "reached broker"):
                ReferenceServer("permissive", platform_scope="filesystem-posix",
                                filesystem_config=config)

    def test_denied_before_credential_or_network(self):
        with patch("mcpsh.adapters.transports.build_opener") as opener:
            for provider in (OpenAIChatTransport, AnthropicMessagesTransport):
                secret = Mock()
                transport = provider(secret)
                with self.assertRaises(TransportFailure):
                    transport.send({})
                transport.network_enabled = True
                for url in ("https://example.invalid", transport.endpoint_url + "?q=1",
                            transport.endpoint_url.replace("https://", "https://user@")):
                    transport.endpoint_url = url
                    with self.assertRaises(TransportFailure):
                        transport.send({})
                secret.assert_not_called()
            opener.assert_not_called()
