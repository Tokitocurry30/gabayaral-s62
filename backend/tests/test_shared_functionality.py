from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from academics import test_multischool_s55 as multi
from assessments import test_academic_workflows_s53 as academic
from assessments.models import SubmissionAttachment
from assessments.submission_storage import (
    MAX_FILE_BYTES, SubmissionError, store_file, validate_files,
)
from communications.models import Notification, NotificationEvent


class SharedFileTests(TestCase):
    def test_private_attachment_lifecycle(self):
        academic.AcademicWorkflowTests.setUpTestData()
        fixture = academic.AcademicWorkflowTests()
        activity = fixture.post(fixture.teacher, "teacher/activities", {
            "title": "Shared files", "instructions": "Submit a PDF.",
            "subject_offering_id": fixture.offering.pk, "max_score": 20,
            "due_at": (timezone.now() + timedelta(days=1)).isoformat(),
            "category": "ASSIGNMENT", "allow_link": False, "allow_file": True,
        }, 201)["activity"]
        content = b"%PDF-1.4 synthetic fixture"
        with TemporaryDirectory() as directory, override_settings(PRIVATE_SUBMISSION_ROOT=directory):
            upload = SimpleUploadedFile("assignment.pdf", content)
            student = fixture.client_for(fixture.student)
            response = student.post(f"/api/assessments/student/activities/{activity['id']}/submit/", {
                "method": "FILE", "activity_version_id": activity["activity_version_id"], "files": upload,
            })
            self.assertEqual(response.status_code, 201, response.content)
            item = SubmissionAttachment.objects.get(submission_version__submission__activity_id=activity["id"])
            self.assertRegex(item.storage_key, r"^[0-9a-f]{64}$")
            with patch("assessments.submission_storage.secrets.token_hex", return_value=item.storage_key):
                with self.assertRaises(FileExistsError):
                    store_file(SimpleUploadedFile("another.pdf", b"%PDF-other"))
            self.assertEqual((Path(directory) / item.storage_key).read_bytes(), content)
            url = f"/api/assessments/attachments/{item.pk}/download/"
            for member in (fixture.student, fixture.teacher):
                result = fixture.client_for(member).get(url)
                self.assertEqual(result.status_code, 200)
                self.assertEqual(b"".join(result.streaming_content), content)
                self.assertIn("attachment", result["Content-Disposition"])
                self.assertIn("no-store", result["Cache-Control"])
            for member in (fixture.other_student, fixture.other_teacher):
                self.assertEqual(fixture.client_for(member).get(url).status_code, 404)
            self.assertEqual(Client().get(url).status_code, 401)
            for prefix in ("/media/", "/assets/"):
                self.assertEqual(Client().get(prefix + item.storage_key).status_code, 404)

    def test_upload_boundaries(self):
        for name, content in (("ok.pdf", b"%PDF-ok"), ("ok.png", bytes.fromhex("89504e470d0a1a0a")), ("ok.jpg", bytes.fromhex("ffd8ff"))):
            validate_files([SimpleUploadedFile(name, content)])
        for name, content in (("empty.pdf", b""), ("wrong.pdf", b"sample"), ("extra.txt", b"%PDF-text")):
            with self.assertRaises(SubmissionError):
                validate_files([SimpleUploadedFile(name, content)])
        upload = SimpleUploadedFile("size.pdf", b"%PDF-boundary")
        upload.size = MAX_FILE_BYTES
        validate_files([upload])
        for files in ([upload] * 3, [upload] * 6, []):
            with self.assertRaises(SubmissionError):
                validate_files(files)
        upload.size += 1
        with self.assertRaises(SubmissionError):
            validate_files([upload])


class SharedInboxTests(TestCase):
    def test_cursor_pages_preserve_school_scope(self):
        multi.MultiSchoolIntegrityTests.setUpTestData()
        fixture = multi.MultiSchoolIntegrityTests()
        data = fixture.data["A"]
        for index in range(101):
            event = NotificationEvent.objects.create(school=data["school"], event_type="ACTIVITY",
                title="Page fixture", message="Test", activity=data["activity"], idempotency_key=f"h-{index}")
            Notification.objects.create(event=event, recipient=data["members"]["STUDENT"], recipient_role="STUDENT")
        client = fixture.client_for("STUDENT", "A")
        url = "/api/communications/notifications/"
        first = client.get(url).json()
        second = client.get(url, {"before": first["next_before"]}).json()
        ids = [row["id"] for page in (first, second) for row in page["notifications"]]
        self.assertEqual([len(first["notifications"]), len(second["notifications"])], [100, 2])
        self.assertEqual(len(set(ids)), 102)
        self.assertIsNone(second["next_before"])
        self.assertNotIn(fixture.data["B"]["receipt"].pk, ids)
        self.assertEqual(client.get(url, {"before": "invalid"}).status_code, 400)
