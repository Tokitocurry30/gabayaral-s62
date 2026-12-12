"""Shared authentication acceptance with a synthetic mailbox and school/platform roles."""
from datetime import timedelta
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from accounts.models import EmailVerificationToken
from tests.test_s61_workspace_database import PASSWORD, ROLES


@override_settings(MAILERS={"default":{"BACKEND":"django.core.mail.backends.locmem.EmailBackend"}},
                   CACHES={"default":{"BACKEND":"django.core.cache.backends.locmem.LocMemCache","LOCATION":"auth-recovery-tests"}})
class SharedAccountTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from tests.test_s61_workspace_database import WorkspaceDatabaseTests as WorkspaceFixture
        WorkspaceFixture.setUpTestData()
        cls.users = WorkspaceFixture.users

    def setUp(self):
        from django.core.cache import cache
        cache.clear()  # Dedicated in-memory cache configured on this test class.

    def post(self, client, path, data):
        token = client.get("/api/auth/csrf/").json()["csrfToken"]
        with self.captureOnCommitCallbacks(execute=True):
            return client.post("/api/auth/"+path+"/",data,content_type="application/json",HTTP_X_CSRFTOKEN=token)

    def test_recovery_and_management_for_all_roles(self):
        for role in ROLES:
            with self.subTest(role=role):
                user = self.users[role]
                email = user.email
                client = Client(enforce_csrf_checks=True)
                other = Client()
                self.assertEqual(self.post(other,"login",dict(email=email,password=PASSWORD)).status_code,200)
                self.assertEqual(self.post(client,"login",dict(email=email,password=PASSWORD)).status_code,200)
                self.assertEqual(client.get("/api/auth/me/").json()["user"]["email"],email)
                self.assertEqual(self.post(client,"account/profile",dict(first_name="Test",last_name=role)).status_code,200)
                self.assertEqual(self.post(client,"account/profile",dict(is_staff=True)).status_code,400)
                unknown = self.post(client,"forgot-password",dict(email="absent-"+email))
                issued = self.post(client,"forgot-password",dict(email=email.upper()))
                self.assertEqual(unknown.status_code,202)
                self.assertEqual(issued.json(),unknown.json())
                self.assertEqual(mail.outbox[-1].to,[email])
                code = mail.outbox[-1].body.split("\n\n")[1]
                secret = "Synthetic-Recovery!476"
                body = dict(email=email, token=code, password=secret, confirm_password=secret)
                self.assertEqual(self.post(client,"reset-password",{**body,"password":"short","confirm_password":"short"}).status_code,400)
                future = default_token_generator._now()+timedelta(hours=2)
                with patch.object(default_token_generator,"_now",return_value=future):
                    self.assertEqual(self.post(client,"reset-password",body).status_code,400)
                self.assertEqual(self.post(client,"reset-password",body).status_code,200)
                self.assertEqual(self.post(client,"reset-password",body).status_code,400)
                self.assertEqual(other.get("/api/auth/me/").status_code,401)
                self.assertEqual(client.get("/api/auth/me/").status_code,401)
                self.assertEqual(self.post(client,"login",dict(email=email,password=secret)).status_code,200)
                second = "Synthetic-Change!928"
                self.assertEqual(self.post(client,"account/password",dict(current_password=secret,password=second,confirm_password=second)).status_code,200)
                address = "changed-"+email
                self.assertEqual(self.post(client,"account/request-email",dict(current_password=second,email=address)).status_code,202)
                self.assertEqual(mail.outbox[-1].to,[address])
                change = dict(current_password=second,token=mail.outbox[-1].body.split("\n\n")[-1])
                from django.core import signing
                from accounts.recovery_views import EMAIL_CHANGE_SALT
                _,_,proof = signing.loads(change["token"],salt=EMAIL_CHANGE_SALT)
                user.refresh_from_db()
                self.assertFalse(default_token_generator.check_token(user,proof))
                self.assertEqual(self.post(client,"account/confirm-email",{**change,"token":"invalid"}).status_code,400)
                self.assertEqual(self.post(client,"account/confirm-email",change).status_code,200)
                self.assertEqual(self.post(client,"account/confirm-email",change).status_code,400)
                user.refresh_from_db()
                self.assertEqual(user.email,address)
                self.assertTrue(user.is_email_verified)
                self.assertTrue(user.check_password(second))
                self.assertFalse(user.is_staff)
                from django.contrib.admin.models import LogEntry
                events = LogEntry.objects.filter(user=user).values_list("change_message",flat=True)
                self.assertTrue({"Profile name changed","Password changed","Password reset","Verified sign-in email changed"}.issubset(events))
                self.assertEqual(self.post(client,"logout",{}).status_code,200)
                self.assertEqual(self.post(client,"login",dict(email=address,password=second)).status_code,200)

    def test_registration_and_verification(self):
        client = Client(enforce_csrf_checks=True)
        email = "registration-check@example.invalid"
        body = dict(first_name="Synthetic",last_name="Registration",email=email.upper())
        self.assertEqual(self.post(client,"register",{**body,"email":"bad"}).status_code,400)
        self.assertEqual(self.post(client,"register",body).status_code,202)
        user = get_user_model().objects.get(email=email)
        self.assertTrue(user.registration_pending)
        self.assertFalse(user.is_active or user.has_usable_password())
        self.assertEqual(mail.outbox[-1].to,[email])
        self.assertEqual(self.post(client,"register",body).status_code,202)
        self.assertEqual(get_user_model().objects.filter(email__iexact=email).count(),1)
        self.post(client,"resend-verification",dict(email=email))
        self.assertEqual(len(mail.outbox),1)
        EmailVerificationToken.objects.filter(user=user).update(created_at=timezone.now()-timedelta(minutes=2))
        self.assertEqual(self.post(client,"resend-verification",dict(email=email)).status_code,202)
        self.assertEqual(len(mail.outbox),2)
        token=mail.outbox[-1].body.split("Verification token:\n")[1].splitlines()[0]
        self.assertFalse(EmailVerificationToken.objects.filter(token_hash=token).exists())
        data=dict(token=token,password=PASSWORD,confirm_password=PASSWORD)
        self.assertEqual(self.post(client,"verify-email",data).status_code,200)
        self.assertEqual(self.post(client,"verify-email",data).status_code,400)
        user.refresh_from_db()
        self.assertTrue(user.is_active and user.is_email_verified and user.check_password(PASSWORD))
        self.assertNotEqual(user.password,PASSWORD)
        self.assertEqual(self.post(client,"login",dict(email=email,password=PASSWORD)).status_code,200)

    def test_csrf_and_inactive_account(self):
        client=Client(enforce_csrf_checks=True)
        user=self.users["TEACHER"]
        user.is_active=False
        user.save(update_fields=["is_active"])
        self.assertEqual(self.post(client,"login",dict(email=user.email,password=PASSWORD)).status_code,401)
        self.assertEqual(self.post(client,"forgot-password",dict(email=user.email)).status_code,202)
        self.assertFalse(mail.outbox)
        for path in ("forgot-password","reset-password","account/request-email","account/confirm-email"):
            self.assertEqual(client.post("/api/auth/"+path+"/",{},content_type="application/json").status_code,403)

    def test_existing_accounts_require_mailbox_proof_for_each_role(self):
        from django.contrib.auth.base_user import AbstractBaseUser
        from django.contrib.auth import HASH_SESSION_KEY
        from django.contrib.admin.models import LogEntry
        from accounts.services.legacy_verification import proof
        for role in ROLES:
            with self.subTest(role=role):
                user = self.users[role]
                user.is_email_verified = False
                user.save(update_fields=["is_email_verified"])
                old = Client()
                old.force_login(user)
                session = old.session
                session[HASH_SESSION_KEY] = AbstractBaseUser._get_session_auth_hash(user)
                session.save()
                cookie = old.cookies[settings.SESSION_COOKIE_NAME].value
                self.assertEqual(old.get("/api/auth/me/").status_code,401)
                client = Client(enforce_csrf_checks=True)
                body = dict(email=user.email,password=PASSWORD)
                start = len(mail.outbox)
                self.assertEqual(self.post(client,"login",{**body,"password":"incorrect"}).status_code,401)
                self.assertEqual(len(mail.outbox),start)
                self.assertEqual(self.post(client,"login",body).status_code,202)
                self.assertEqual(client.get("/api/auth/me/").status_code,401)
                self.assertEqual(self.post(client,"login",body).status_code,202)
                self.assertEqual(len(mail.outbox),start+1)
                self.assertEqual(mail.outbox[-1].to,[user.email])
                code=mail.outbox[-1].body.splitlines()[-1]
                self.assertFalse(default_token_generator.check_token(user,code))
                self.assertEqual(self.post(client,"login",{**body,"verification_code":"invalid"}).status_code,400)
                with patch.object(proof,"_now",return_value=proof._now()+timedelta(hours=2)):
                    self.assertEqual(self.post(client,"login",{**body,"verification_code":code}).status_code,400)
                self.assertEqual(self.post(client,"login",{**body,"verification_code":code}).status_code,200)
                self.assertEqual(client.get("/api/auth/me/").status_code,200)
                user.refresh_from_db()
                self.assertTrue(user.check_password(PASSWORD) and user.is_email_verified)
                self.assertFalse(proof.check_token(user,code))
                old.cookies[settings.SESSION_COOKIE_NAME]=cookie
                self.assertEqual(old.get("/api/auth/me/").status_code,401)
                self.post(client,"logout",{})
                events=set(LogEntry.objects.filter(user=user).values_list("change_message",flat=True))
                self.assertTrue({"Existing sign-in email verified","Signed in","Signed out"}.issubset(events))

    def test_role_specific_profile_and_password_audits(self):
        from django.contrib.admin.models import LogEntry
        from schools.models import SchoolMembership
        for role,prefix in [("STUDENT","/api/auth/student"),("PARENT","/api/auth/parent"),
                            ("PLATFORM_ADMIN","/api/platform/admin"),("PLATFORM_DEVELOPER","/api/platform/developer")]:
            user=self.users[role]
            client=Client()
            client.force_login(user)
            if role in ("STUDENT","PARENT"):
                school=SchoolMembership.objects.get(user=user).school
                self.assertEqual(self.post(client,"select-school",{"school_id":school.pk}).status_code,200)
            self.assertEqual(client.patch(prefix+"/profile/",{"first_name":"Synthetic"},content_type="application/json").status_code,200)
            secret="Synthetic-Roles!738"
            self.assertEqual(client.post(prefix+"/change-password/",{"current_password":PASSWORD,"new_password":secret,"confirm_password":secret},content_type="application/json").status_code,200)
            events=list(LogEntry.objects.filter(user=user).values_list("change_message",flat=True))
            self.assertEqual(events.count("Profile name changed"),1)
            self.assertEqual(events.count("Password changed"),1)
            self.assertNotIn(secret,str(events))

    def test_staff_sign_in_requires_verified_email(self):
        user=self.users["PLATFORM_ADMIN"]
        user.is_staff=True
        user.is_email_verified=False
        user.save(update_fields=["is_staff","is_email_verified"])
        client=Client()
        client.post("/admin/login/",{"username":user.email,"password":PASSWORD})
        self.assertEqual(client.get("/api/auth/me/").status_code,401)
