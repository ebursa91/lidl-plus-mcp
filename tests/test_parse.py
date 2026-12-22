from lidl_plus_mcp.client import parse_receipt

HTML = """<style>.x{}</style>Lidl sp.z o.o.<br>2026-12-05<br>
Woda 1.5l        6 * 3.29 19.74 A<br>
Lidl Plus voucher           -1,18<br>
Mandarynki lu    0,598kg x 9.99 5.97 C<br>
KDR                         -0,30<br>
SUMA PLN 25.71"""


def test_parse_receipt():
    r = parse_receipt({"id": "1", "date": "2026-12-05T10:00:00", "totalAmount": "25.71", "htmlPrintedReceipt": HTML,
                       "store": {"name": "Test store"}})
    assert [i["name"] for i in r["items"]] == ["Woda 1.5l", "Mandarynki lu"]
    assert r["items"][0]["qty"] == 6 and r["items"][0]["sum"] == 19.74
    assert r["items"][1]["unit_price"] == 9.99
    assert len(r["discount_lines"]) == 2
    assert r["total"] == 25.71
