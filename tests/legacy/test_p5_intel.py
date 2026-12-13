

def test_wait_pointless_when_all_legions_far_from_returning():
    from bot.modules import notify
    away = [{"state": "marching", "remaining": 1105}, {"state": "marching", "remaining": 1100}]
    assert notify.wait_pointless(away, 600)                                   # 2 doi vua gui di mo
    assert notify.wait_pointless([{"state": "gathering", "remaining": 7200}], 600)
    assert not notify.wait_pointless([{"state": "returning", "remaining": 120}], 600)   # sap ve -> cho
    assert not notify.wait_pointless([{"state": "gathering", "remaining": 300}], 600)
    assert not notify.wait_pointless([{"state": "marching", "remaining": 50}, {"state": "unknown", "remaining": None}], 600)
    assert not notify.wait_pointless([], 600)
