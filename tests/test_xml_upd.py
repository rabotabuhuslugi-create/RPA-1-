from datetime import date
from decimal import Decimal

import pytest

from rpa1c.xml_upd import parse_upd_xml

XML = """<?xml version="1.0" encoding="windows-1251"?>
<Файл ВерсФорм="5.03"><Документ КНД="1115131">
<СвСчФакт НомерДок="7395" ДатаДок="30.11.2026">
<СвПрод><ИдСв><СвЮЛУч НаимОрг="ООО &quot;Поставщик&quot;" ИННЮЛ="2311194296" КПП="231101001"/></ИдСв></СвПрод>
<СвПокуп><ИдСв><СвЮЛУч НаимОрг="ООО &quot;НВ&quot;" ИННЮЛ="2310238215" КПП="231001001"/></ИдСв></СвПокуп>
</СвСчФакт>
<ТаблСчФакт>
<СведТов НомСтр="1" НаимТов="Услуги связи" КолТов="1" ЦенаТов="1475.41" СтТовБезНДС="1475.41" НалСт="22%" СтТовУчНал="1800.00">
<СумНал><СумНал>324.59</СумНал></СумНал></СведТов>
<ВсегоОпл СтТовБезНДСВсего="1475.41" СтТовУчНалВсего="1800.00"><СумНалВсего><СумНал>324.59</СумНал></СумНалВсего></ВсегоОпл>
</ТаблСчФакт>
<СвПродПер><СвПер><ОснПер РеквНаимДок="Договор" РеквНомерДок="YL-1" РеквДатаДок="15.08.2025"/></СвПер></СвПродПер>
</Документ></Файл>"""


def _write(tmp_path, text=XML):
    p = tmp_path / "u.xml"
    p.write_bytes(text.encode("cp1251"))
    return p


def test_parse_upd_xml(tmp_path):
    d = parse_upd_xml(_write(tmp_path), own_inn="2310238215")
    assert (d.number, d.doc_date) == ("7395", date(2026, 11, 30))
    assert (d.inn, d.kpp, d.buyer_inn) == ("2311194296", "231101001", "2310238215")
    assert d.total == Decimal("1800.00") and d.vat == Decimal("324.59")
    assert d.contract_number == "YL-1" and d.contract_date == date(2025, 8, 15)
    assert d.items[0]["name"] == "Услуги связи"
    assert d.found() == 4


def test_no_vat(tmp_path):
    t = XML.replace("<СумНал>324.59</СумНал>", "<БезНДС>без НДС</БезНДС>")
    assert parse_upd_xml(_write(tmp_path, t)).vat == Decimal("0")


def test_outgoing_rejected(tmp_path):
    with pytest.raises(ValueError):
        parse_upd_xml(_write(tmp_path), own_inn="2311194296")
