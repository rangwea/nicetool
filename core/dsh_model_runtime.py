"""Compose trusted shared-model routing without copying platform secrets."""

import json
import re
from pathlib import Path

import yaml

from core.dsh_files import write_private


def configure(service, env):
    template = (
        Path(service.settings.dsh_template_home) / "profiles/web/cordis.patch.yml"
    )
    patch = template.read_text() if template.exists() else ""
    patch = re.sub(r"(?m)^\[\][ \t]*$", "", patch)
    patch += (
        "\n- id: workspace-controller\n  config:\n    documentsDirectory: "
        + json.dumps(str(service.home / "workspace"))
        + "\n"
    )
    if getattr(service, "search_only", False):
        patch += (
            Path(__file__).resolve().parents[1]
            / "plugins/dsh-nicetool/search.patch.yml"
        ).read_text()
    entries = [
        {
            "id": "agent-default-model",
            "config": {"provider": "nicetool-managed", "model": "nicetool-default"},
        },
        {
            "id": "llm-pi-ai",
            "config": {
                "providers": {
                    "nicetool-managed": {
                        "displayName": "平台共享模型",
                        "api": "openai-completions",
                        "baseURL": service.search_bridge.url + "/v1",
                        "apiKeyEnv": "NICETOOL_MODEL_BRIDGE_KEY",
                        "models": [
                            {
                                "id": "nicetool-default",
                                "name": "平台共享模型",
                                "contextWindow": 32768,
                                "maxTokens": 4096,
                                "reasoningEfforts": False,
                                "input": ["text", "image"],
                            }
                        ],
                    }
                }
            },
        },
    ]
    for name in [
        "llm-deepseek",
        "llm-deepseek-account",
        "ui-settings-models",
        "ui-model-selection",
    ]:
        entries.append({"id": name, "disabled": True})
    patch += "\n" + yaml.safe_dump(entries, allow_unicode=True, sort_keys=False)
    write_private(service.home, "profiles/web/cordis.patch.yml", patch)
    env["NICETOOL_MODEL_BRIDGE_KEY"] = service.search_bridge.token
