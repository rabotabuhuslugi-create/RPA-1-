"""Разбор электронного УПД / счета-фактуры / акта в формате ФНС 5.03 (файлы ON_NSCHFDOPPR_*.xml из ЭДО)."""
import xml.etree.ElementTree as ET
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .parser import DocData


def _dec(v: str | None) -> Decimal | None:
    try:
        return Decimal(v.replace(",", ".")) if v else None
    except InvalidOperation:
        return None


def _d(v: str | None) -> date | None:
    try:
        return datetime.strptime(v, "%d.%m.%Y").date() if v else None
    except ValueError:
        return None


def _party(el: ET.Element | None) -> dict:
    """Участник: ЮЛ (ИННЮЛ/КПП/НаимОрг) или ИП/физлицо (ИННФЛ + ФИО)."""
    out = {"inn": None, "kpp": None, "name": None}
    if el is None:
        return out
    ul = el.find("ИдСв/СвЮЛУч")
    if ul is not None:
        out.update(inn=ul.get("ИННЮЛ"), kpp=ul.get("КПП"), name=ul.get("НаимОрг"))
        return out
    ip = el.find("ИдСв/СвИП")
    if ip is None:
        ip = el.find("ИдСв/СвФЛУчастФХЖ")
    if ip is not None:
        fio = ip.find("ФИО")
        name = " ".join(filter(None, (fio.get(k) for k in ("Фамилия", "Имя", "Отчество")))) if fio is not None else None
        out.update(inn=ip.get("ИННФЛ"), name=name)
    return out


def _vat(el: ET.Element | None) -> Decimal:
    """СумНал/СумНал = сумма; СумНал/БезНДС = 0."""
    if el is None:
        return Decimal("0")
    return _dec(el.findtext("СумНал")) or Decimal("0")


def parse_upd_xml(path: Path, own_inn: str | None = None) -> DocData:
    root = ET.parse(path).getroot()  # кодировку берет из объявления <?xml encoding=...?>
    doc = root.find("Документ")
    sf = doc.find("СвСчФакт") if doc is not None else None
    if sf is None:
        raise ValueError("Это не УПД/счет-фактура ФНС: нет Документ/СвСчФакт")
    seller, buyer = _party(sf.find("СвПрод")), _party(sf.find("СвПокуп"))
    if own_inn and seller["inn"] == own_inn and buyer["inn"] != own_inn:
        raise ValueError("Продавец - наша организация (исходящий документ): загрузка рассчитана на поступления")
    d = DocData(
        number=sf.get("НомерДок"), doc_date=_d(sf.get("ДатаДок")),
        inn=seller["inn"], kpp=seller["kpp"], counterparty_name=seller["name"], buyer_inn=buyer["inn"],
    )
    d.org_inns = [x for x in (seller["inn"], buyer["inn"]) if x]
    tbl = doc.find("ТаблСчФакт")
    for r in tbl.findall("СведТов") if tbl is not None else []:
        d.items.append({
            "name": r.get("НаимТов"), "code": (r.find("ДопСведТов").get("КодТов") if r.find("ДопСведТов") is not None else None),
            "unit": r.get("НаимЕдИзм"), "qty": _dec(r.get("КолТов")), "price": _dec(r.get("ЦенаТов")),
            "sum_no_vat": _dec(r.get("СтТовБезНДС")), "vat_rate": r.get("НалСт"),
            "vat": _vat(r.find("СумНал")), "total": _dec(r.get("СтТовУчНал")),
        })
    tot = tbl.find("ВсегоОпл") if tbl is not None else None
    if tot is not None:
        d.total = _dec(tot.get("СтТовУчНалВсего"))
        d.vat = _vat(tot.find("СумНалВсего"))
    elif d.items:
        d.total = sum((i["total"] or 0 for i in d.items), Decimal("0"))
        d.vat = sum((i["vat"] for i in d.items), Decimal("0"))
    # договор/основание передачи: Документ/СвПродПер/СвПер/ОснПер
    osn = doc.find("СвПродПер/СвПер/ОснПер")
    if osn is not None and "договор" in (osn.get("РеквНаимДок") or "").lower():
        d.contract_number, d.contract_date = osn.get("РеквНомерДок"), _d(osn.get("РеквДатаДок"))
    for t in sf.findall("ИнфПолФХЖ1/ТекстИнф"):  # у некоторых систем договор лежит в доп. сведениях
        if t.get("Идентиф") == "ДоговорНомер" and not d.contract_number:
            d.contract_number = t.get("Значен")
        elif t.get("Идентиф") == "ДоговорДата" and not d.contract_date:
            d.contract_date = _d(t.get("Значен"))
    return d
