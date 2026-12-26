"""Фінансові правила без бази та сервера."""
import unittest

from app.common.dates import today_kyiv
from app.common.errors import AppError
from app.requests.operations.rules import Actor, Member, Row, RulesContext, run_rules
from app.requests.operations.rules.validation import clean_date, format_money, to_cents

FOREMAN = Actor(1, "Виконроб", "foreman", "Саша")
OTHER_FOREMAN = Actor(2, "Інший", "foreman", "Олег")
PTO = Actor(3, "ВТВ", "pto")
ACCOUNTANT = Actor(4, "Бухгалтер", "accountant")
PROJECTS = [{"name": "Дім", "engineer": "Саша"}, {"name": "Склад", "engineer": "Олег"}]
MEMBERS = [Member(1, "Виконроб", "Саша"), Member(2, "Інший", "Олег")]
TODAY = today_kyiv()


def photo(key):
    return {"name": key + ".png", "size": 1, "imageType": "image/png", "key": key, "digest": key}


class RulesTestCase(unittest.TestCase):
    def setUp(self):
        self.rows = []

    def run_action(self, actor, row, action, uploads=(), **fields):
        payload = {"action": action, **fields}
        if row:
            payload.update(id=row.id, version=row.version)
        result = run_rules(RulesContext(
            actor, payload, list(uploads), PROJECTS, MEMBERS, self.rows, len(self.rows) + 1
        ))
        if not row:
            change = result.changes[0]
            row = Row(change.id, 1, change.owner, change.record)
            self.rows.append(row)
        return row

    def fails(self, status, text, *args, **fields):
        with self.assertRaises(AppError) as caught:
            self.run_action(*args, **fields)
        self.assertEqual(caught.exception.status, status)
        self.assertIn(text, str(caught.exception))

    def work_fields(self, price=50, quantity=3, **fields):
        works = [{"title": "Фарба", "unit": "м", "quantity": quantity, "price": price}]
        return {"clientId": "c", "project": "Дім", "executor": "ТОВ", "due": TODAY, "workItems": works, **fields}

    def new_request(self, **fields):
        return self.run_action(FOREMAN, None, "new", **self.work_fields(**fields))

    def approved_request(self):
        row = self.new_request()
        return self.run_action(PTO, row, "approve", amount=150)

    def reported_request(self, amount=100):
        row = self.approved_request()
        self.run_action(FOREMAN, row, "report", amount=amount)
        report_id = row.record["reports"][0]["id"]
        self.run_action(PTO, row, "acceptReport", reportId=report_id)
        return row, report_id


class ValidationTests(unittest.TestCase):
    def test_money(self):
        self.assertEqual(to_cents(151.65), 15165)
        self.assertEqual(format_money(12345.5), "12\u00a0345,5 ₴")
        self.assertEqual(format_money(1000), "1\u00a0000 ₴")
        for value in (None, True, "10", -1, 1.005, float("nan"), float("inf"), 10**12):
            with self.assertRaises(AppError):
                to_cents(value)

    def test_date(self):
        self.assertEqual(clean_date("2028-02-29"), "2028-02-29")
        for value in (None, "", "2026-02-30", "20260101", "2026-1-1"):
            with self.assertRaises(AppError):
                clean_date(value)


class RequestTests(RulesTestCase):
    def test_amount_rounds_half_up(self):
        row = self.new_request(price=0.05, quantity=0.5)
        self.assertEqual(row.record["amount"], 0.03)

    def test_create_checks(self):
        self.fails(403, "призначений виконроб", PTO, None, "new", **self.work_fields())
        self.fails(400, "об’єкт", FOREMAN, None, "new", **self.work_fields(project="Склад"))
        self.fails(400, "Некоректна кількість", FOREMAN, None, "new", **self.work_fields(quantity=0))
        self.fails(400, "Загальна сума", FOREMAN, None, "new", **self.work_fields(price=0))
        self.fails(400, "Перевірте суму робіт", FOREMAN, None, "new", **self.work_fields(price=10**9))
        self.fails(400, "від 1 до 15", FOREMAN, None, "new", **self.work_fields(workItems=[]))

    def test_access_and_version(self):
        row = self.new_request()
        self.fails(404, "не знайдено", OTHER_FOREMAN, row, "cancelRequest", confirmed=True)
        self.fails(403, "недоступна", ACCOUNTANT, row, "approve", amount=1)
        self.fails(403, "недоступна", PTO, row, "невідома")
        stale = Row(row.id, 99, row.owner, row.record)
        self.fails(409, "інший працівник", PTO, stale, "approve", amount=1)

    def test_return_and_edit(self):
        row = self.new_request()
        self.fails(400, "коментар ВТВ", PTO, row, "approve", amount=150, workFlags=[1])
        self.run_action(PTO, row, "return", note="виправити", workFlags=[1])
        self.assertEqual((row.record["stage"], row.record["workFlags"]), ("returned", [1]))
        self.run_action(FOREMAN, row, "edit", **self.work_fields(price=60))
        self.assertEqual((row.record["stage"], row.record["amount"], row.record["workFlags"]), ("new", 180, []))
        self.assertEqual(row.record["revisions"][0]["before"]["amount"], 150)

    def test_remove_photo(self):
        row = self.run_action(FOREMAN, None, "new", [photo("a"), photo("b")], **self.work_fields())
        self.fails(400, "фото для видалення", FOREMAN, row, "edit", **self.work_fields(removePhotos=["x"]))
        self.run_action(FOREMAN, row, "edit", **self.work_fields(removePhotos=["a"]))
        self.assertEqual(row.record["files"], ["b.png"])
        self.assertEqual([x["key"] for x in row.record["archivedAttachments"]], ["a"])

    def test_cancel(self):
        row = self.approved_request()
        self.fails(403, "недоступна", FOREMAN, row, "cancelRequest", confirmed=True)
        self.fails(400, "Підтвердьте", PTO, row, "cancelRequest")
        self.run_action(PTO, row, "cancelRequest", confirmed=True)
        self.fails(409, "відкликано", PTO, row, "ptoEdit")

    def test_history_and_size_limits(self):
        row = self.new_request()
        row.record["history"] *= 1501
        self.fails(409, "Ліміт операцій", PTO, row, "approve", amount=150)
        row = self.new_request()
        row.record["description"] = "я" * 600_001
        self.fails(409, "ліміту розміру", PTO, row, "approve", amount=150)


class ReceiptTests(RulesTestCase):
    def receipt(self, items, uploads):
        return dict(uploads=uploads, clientId="c", project="Дім", due=TODAY, receiptType="car", receiptItems=items)

    def test_every_receipt_needs_own_photo(self):
        item = {"amount": 500, "fileIndex": 0}
        self.fails(400, "Додайте фото чека №1", FOREMAN, None, "newReceipt", **self.receipt([item], []))
        self.fails(400, "окреме фото", FOREMAN, None, "newReceipt", **self.receipt([item, item], [photo("a")]))
        same = [item, {"amount": 5, "fileIndex": 1}]
        self.fails(400, "до двох чеків", FOREMAN, None, "newReceipt", **self.receipt(same, [photo("a")] * 2))

    def test_receipt_flow(self):
        fields = self.receipt([{"amount": 500, "fileIndex": 0}], [photo("a")])
        row = self.run_action(FOREMAN, None, "newReceipt", **fields)
        self.fails(400, "повну суму", PTO, row, "approve", amount=400)
        self.run_action(PTO, row, "approve", amount=500)
        self.fails(403, "недоступна", FOREMAN, row, "report", amount=1)
        self.run_action(ACCOUNTANT, row, "post1c", reportId="receipt", reference="нема")
        self.fails(409, "вже проведено", ACCOUNTANT, row, "post1c", reportId="receipt", reference="2")


class MoneyFlowTests(RulesTestCase):
    def test_payment_limit(self):
        row = self.approved_request()
        self.run_action(ACCOUNTANT, row, "pay", amount=100.01, date=TODAY, method="Готівка")
        pay = {"date": TODAY, "method": "Готівка"}
        self.fails(400, "залишок", ACCOUNTANT, row, "pay", amount=50, **pay)
        self.fails(400, "майбутньому", ACCOUNTANT, row, "pay", amount=1, date="2099-01-01", method="Готівка")
        self.fails(400, "спосіб оплати", ACCOUNTANT, row, "pay", amount=1, date=TODAY, method="Крипта")
        self.run_action(ACCOUNTANT, row, "pay", amount=49.99, **pay)
        self.fails(400, "залишок", ACCOUNTANT, row, "pay", amount=0.01, **pay)

    def test_report_and_refund_limits(self):
        row, _ = self.reported_request(100)
        self.fails(400, "залишок", FOREMAN, row, "report", amount=50.01)
        self.run_action(ACCOUNTANT, row, "pay", amount=150, date=TODAY, method="Готівка")
        self.fails(400, "залишок", ACCOUNTANT, row, "refund", amount=50.01, date=TODAY, note="залишок")
        self.run_action(ACCOUNTANT, row, "refund", amount=50, date=TODAY, note="залишок")
        self.fails(400, "залишок", FOREMAN, row, "report", amount=0.01)

    def test_rejected_report_frees_limit(self):
        row = self.approved_request()
        self.run_action(FOREMAN, row, "report", amount=150)
        report_id = row.record["reports"][0]["id"]
        self.fails(400, "заповнення", PTO, row, "rejectReport", reportId=report_id)
        self.run_action(PTO, row, "rejectReport", reportId=report_id, note="ні")
        self.run_action(FOREMAN, row, "report", amount=150)

    def test_edit_cannot_drop_below_paid(self):
        row = self.approved_request()
        self.run_action(ACCOUNTANT, row, "pay", amount=150, date=TODAY, method="Готівка")
        fields = self.work_fields(price=40, reason="помилка", approved=120)
        self.fails(400, "Перевищено погоджену суму", PTO, row, "ptoEdit", **fields)

    def test_edit_approved_creates_correction_and_changes_owner(self):
        row = self.approved_request()
        self.run_action(PTO, row, "ptoEdit", **self.work_fields(price=60, reason="ціна", approved=180, person="Інший"))
        self.assertEqual((row.owner, row.record["engineer"], row.record["approved"]), (2, "Олег", 180))
        correction = row.record["corrections"][0]
        self.assertIn(f"№{row.id} · ", correction["detail"])
        self.assertIn("Виконроб → Інший", correction["detail"])
        self.run_action(ACCOUNTANT, row, "correct1c", correctionId=correction["id"])
        self.fails(409, "вже проведено", ACCOUNTANT, row, "correct1c", correctionId=correction["id"])

    def test_transfer_report(self):
        source, report_id = self.reported_request(100)
        first, second = self.approved_request(), self.approved_request()

        def targets(*amounts):
            rows = (first, second)
            return [
                {"id": row.id, "version": row.version, "amount": amount}
                for row, amount in zip(rows, amounts, strict=True)
            ]

        fields = {"reportId": report_id, "reason": "не та заявка"}
        self.fails(400, "точно дорівнювати", PTO, source, "transferReport", targets=targets(60, 39.99), **fields)
        self.fails(403, "Лише ВТВ", ACCOUNTANT, source, "transferReport", targets=targets(60, 40), **fields)
        self.run_action(PTO, source, "transferReport", targets=targets(60, 40), **fields)
        self.assertEqual(source.record["reports"][0]["state"], "moved")
        self.assertEqual([row.record["reports"][0]["amount"] for row in (first, second)], [60, 40])
        self.run_action(FOREMAN, source, "report", amount=150)


if __name__ == "__main__":
    unittest.main()
