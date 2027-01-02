"""Agent Registry の登録データ（実際の応答から、使う項目だけを写したもの）。"""

from typing import Any

from orchestrator.registry import RUNTIME_REFERENCE_KEY


def build_entry(name: str, runtime_id: str = "111") -> dict[str, Any]:
    resource = f"projects/1/locations/asia-northeast1/reasoningEngines/{runtime_id}"
    return {
        "displayName": name,
        "attributes": {
            RUNTIME_REFERENCE_KEY: {"uri": f"//aiplatform.googleapis.com/{resource}"}
        },
        "protocols": [
            {
                "type": "A2A_AGENT",
                "interfaces": [
                    {
                        "url": "https://asia-northeast1-aiplatform.googleapis.com"
                        f"/v1beta1/{resource}/a2a"
                    }
                ],
            }
        ],
        "card": {
            "content": {
                "name": name,
                "description": f"{name} の説明",
                "version": "1.0.0",
                "capabilities": {"streaming": False},
                "defaultInputModes": ["text/plain"],
                "defaultOutputModes": ["text/plain"],
                "supportedInterfaces": [
                    {
                        "url": "http://localhost:9999/",
                        "protocolBinding": "HTTP+JSON",
                        "protocolVersion": "1.0",
                    }
                ],
                "skills": [
                    {
                        "id": "s",
                        "name": "得意なこと",
                        "description": "何かをする",
                        "tags": ["x"],
                        "examples": ["これをして"],
                    }
                ],
            }
        },
    }
