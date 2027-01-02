"""Gemini の呼び出しの設定。全エージェント共通。"""

from google.genai import types

from .const import LLM_ATTEMPTS, LLM_SERVER_TIMEOUT_SEC, LLM_TIMEOUT_SEC


def build_http_options() -> types.HttpOptions:
    """待ち時間の上限と、やり直しの設定。Agent の generate_content_config に渡す。

    Gemini は、同じ依頼でも数秒で返るときと、数分返らないときがある。Agent Runtime の A2A は
    約3分で呼び出し元にエラーを返すため、遅い呼び出しは早めに打ち切ってやり直す。

    エラーの返事のうち、やり直すのは 429（混雑）と 504（時間切れ）だけ
    （接続が切れたときは、この設定と関係なく google-genai がやり直す）。
    手元側で先に時間切れになると google-genai はやり直さないので、Gemini 側の期限
    （X-Server-Timeout）を短くして、先に 504 を返させる。
    """
    return types.HttpOptions(
        timeout=LLM_TIMEOUT_SEC * 1000,
        headers={"X-Server-Timeout": str(LLM_SERVER_TIMEOUT_SEC)},
        retry_options=types.HttpRetryOptions(
            attempts=LLM_ATTEMPTS, http_status_codes=[429, 504]
        ),
    )
