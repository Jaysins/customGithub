from enum import StrEnum


class ObjectKind(StrEnum):
    REPOSITORY = "repository"
    PULL_REQUEST = "pull_request"
    ISSUE = "issue"
    FILE = "file"
