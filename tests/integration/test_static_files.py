"""Pages load their polling script from the project-level static directory."""
from django.contrib.staticfiles import finders
from django.test import SimpleTestCase


class StaticFilesTests(SimpleTestCase):
    def test_polling_script_is_discoverable(self):
        # Templates reference {% static 'js/activity-polling.js' %}; without
        # STATICFILES_DIRS the browser receives 404 and nothing synchronizes.
        self.assertIsNotNone(finders.find("js/activity-polling.js"))
