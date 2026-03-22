"""
Shell Completion Unit Tests
"""
import pytest
import sys
from pathlib import Path

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from shell_completion import generate_completion, _generate_bash_completion, _generate_zsh_completion


class TestGenerateCompletion:
    """测试 generate_completion 函数"""

    def test_generate_bash_completion(self):
        """测试生成 bash completion 脚本"""
        result = generate_completion('bash')
        assert isinstance(result, str)
        assert len(result) > 0
        assert '#!/bin/bash' in result
        assert 'bash completion' in result.lower()
        assert '_qc_paradox_scanner_completer' in result
        assert 'complete -F' in result

    def test_generate_zsh_completion(self):
        """测试生成 zsh completion 脚本"""
        result = generate_completion('zsh')
        assert isinstance(result, str)
        assert len(result) > 0
        assert '#compdef' in result
        assert 'zsh completion' in result.lower()
        assert '_qc_paradox_scanner_completer' in result

    def test_generate_bash_completion_has_subcommands(self):
        """测试 bash completion 包含子命令"""
        result = generate_completion('bash')
        assert 'analyze' in result
        assert 'batch' in result
        assert 'compare' in result
        assert 'serve' in result
        assert 'kb' in result

    def test_generate_zsh_completion_has_subcommands(self):
        """测试 zsh completion 包含子命令"""
        result = generate_completion('zsh')
        assert 'analyze' in result
        assert 'batch' in result
        assert 'compare' in result
        assert 'serve' in result
        assert 'kb' in result

    def test_generate_bash_completion_has_options(self):
        """测试 bash completion 包含常用选项"""
        result = generate_completion('bash')
        assert '-i' in result
        assert '--input' in result
        assert '-o' in result
        assert '--output' in result
        assert '-f' in result
        assert '--format' in result
        assert '--kb' in result
        assert '--use-llm' in result

    def test_generate_zsh_completion_has_options(self):
        """测试 zsh completion 包含常用选项"""
        result = generate_completion('zsh')
        assert '-i' in result
        assert '--input' in result
        assert '-o' in result
        assert '--output' in result
        assert '-f' in result
        assert '--format' in result
        assert '--kb' in result
        assert '--use-llm' in result

    def test_generate_unsupported_shell_raises_error(self):
        """测试不支持的 shell 类型抛出异常"""
        with pytest.raises(ValueError) as excinfo:
            generate_completion('fish')
        assert 'Unsupported shell' in str(excinfo.value)

    def test_generate_completion_with_custom_prog(self):
        """测试自定义程序名称"""
        result = _generate_bash_completion('custom-prog')
        assert 'custom_prog_completer' in result
        assert 'custom-prog' in result

    def test_generate_bash_completion_has_kb_subcommands(self):
        """测试 bash completion 包含 kb 子命令选项"""
        result = generate_completion('bash')
        assert 'validate' in result
        assert 'export' in result
        assert 'import' in result
        assert 'edit' in result
        assert 'suggest' in result

    def test_generate_zsh_completion_has_kb_subcommands(self):
        """测试 zsh completion 包含 kb 子命令选项"""
        result = generate_completion('zsh')
        assert 'validate' in result
        assert 'export' in result
        assert 'import' in result
        assert 'edit' in result
        assert 'suggest' in result

    def test_generate_bash_completion_file_directive(self):
        """测试 bash completion 包含文件补全"""
        result = generate_completion('bash')
        assert '_files' in result or 'compgen -f' in result

    def test_generate_zsh_completion_file_directive(self):
        """测试 zsh completion 包含文件补全"""
        result = generate_completion('zsh')
        assert '_files' in result
