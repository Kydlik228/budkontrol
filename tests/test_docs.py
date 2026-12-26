"""Документація /docs: усе описано, а приклади справді працюють."""
import json
import os
import tempfile
import unittest
import urllib.error
import urllib.request

from cryptography.fernet import Fernet

tmp = tempfile.TemporaryDirectory()
os.environ.update(
    DB_PATH=tmp.name + "/docs.db", DATA_DIR=tmp.name, BOT_TOKEN="test", BK_ENV_FILE=os.devnull,
    BK_STORAGE="sqlite", TWO_FACTOR_REQUIRED="false", TWO_FACTOR_KEY=Fernet.generate_key().decode(),
    BK_OFFICE_ADMINS='{"1":"Адміністратор"}', API_DOCS="true",
)
os.environ.pop("DATABASE_URL", None)

from app.core.deps import get_live_services  # noqa: E402
from tests.live_server import LiveServer  # noqa: E402

PROJECT = "ЖК Сонячний, секція 2"


class DocsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = get_live_services()
        cls.server = LiveServer()
        cls.tokens = {}
        for uid, name, role, team in (
            (1, "Адмін", "pto", ""), (2, "Виконроб", "foreman", "Саша"), (3, "ВТВ", "pto", ""),
            (4, "Бухгалтер", "accountant", ""),
        ):
            cls.db.user_repo.upsert(uid, "", name, role, team)
            cls.tokens["admin" if uid == 1 else role] = cls.db.auth.create_token(uid, "session")
        cls.api = cls.call(cls, "/openapi.json")

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def call(self, path, body=None, who=""):
        headers = {"Content-Type": "application/json"}
        if who:
            headers["X-Web-Session"] = self.tokens[who]
        if who == "admin":
            headers["X-Test-Role"] = "administrator"
        request = urllib.request.Request(
            self.server.url + path, None if body is None else json.dumps(body).encode(), headers
        )
        try:
            with urllib.request.urlopen(request) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as error:
            with error:
                raise AssertionError(f"{path} {body}: {error.code} {error.read().decode()}") from None

    def examples(self, path):
        content = self.api["paths"][path]["post"]["requestBody"]["content"]["application/json"]
        return {key: value["value"] for key, value in content["examples"].items()}

    def request(self, request_id, who="admin"):
        return next(x for x in self.call("/api/office", who=who)["requests"] if x["id"] == request_id)

    def act(self, who, action, request_id=None, **changes):
        body = self.examples("/api/operation")[action]
        if request_id:
            body.update(id=request_id, version=self.request(request_id)["version"])
        if "project" in body:
            body["project"] = PROJECT
        return self.call("/api/operation", {**body, **changes}, who)["id"]

    # -- Повнота --

    def test_every_route_and_field_is_described(self):
        for path, methods in self.api["paths"].items():
            for route in methods.values():
                self.assertTrue(route["summary"] and route.get("description"), path)
                self.assertRegex(route["tags"][0], r"^\d\. ", path)
                self.assertEqual("Що вписати" in route["description"], "requestBody" in route, path)
                self.assertNotIn("422", route["responses"], path)
                for parameter in route.get("parameters", []):
                    self.assertTrue(parameter.get("description"), (path, parameter["name"]))
                body = route.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema", {})
                self.check_fields(path, body)
        for name, schema in self.api["components"]["schemas"].items():
            self.check_fields(name, schema)
            if name.endswith("In"):
                self.assertTrue(schema.get("examples"), name)

    def check_fields(self, owner, schema):
        for name, field in schema.get("properties", {}).items():
            self.assertTrue(field.get("description"), (owner, name))
            self.check_fields(f"{owner}.{name}", field.get("items", {}))

    def test_operation_examples_use_described_fields(self):
        from app.requests.operations.rules.engine import CREATE_ACTIONS, RULES

        content = self.api["paths"]["/api/operation"]["post"]["requestBody"]["content"]["application/json"]
        examples = self.examples("/api/operation")
        self.assertEqual(set(examples), {*RULES, *CREATE_ACTIONS, "transferReport", "restoreRequest"})
        for name, example in examples.items():
            self.assertEqual(example["action"], name)
            self.assertLessEqual(set(example), set(content["schema"]["properties"]), name)

    # -- Приклади --

    def test_examples_walk_the_whole_path(self):
        projects = self.examples("/api/project")
        self.call("/api/project", projects["create"], "admin")
        self.call("/api/project", projects["assign"], "admin")

        works = self.act("foreman", "new")
        self.act("pto", "return", works)
        self.act("foreman", "edit", works)
        self.act("pto", "return", works)
        self.act("foreman", "edit", works, workItems=self.examples("/api/operation")["new"]["workItems"])
        self.act("pto", "approve", works)
        self.act("accountant", "pay", works)
        self.act("foreman", "report", works)
        first = self.request(works)["reports"][0]["id"]
        self.act("pto", "rejectReport", works, reportId=first)
        self.act("foreman", "report", works, amount=21000)
        second = self.request(works)["reports"][1]["id"]
        self.act("pto", "acceptReport", works, reportId=second)
        self.act("accountant", "refund", works)
        self.act("pto", "editReport", works, reportId=second)
        self.act("accountant", "post1c", works, reportId=second)
        correction = self.request(works)["corrections"][0]["id"]
        self.act("accountant", "correct1c", works, correctionId=correction)
        self.act("pto", "ptoEdit", works)

        target = self.act("foreman", "new", clientId="заявка-2")
        self.act("pto", "approve", target)
        self.act("pto", "transferReport", works, reportId=second, targets=[
            {"id": target, "version": self.request(target)["version"], "amount": 20000},
        ])
        self.act("pto", "cancelRequest", target)
        self.act("pto", "restoreRequest", target)

        receipts = self.act("foreman", "newReceipt")
        photo = self.request(receipts)["attachments"][0]["key"]
        self.act("foreman", "editReceipt", receipts, receiptItems=[{"amount": 400, "note": "", "photoKey": photo}])
        self.act("pto", "approve", receipts, amount=400)
        self.act("accountant", "pay", receipts, amount=400)
        self.act("accountant", "post1c", receipts, reportId="receipt")

        for kind, key in (("open", works), ("leave", works), ("project", PROJECT)):
            self.call("/api/editors", {**self.examples("/api/editors")[kind], "id": key}, "pto")

    def test_simple_request_and_staff_examples(self):
        self.db.projects.add("Об’єкт для прикладів", "x")
        for name in ("items", "short"):
            body = {**self.examples("/api/requests")[name], "object_name": "Об’єкт для прикладів"}
            created = self.call("/api/requests", body, "foreman")["id"]
        version = self.request(created)["version"]
        self.call("/api/operation", {"action": "return", "id": created, "version": version, "note": "x"}, "pto")
        body = {**self.examples("/api/requests")["resubmit"], "object_name": "Об’єкт для прикладів", "edit_id": created}
        self.call("/api/requests", {**body, "due_date": self.request(created)["due"]}, "foreman")

        staff = self.api["components"]["schemas"]["StaffCreateIn"]["examples"][0]
        uid = self.call("/api/staff", staff, "admin")["id"]
        self.call(f"/api/staff/{uid}/login", self.api["components"]["schemas"]["StaffLoginIn"]["examples"][0], "admin")
        actions = self.examples("/api/action")
        for name in ("block", "role", "name"):
            person = next(x for x in self.call("/api/office", who="admin")["staff"] if x["id"] == uid)
            body = {**actions[name], "id": uid, "oldRole": person["role"], "oldEngineer": person["engineer"]}
            if "oldName" in body:
                body["oldName"] = person["name"]
            self.call("/api/action", body, "admin")


if __name__ == "__main__":
    unittest.main()
