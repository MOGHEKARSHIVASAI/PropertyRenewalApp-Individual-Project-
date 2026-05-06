from .manager import PromptManager

# Global singleton instance
_prompt_manager = None


def get_prompt_manager() -> PromptManager:
	"""Return the global PromptManager instance, creating it if needed."""
	global _prompt_manager
	if _prompt_manager is None:
		_prompt_manager = PromptManager()
		_register_all_templates(_prompt_manager)
	return _prompt_manager


def _register_all_templates(manager: PromptManager) -> None:
	"""Register all prompt templates from all agents."""
	from .templates import (
		change_detection,
		orchestrator,
		re_evaluation,
		renewal_recommendation,
	)

	change_detection.register_all(manager)
	re_evaluation.register_all(manager)
	renewal_recommendation.register_all(manager)
	orchestrator.register_all(manager)
