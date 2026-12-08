from simulator.__main__ import ADMIN_IDS, Admin, build_devices


def make_admin(every=20.0):
    devices = build_devices(2, 2, 2, "localhost", 1883)
    return Admin(devices, every, "localhost", 1883), devices


def test_admin_uses_two_legit_ids_and_devices_accept_them():
    admin, devices = make_admin()
    seen = set()
    for _ in range(200):
        dev = admin.targets[_ % len(admin.targets)]
        msg = admin.command_for(dev)
        seen.add(msg["client_id"])
        status = dev.process_command(msg)
        assert status["result"] == "ok"
    assert seen == set(ADMIN_IDS) and len(ADMIN_IDS) == 2


def test_commands_never_closer_than_a_collector_window():
    admin, _ = make_admin(every=20.0)
    delays = [admin.next_delay() for _ in range(2000)]
    assert min(delays) >= 12.0  # pencere 10 sn, ayni pencerede iki komut olmaz
    assert make_admin(every=5.0)[0].next_delay() >= 12.0