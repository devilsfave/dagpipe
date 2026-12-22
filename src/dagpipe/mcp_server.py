"""Installable stdio MCP server for DagPipe's pipeline generator."""
import os
import tempfile
from pathlib import Path

from fastmcp import FastMCP
from groq import Groq

from .generator.pipeline_generator import run_generator

mcp = FastMCP(
    "dagpipe-generator",
    instructions="Generate a checkpointed Python pipeline from a description.",
)


def generate_pipeline(description: str) -> dict:
    """Generate a pipeline ZIP, which must be reviewed before execution."""
    if not description.strip():
        return {"status": "error", "message": "A pipeline description is required."}
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        return {"status": "error", "message": "GROQ_API_KEY missing from environment."}
    model = os.environ.get("DAGPIPE_GROQ_MODEL", "openai/gpt-oss-120b")
    try:
        client = Groq(api_key=api_key)

        def call_groq(messages, **kwargs):
            response = client.chat.completions.create(
                model=model, messages=messages, max_tokens=4096, temperature=0
            )
            content = response.choices[0].message.content
            if not content:
                raise ValueError("Groq returned an empty response.")
            return content

        # Each invocation gets its own private directory, avoiding collisions
        # and predictable shared temporary paths.
        out_dir = Path(tempfile.mkdtemp(prefix="dagpipe-mcp-"))
        out_zip = out_dir / "pipeline.zip"
        result = run_generator(description, call_groq, output_path=out_zip)
        if "packager" not in result or not out_zip.is_file():
            return {"status": "error", "message": "Packaging failed."}
        return {
            "status": "success",
            "zip_path": str(out_zip),
            "files_included": result["packager"].get("files_included", []),
            "message": "Pipeline saved locally. Review generated code before running it.",
        }
    except Exception:
        # Do not leak credentials, requests or provider internals via MCP.
        return {"status": "error", "message": "Generation failed. Check the model, credentials and provider availability."}


mcp.tool()(generate_pipeline)


def main() -> None:
    mcp.run(transport="stdio", show_banner=False)


if __name__ == "__main__":
    main()
