"""The corpus-set page (sv_pdl/localcorpora): which set this container and the front door serve, the
request the toggle writes, the status the page polls, the library api_version that rises with the
switches, and the read-only mode."""
import os
import tempfile
import time
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse

import pinax_theme_bootstrap.conf  # noqa: F401  the theme's AppConf defaults, loaded before any override_settings (the page renders site_base.html)

from sv_pdl.localcorpora import views


class CorporaTests(TestCase):     # TestCase: the page template reads the Site row
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.env = mock.patch.dict(os.environ, {"SCAIFE_SWITCH_DIR": self.d, "SCAIFE_CORPORA_SWITCH": "on"})
        self.env.start()
        self.settings = override_settings(SV_ATLAS_DATA_DIR="/sv-data/atlas-oga")
        self.settings.enable()

    def tearDown(self):
        self.settings.disable(); self.env.stop()

    def heartbeat(self, age=0):
        p = os.path.join(self.d, "heartbeat"); open(p, "w").close()
        os.utime(p, (time.time() - age, time.time() - age))

    def write(self, name, text):
        with open(os.path.join(self.d, name), "w") as f:
            f.write(text)

    def test_the_served_set_is_read_from_the_atlas_directory(self):
        self.assertEqual(views.served_set(), "oga")
        with override_settings(SV_ATLAS_DATA_DIR="/sv-data/atlas"):
            self.assertEqual(views.served_set(), "clones")

    def test_the_page_names_the_set_and_offers_the_other(self):
        self.heartbeat()
        r = self.client.get(reverse("corpora"))                   # no switch folder files: this container's set is the front's, every set offered
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "OGA snapshot")
        self.assertContains(r, 'name="set" value="clones"')
        self.assertContains(r, "Switch to")
        self.assertNotIn("disabled", r.content.decode().split('id="switch-button"')[1].split(">")[0])

    def test_the_front_door_and_the_running_sets_come_from_the_switch_folder(self):
        self.heartbeat()
        self.write("served", "clones\n"); self.write("available", "clones oga\n")
        s = self.client.get(reverse("corpora_status")).json()      # this container serves oga, reached directly; the front door serves the clones
        self.assertEqual((s["served"], s["front"], s["direct"], s["available"], s["other"]), ("oga", "clones", True, ["clones", "oga"], "oga"))
        r = self.client.get(reverse("corpora"))
        self.assertContains(r, "This address serves <b>OGA snapshot</b> directly")
        self.assertContains(r, "The front door (port 8000) serves <b>Perseus, First1K and PTA (live clones)</b>")
        self.assertContains(r, 'name="set" value="oga"')          # the switch moves the front door to the other set
        self.assertEqual(self.client.post(reverse("corpora_switch"), {"set": "clones"}).status_code, 302)   # the front already serves it
        self.assertFalse(os.path.exists(os.path.join(self.d, "request")))
        self.write("served", "oga\n")
        s = self.client.get(reverse("corpora_status")).json()
        self.assertEqual((s["front"], s["direct"], s["other"]), ("oga", False, "clones"))
        self.assertContains(self.client.get(reverse("corpora")), "This viewer serves <b>OGA snapshot</b>")

    def test_a_set_whose_viewer_is_not_running_is_neither_offered_nor_accepted(self):
        self.heartbeat()
        self.write("served", "oga\n"); self.write("available", "oga\n")
        r = self.client.get(reverse("corpora"))
        self.assertContains(r, "Only one corpus set is running")
        self.assertNotContains(r, 'id="switch-button"')
        self.assertContains(r, "(not running on this machine)")
        self.assertEqual(self.client.post(reverse("corpora_switch"), {"set": "clones"}).status_code, 400)
        self.assertFalse(os.path.exists(os.path.join(self.d, "request")))

    def test_the_library_api_version_rises_with_the_switches(self):
        from django.conf import settings
        base = settings.LIBRARY_VIEW_API_VERSION
        self.assertEqual(self.client.get("/library/json/info").json(), {"api_version": base})
        self.write("generation", "7\n")
        self.assertEqual(self.client.get(reverse("library_info")).json(), {"api_version": base + 7})
        self.assertEqual(self.client.get(reverse("corpora_status")).json()["generation"], 7)
        self.write("generation", "garbage\n")
        self.assertEqual(self.client.get(reverse("library_info")).json(), {"api_version": base})

    def test_without_an_agent_the_button_is_disabled_and_the_page_says_why(self):
        r = self.client.get(reverse("corpora"))                   # no heartbeat
        self.assertContains(r, "switch agent is not running")
        self.assertIn("disabled", r.content.decode().split('id="switch-button"')[1].split(">")[0])
        self.heartbeat(age=600)                                   # a stale one is the same
        self.assertFalse(self.client.get(reverse("corpora_status")).json()["agent_alive"])

    def test_the_toggle_writes_a_request_with_a_rising_serial(self):
        r = self.client.post(reverse("corpora_switch"), {"set": "clones"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(open(os.path.join(self.d, "request")).read(), "clones 1\n")
        self.client.post(reverse("corpora_switch"), {"set": "clones"})
        self.assertEqual(open(os.path.join(self.d, "request")).read(), "clones 2\n")
        s = self.client.get(reverse("corpora_status")).json()
        self.assertEqual((s["served"], s["request"]["set"], s["request"]["serial"], s["pending"]), ("oga", "clones", 2, True))

    def test_a_new_request_counts_on_from_what_the_agent_handled_when_the_request_file_is_gone(self):
        self.write("handled", "6\n")
        self.write("status", "state=served\nset=oga\nserial=6\nmessage=the viewer serves the oga set\ntime=2026-12-23 05:00:00\n")
        self.client.post(reverse("corpora_switch"), {"set": "clones"})      # no request file: a serial of 1 would never be picked up
        self.assertEqual(open(os.path.join(self.d, "request")).read(), "clones 7\n")
        self.assertTrue(self.client.get(reverse("corpora_status")).json()["pending"])

    def test_a_folder_the_viewer_cannot_write_is_a_clear_answer(self):
        with mock.patch.object(views.os, "replace", side_effect=PermissionError(13, "Permission denied")):
            r = self.client.post(reverse("corpora_switch"), {"set": "clones"})
        self.assertEqual(r.status_code, 503)
        self.assertIn("not writable by the viewer (Permission denied)", r.content.decode()); self.assertIn("chmod a+rwx sv-data/switch", r.content.decode())
        self.assertFalse(os.path.exists(os.path.join(self.d, "request")))

    def test_the_served_set_or_a_wrong_name_is_no_request(self):
        self.assertEqual(self.client.post(reverse("corpora_switch"), {"set": "oga"}).status_code, 302)       # already served
        self.assertEqual(self.client.post(reverse("corpora_switch"), {"set": "other"}).status_code, 400)
        self.assertFalse(os.path.exists(os.path.join(self.d, "request")))
        self.assertEqual(self.client.get(reverse("corpora_switch")).status_code, 405)                       # POST only

    def test_the_agents_status_is_reported_and_settles_the_request(self):
        with open(os.path.join(self.d, "request"), "w") as f:
            f.write("clones 3\n")
        with open(os.path.join(self.d, "status"), "w") as f:
            f.write("state=switching\nset=clones\nserial=3\nmessage=moving the front door to the clones set\ntime=2026-12-23 05:00:00\n")
        s = self.client.get(reverse("corpora_status")).json()
        self.assertEqual(s["status"]["state"], "switching"); self.assertTrue(s["pending"])
        with open(os.path.join(self.d, "status"), "w") as f:
            f.write("state=failed\nset=clones\nserial=3\nmessage=the switch to clones failed: its viewer is not running\ntime=2026-12-23 05:00:10\n")
        s = self.client.get(reverse("corpora_status")).json()
        self.assertFalse(s["pending"])                                                     # answered: the page shows the message
        self.heartbeat()
        self.assertContains(self.client.get(reverse("corpora")), "the switch to clones failed")

    def test_switching_can_be_turned_off(self):
        with mock.patch.dict(os.environ, {"SCAIFE_CORPORA_SWITCH": "off"}):
            self.assertEqual(self.client.post(reverse("corpora_switch"), {"set": "clones"}).status_code, 403)
            self.assertContains(self.client.get(reverse("corpora")), "turned off")
