from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from User.models import OpsGroup

User = get_user_model()


class UserAuthAndRBACTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="rootadmin",
            email="root@cmdb.local",
            password="AdminPassword1!",
            role=User.Role.ADMIN,
        )

    def test_register_login_and_logout_flow(self):
        r_reg = self.client.post(
            reverse("register"),
            {
                "username": "new_engineer",
                "email": "eng@cmdb.local",
                "phone": "13800001111",
                "department": "SRE",
                "password": "StrongPassword123",
                "password_confirm": "StrongPassword123",
            },
        )
        self.assertEqual(r_reg.status_code, 302)
        user = User.objects.get(username="new_engineer")
        self.assertEqual(user.role, User.Role.VIEWER)
        # Verify PBKDF2 hashing (not MD5)
        self.assertTrue(user.password.startswith("pbkdf2_"))

        # Login & visit dashboard
        r_login = self.client.post(
            reverse("login"),
            {"username": "new_engineer", "password": "StrongPassword123"},
        )
        self.assertEqual(r_login.status_code, 302)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)

        # Logout
        r_out = self.client.post(reverse("logout"))
        self.assertEqual(r_out.status_code, 302)

    def test_admin_can_manage_groups_and_roles(self):
        target = User.objects.create_user(
            username="member01",
            email="m@cmdb.local",
            password="Password123!",
            role=User.Role.VIEWER,
        )
        self.client.force_login(self.admin)

        self.client.post(reverse("group_create"), {"name": "数据库组", "description": "DBA"})
        grp = OpsGroup.objects.get(name="数据库组")

        self.client.post(
            reverse("user_update_role", args=[target.id]),
            {"role": User.Role.OPERATOR, "ops_group": grp.id},
        )
        target.refresh_from_db()
        self.assertEqual(target.role, User.Role.OPERATOR)
        self.assertEqual(target.ops_group, grp)
