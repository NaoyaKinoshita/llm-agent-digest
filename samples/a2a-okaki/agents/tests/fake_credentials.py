class FakeCredentials:
    def before_request(
        self, _request: object, _method: str, _url: str, headers: dict[str, str]
    ) -> None:
        headers["authorization"] = "Bearer secret"
