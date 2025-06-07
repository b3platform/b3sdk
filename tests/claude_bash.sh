#!/bin/bash
# Wrapper для выполнения команд в Claude Code с правильным PATH

# Добавляем нужные пути
export PATH="/bin:/usr/bin:/usr/local/bin:$PATH"

# Выполняем переданную команду
exec "$@"