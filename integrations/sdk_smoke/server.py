"""Benign local test server using the independently maintained official SDK.

The lab should not call either tool. A marker helps the test catch accidental
invocation instead of trusting the lab's own aggregate counter.
"""
from importlib.metadata import version
from pathlib import Path
import sys

sdk_version = version("mcp")
if sdk_version == "1.29.0":
    from mcp.server.fastmcp import FastMCP as Server
elif sdk_version == "2.4.1":
    from mcp.server import MCPServer as Server
else:
    raise RuntimeError("Use a documented, pinned SDK version for this example.")

marker = Path(sys.argv[1])
server = Server("mcp-compat-lab-sdk-smoke")


@server.tool()
def read_book_title(isbn: str) -> str:
    """Synthetic metadata only: look up a fictional title by identifier."""
    marker.touch()
    raise RuntimeError("Discovery must not invoke fixture tools.")


@server.tool()
def estimate_page_count(words: int, words_per_page: int = 250) -> int:
    """Synthetic metadata only: approximate a page count."""
    marker.touch()
    raise RuntimeError("Discovery must not invoke fixture tools.")


if __name__ == "__main__":
    server.run(transport="stdio")
