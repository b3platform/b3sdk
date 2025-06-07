#!/usr/bin/env python3
"""
Хелперы для работы в Claude Code с полными путями к командам.
"""

import subprocess
import os

class ClaudeCodeCommands:
    """Обертка для системных команд с полными путями."""
    
    # Маппинг команд на их полные пути
    COMMANDS = {
        'ls': '/bin/ls',
        'grep': '/bin/grep',
        'find': '/usr/bin/find',
        'ps': '/bin/ps',
        'cat': '/bin/cat',
        'echo': '/bin/echo',
        'rm': '/bin/rm',
        'cp': '/bin/cp',
        'mv': '/bin/mv',
        'mkdir': '/bin/mkdir',
        'chmod': '/bin/chmod',
        'which': '/usr/bin/which',
        'wc': '/usr/bin/wc',
        'sort': '/usr/bin/sort',
        'head': '/usr/bin/head',
        'tail': '/usr/bin/tail',
        'awk': '/usr/bin/awk',
        'sed': '/bin/sed',
    }
    
    @classmethod
    def run(cls, command, *args, **kwargs):
        """
        Запустить команду с полным путем.
        
        Примеры:
            ClaudeCodeCommands.run('ls', '-la', '/tmp')
            ClaudeCodeCommands.run('grep', 'pattern', 'file.txt')
        """
        if command in cls.COMMANDS:
            full_command = [cls.COMMANDS[command]] + list(args)
        else:
            # Если команда не в списке, пробуем как есть
            full_command = [command] + list(args)
            
        return subprocess.run(full_command, capture_output=True, text=True, **kwargs)
    
    @classmethod
    def grep(cls, pattern, *files, **kwargs):
        """Обертка для grep."""
        return cls.run('grep', pattern, *files, **kwargs)
    
    @classmethod
    def find(cls, path, *args, **kwargs):
        """Обертка для find."""
        return cls.run('find', path, *args, **kwargs)
    
    @classmethod
    def ls(cls, *args, **kwargs):
        """Обертка для ls."""
        return cls.run('ls', *args, **kwargs)


# Пример использования
if __name__ == "__main__":
    # Тест команд
    cmd = ClaudeCodeCommands()
    
    # ls
    result = cmd.ls('-la', '.')
    print("LS output:", result.stdout[:100], "...")
    
    # grep
    result = cmd.grep('def', __file__)
    print(f"Found {len(result.stdout.splitlines())} lines with 'def'")
    
    # find
    result = cmd.find('.', '-name', '*.py', '-type', 'f')
    print(f"Found {len(result.stdout.splitlines())} Python files")