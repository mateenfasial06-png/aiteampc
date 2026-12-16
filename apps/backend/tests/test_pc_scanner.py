from app.pc_scanner import _as_inventory_items


def test_windows_cim_inventory_normalizes_singleton_and_list_shapes():
    one = {"Name": "Audio device"}
    many = [{"Name": "Display 1"}, {"Name": "Display 2"}, "unexpected"]
    assert _as_inventory_items(one) == [one]
    assert _as_inventory_items(many) == many[:2]
    assert _as_inventory_items(None) == []
