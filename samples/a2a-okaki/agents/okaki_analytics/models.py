"""エージェントの出力モデル定義。"""

from pydantic import BaseModel, ConfigDict, Field


class QueryResultSummary(BaseModel):
    """data_agentの出力（行データ本体は入れず、stateに置いたresult_idだけ返す）。"""

    # 検証エラーの文面に LLM の出力（集計値を含む）を載せない。ADK が ERROR ログに出すため
    model_config = ConfigDict(hide_input_in_errors=True)

    result_id: str | None = Field(
        description="execute_sqlが返却したresult_id。問い合わせができなかったときは null"
    )
    columns: list[str] = Field(description="結果の列名（SELECT の順）")
    row_count: int = Field(description="結果の行数")
    summary: str = Field(description="読んだデータの説明と主な傾向（日本語で1〜3文）")
