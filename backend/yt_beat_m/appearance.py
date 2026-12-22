"""Display preferences, stored with the engine rather than in the browser.

The desktop engine listens on a new port at each launch, and browser storage is
tied to the port: anything kept there is lost when the application closes.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Color = Annotated[str, Field(pattern=r"^#[0-9a-f]{6}$")]
ThemeName = Annotated[str, Field(pattern=r"^[a-z-]{1,40}$")]


class ThemeColors(BaseModel):
    """Only the colours changed from the original theme."""

    model_config = ConfigDict(extra="forbid")

    background: Color | None = None
    panel: Color | None = None
    text: Color | None = None
    accent: Color | None = None


class ThemeModes(BaseModel):
    model_config = ConfigDict(extra="forbid")

    light: ThemeColors = ThemeColors()
    dark: ThemeColors = ThemeColors()


class Appearance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    theme: ThemeName
    mode: Literal["light", "dark"]
    colors: dict[ThemeName, ThemeModes] = Field(default_factory=dict, max_length=64)
