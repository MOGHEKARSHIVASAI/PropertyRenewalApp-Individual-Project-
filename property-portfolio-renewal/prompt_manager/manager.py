from datetime import datetime, timezone


class SafeDict(dict):
    """Allows str.format_map to skip missing keys instead of raising KeyError."""

    def __missing__(self, key):
        return "{" + key + "}"


class PromptManager:
    """
    Lightweight versioned prompt template manager.
    Stores prompts as Python strings, renders with str.format_map.
    Logs every usage for Arize tracing integration.
    """

    def __init__(self):
        self._templates: dict = {}
        self._usage_log: list = []

    def register(self, agent: str, name: str, version: str, template: str) -> None:
        """Register a prompt template under agent/name/version."""
        if agent not in self._templates:
            self._templates[agent] = {}
        if name not in self._templates[agent]:
            self._templates[agent][name] = {}
        self._templates[agent][name][version] = template

    def get_prompt(
        self,
        agent: str,
        name: str,
        variables: dict = None,
        version: str = "latest",
    ) -> str:
        """
        Retrieve and render a prompt template.
        - version='latest' -> uses the last registered version key (sorted alphabetically)
        - Renders with str.format_map using SafeDict (missing keys left as-is)
        - Logs every call to _usage_log
        """
        agent_templates = self._templates.get(agent, {})
        template_versions = agent_templates.get(name, {})

        if not template_versions:
            raise ValueError(f"Prompt not found: agent='{agent}', name='{name}'")

        if version == "latest":
            version = sorted(template_versions.keys())[-1]

        if version not in template_versions:
            raise ValueError(
                f"Version '{version}' not found for agent='{agent}', name='{name}'. "
                f"Available: {list(template_versions.keys())}"
            )

        template_str = template_versions[version]
        rendered = template_str.format_map(SafeDict(variables or {}))

        self._usage_log.append(
            {
                "agent": agent,
                "template": name,
                "version": version,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "variable_keys": list((variables or {}).keys()),
            }
        )

        return rendered

    def list_templates(self, agent: str = None) -> dict:
        """List all registered templates. If agent given, filter to that agent."""
        if agent:
            return {
                agent: {
                    name: list(versions.keys())
                    for name, versions in self._templates.get(agent, {}).items()
                }
            }
        return {
            a: {name: list(vers.keys()) for name, vers in templates.items()}
            for a, templates in self._templates.items()
        }

    def get_usage_log(self) -> list:
        """Return full usage log for Arize tracing integration."""
        return self._usage_log

    def clear_usage_log(self) -> None:
        """Clear usage log (call between sessions if needed)."""
        self._usage_log = []

    def get_version_info(self, agent: str, name: str) -> dict:
        """Return all versions for a specific template."""
        return {
            "agent": agent,
            "name": name,
            "versions": list(self._templates.get(agent, {}).get(name, {}).keys()),
        }
