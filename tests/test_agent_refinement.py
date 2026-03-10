import pytest
from pathlib import Path
from unittest.mock import MagicMock, AsyncMock, patch
from codemapper.llm.agent import TestGenerationAgent, LogicChain

class MockLLMClient:
    def __init__(self):
        self.call_count = 0
        self.responses = [
            "```python\ndef test_bad():\n    assert 1 == 2\n```",
            "```python\ndef test_good():\n    assert 1 == 1\n```",
        ]

    async def generate(self, system: str, prompt: str) -> str:
        res = self.responses[self.call_count] if self.call_count < len(self.responses) else self.responses[-1]
        self.call_count += 1
        return res

@pytest.mark.asyncio
async def test_test_generation_agent_refinement(tmp_path: Path):
    """Verifies that the agent retries generation if sandbox validation fails."""
    project_root = tmp_path / "project"
    project_root.mkdir()
    
    client = MockLLMClient()
    agent = TestGenerationAgent(client, project_root, max_iterations=3)
    
    chain = LogicChain(
        name="test_chain",
        type="critical_path",
        nodes=["app.target"],
        target_node="app.target"
    )
    bundle = {"source_code": {"app.target": "def target(): pass"}, "known_issues": [], "target": "app.target"}
    
    # Mock _validate_in_sandbox to fail on the first call, and succeed on the second
    with patch.object(agent, "_validate_in_sandbox") as mock_validate:
        mock_validate.side_effect = [
            (False, "AssertionError: 1 != 2"), # First validation fails
            (True, ""),                         # Second validation passes
        ]
        
        test_code = await agent.generate_tests(chain, bundle)
        
        assert client.call_count == 2
        assert mock_validate.call_count == 2
        assert "def test_good():" in test_code

