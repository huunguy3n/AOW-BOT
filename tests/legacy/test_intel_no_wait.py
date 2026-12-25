import yaml

from bot.modules import notify


def test_wait_legion_off_by_zero():
    class C:
        def read_marches(self):
            raise AssertionError("khong duoc doc khi tat cho")
    assert notify.wait_legion(C(), 0) is False


def test_config_wait_is_zero():
    cfg = yaml.safe_load(open("config.yaml", encoding="utf8"))
    assert cfg["notify"]["intel_wait_march_s"] == 0
