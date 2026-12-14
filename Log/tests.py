from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from Log.models import Log, record_log

User = get_user_model()


class AuditLogTests(TestCase):
    def setUp(self):
        self.ops = User.objects.create_user(
            username="audit_ops",
            email="audit@cmdb.local",
            password="Password123!",
            role=User.Role.OPERATOR,
        )

    def test_log_list_filter_create_and_export(self):
        record_log("audit_ops", "重启 Nginx 服务", category=Log.Category.SSH, target="web-01")
        self.client.force_login(self.ops)

        resp = self.client.get(reverse("log_list"), {"q": "Nginx", "category": "ssh"})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "重启 Nginx 服务")

        r_create = self.client.post(
            reverse("log_create"),
            {
                "category": Log.Category.SYSTEM,
                "level": Log.Level.INFO,
                "target": "cluster-a",
                "operation": "完成季度安全巡检",
                "detail": "无高危漏洞",
            },
        )
        self.assertEqual(r_create.status_code, 302)
        self.assertTrue(Log.objects.filter(operation="完成季度安全巡检").exists())

        r_json = self.client.get(reverse("log_export"), {"format": "json"})
        self.assertEqual(r_json.status_code, 200)
        self.assertGreaterEqual(r_json.json()["count"], 2)

        r_csv = self.client.get(reverse("log_export"), {"format": "csv"})
        self.assertEqual(r_csv.status_code, 200)
        self.assertIn("完成季度安全巡检", r_csv.content.decode("utf-8-sig"))
