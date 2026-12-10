"""Local configuration must load without replacing explicit environment values."""

import os
from unittest.mock import patch

from ticketlab.settings import load_project_env


def test_dotenv_loads_keys_and_respects_process_environment(tmp_path):
    path = tmp_path / ".env"
    path.write_text("OPENROUTER_API_KEY=file-key\nFAULTLINE_TARGET_LLM_MODEL=file-model\n", encoding="utf-8")
    with patch.dict(os.environ, {"FAULTLINE_TARGET_LLM_MODEL": "shell-model"}, clear=True):
        assert load_project_env(path) is True
        assert os.environ["OPENROUTER_API_KEY"] == "file-key"
        assert os.environ["FAULTLINE_TARGET_LLM_MODEL"] == "shell-model"
