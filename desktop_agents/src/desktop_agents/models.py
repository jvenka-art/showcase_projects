"""Contracts, validation and extension seams; no Windows or provider imports."""

from dataclasses import dataclass
from typing import Literal, Protocol
from pydantic import BaseModel, ConfigDict, Field, model_validator

APPS = ("notepad", "calculator", "paint")


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    app: Literal["notepad", "calculator", "paint", "firefox", "vscode"]
    target: str = Field(default="", max_length=200)
    goal: str = Field(min_length=1, max_length=2000)
    steps: list[str] = Field(min_length=1, max_length=8)
    support_request: str = Field(default="", max_length=1000)


class Observation(BaseModel):
    summary: str = Field(min_length=1, max_length=2000)


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["click", "type", "key", "wait"]
    x: float = Field(default=0, ge=0, le=1)
    y: float = Field(default=0, ge=0, le=1)
    text: str = Field(default="", max_length=500)
    key: Literal["enter", "tab", "escape", "backspace", "home", "end", "left", "right", "up", "down"] = "enter"
    reason: str = Field(min_length=1, max_length=500)
    support_request: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def safe_text(self):
        if self.kind == "type" and (not self.text or any(ord(c) < 32 or ord(c) > 126 for c in self.text)):
            raise ValueError("Typing supports nonempty printable ASCII only; use key actions for Enter")
        return self


class Verdict(BaseModel):
    done: bool
    summary: str = Field(min_length=1, max_length=2000)


@dataclass(frozen=True)
class Frame:
    png: bytes
    width: int
    height: int
    title: str


class Model(Protocol):
    def ask(self, role: str, prompt: str, schema: type[BaseModel], frame: Frame | None = None) -> BaseModel: ...


class Desktop(Protocol):
    def open(self, app: str): ...
    def capture(self) -> Frame: ...
    def execute(self, action: Action): ...


class LaunchRequest(BaseModel):
    """The model selects an alias, never supplies executable paths or arguments."""
    app: Literal["firefox", "vscode"]
    target: str = Field(min_length=1, max_length=200)


class Cancelled(Exception):
    """The caller stopped execution; no further action may occur."""
