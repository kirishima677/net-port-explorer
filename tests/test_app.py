import unittest
from unittest.mock import patch

import app


def make_entry(name: str) -> app.PortEntry:
    return app.PortEntry(
        uid=1,
        pid=1,
        process_name=name,
        protocol="TCP",
        local_addr="127.0.0.1",
        local_port=80,
        remote_addr="-",
        remote_port=0,
        status="LISTEN",
    )


class CollectionStrategyTests(unittest.TestCase):
    @patch.object(app, "IS_MACOS", False)
    @patch.object(app, "IS_LINUX", True)
    @patch.object(app.os, "geteuid", return_value=1000)
    @patch.object(app, "collect_via_net_connections")
    @patch.object(app, "collect_via_processes")
    def test_linux_non_root_prefers_process_scan(
        self,
        collect_processes,
        collect_system,
        _geteuid,
    ):
        expected = [make_entry("process-entry")]
        collect_processes.return_value = expected
        self.assertEqual(app.collect_port_entries(), expected)
        collect_processes.assert_called_once_with()
        collect_system.assert_not_called()

    @patch.object(app, "IS_MACOS", False)
    @patch.object(app, "IS_LINUX", True)
    @patch.object(app.os, "geteuid", return_value=0)
    @patch.object(app, "collect_via_net_connections")
    @patch.object(app, "collect_via_processes")
    def test_linux_root_prefers_system_table(
        self,
        collect_processes,
        collect_system,
        _geteuid,
    ):
        expected = [make_entry("system-entry")]
        collect_system.return_value = expected
        self.assertEqual(app.collect_port_entries(), expected)
        collect_system.assert_called_once_with()
        collect_processes.assert_not_called()

    @patch.object(app, "IS_MACOS", False)
    @patch.object(app, "IS_LINUX", True)
    @patch.object(app.os, "geteuid", return_value=0)
    @patch.object(app, "collect_via_net_connections", return_value=[])
    @patch.object(app, "collect_via_processes")
    def test_linux_falls_back_when_system_table_hides_pids(
        self,
        collect_processes,
        collect_system,
        _geteuid,
    ):
        expected = [make_entry("process-entry")]
        collect_processes.return_value = expected
        self.assertEqual(app.collect_port_entries(), expected)
        collect_system.assert_called_once_with()
        collect_processes.assert_called_once_with()


class PingCommandTests(unittest.TestCase):
    @patch.object(app, "IS_WINDOWS", False)
    @patch.object(app, "IS_MACOS", False)
    def test_linux_timeout_is_in_seconds(self):
        self.assertEqual(
            app._ping_command("127.0.0.1", 1500),
            ["ping", "-c", "1", "-W", "1", "127.0.0.1"],
        )


if __name__ == "__main__":
    unittest.main()
