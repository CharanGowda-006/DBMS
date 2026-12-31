import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

import auth
import workflow


class LiveProjectPageTests(unittest.TestCase):
    def test_project_and_collaboration_options_refresh(self):
        projects = pd.DataFrame(columns=["project_id", "name"])
        pairs = pd.DataFrame()
        with patch.object(auth, "require_login", return_value={"role": "STUDENT"}), \
             patch.object(workflow, "list_projects", side_effect=lambda: projects.copy()), \
             patch.object(workflow, "list_shared_project_pairs", side_effect=lambda: pairs.copy()), \
             patch.object(workflow, "get_project", return_value={
                 "project_id": 1, "name": "New project", "researcher_count": 0,
                 "dataset_count": 0,
             }), patch.object(workflow, "list_project_team", return_value=pd.DataFrame()), \
             patch.object(workflow, "list_project_datasets", return_value=pd.DataFrame()):
            app = AppTest.from_file(str(ROOT / "app" / "pages" / "5_Projects.py")).run()
            projects.loc[0] = [1, "New project"]
            app.run()

        self.assertFalse(app.exception, [str(error.value) for error in app.exception])
        self.assertFalse(app.error, [item.value for item in app.error])
        self.assertTrue(any("New project" in option for option in app.selectbox[0].options))


if __name__ == "__main__":
    unittest.main()
